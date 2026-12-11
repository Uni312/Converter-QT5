#!/usr/bin/env python3
"""
ybe.py - 基于 yt-dlp 的视频/音频下载工具
支持 YouTube / Bilibili 等平台，优先使用脚本目录下的本地 ffmpeg。
视频默认取最高规格原画（bestvideo+bestaudio），用 mkv 无损合并，嵌入元数据。
B 站 4K/1080P60/高码率需登录 cookies，交互时会提示。
结束时自动保存日志并等待回车（可用 --no-pause / --no-log 关闭）。
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
import time
import traceback
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent

# 全局日志文件句柄（供 _run_with_tee 转发子进程输出）
_log_fp = None


# ============================================================ 日志 / 输出辅助

class _Tee:
    """同时写入多个流（控制台 + 日志文件）。"""

    def __init__(self, *streams):
        self._streams = streams

    def write(self, data):
        for s in self._streams:
            if s is None:
                continue
            try:
                s.write(data)
                s.flush()
            except Exception:
                pass
        return len(data) if data else 0

    def flush(self):
        for s in self._streams:
            if s is None:
                continue
            try:
                s.flush()
            except Exception:
                pass

    def isatty(self):
        s = self._streams[0] if self._streams else None
        if s is None or not hasattr(s, 'isatty'):
            return False
        try:
            return s.isatty()
        except Exception:
            return False

    def fileno(self):
        for s in self._streams:
            if s is not None and hasattr(s, 'fileno'):
                try:
                    return s.fileno()
                except Exception:
                    pass
        raise OSError("no fileno")

    @property
    def encoding(self):
        for s in self._streams:
            if s is not None:
                enc = getattr(s, 'encoding', None)
                if enc:
                    return enc
        return 'utf-8'


def _console_stream():
    return sys.__stdout__ or sys.stdout


def _print_to_console(text, stream=None):
    if stream is None:
        stream = _console_stream()
    try:
        stream.write(text)
        stream.flush()
    except UnicodeEncodeError:
        enc = getattr(stream, 'encoding', 'utf-8') or 'utf-8'
        try:
            stream.write(text.encode(enc, errors='replace').decode(enc, errors='replace'))
            stream.flush()
        except Exception:
            pass
    except Exception:
        pass


def _write_log(fp, text):
    if not fp:
        return
    try:
        fp.write(text)
        fp.flush()
    except Exception:
        pass


def _run_with_tee(cmd, log_fp=None):
    """运行子进程，逐行转发输出到控制台与日志，返回退出码。"""
    try:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            encoding='utf-8',
            errors='replace',
        )
    except FileNotFoundError as e:
        msg = f"命令未找到: {e}\n"
        _print_to_console(msg)
        _write_log(log_fp, msg)
        return 127

    console = _console_stream()
    try:
        if proc.stdout is not None:
            for line in proc.stdout:
                _print_to_console(line, stream=console)
                _write_log(log_fp, line)
    except KeyboardInterrupt:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        raise
    return proc.wait()


# ============================================================ ffmpeg 探测

_ffmpeg_path = None
_ffmpeg_checked = False


def find_ffmpeg(force_refresh: bool = False):
    """返回已通过 -version 验证的 ffmpeg 路径；不可用返回 None。结果缓存。"""
    global _ffmpeg_path, _ffmpeg_checked
    if _ffmpeg_checked and not force_refresh:
        return _ffmpeg_path
    _ffmpeg_checked = True

    exe = 'ffmpeg.exe' if sys.platform.startswith('win') else 'ffmpeg'
    candidates = [
        SCRIPT_DIR / 'ffmpeg' / exe,          # <script>/ffmpeg/ffmpeg
        SCRIPT_DIR / 'ffmpeg' / 'bin' / exe,  # <script>/ffmpeg/bin/ffmpeg
    ]
    sys_ffmpeg = shutil.which('ffmpeg')
    if sys_ffmpeg:
        candidates.append(Path(sys_ffmpeg))

    for c in candidates:
        if not c or not c.is_file():
            continue
        try:
            subprocess.run(
                [str(c), '-version'],
                capture_output=True, check=True, timeout=10,
            )
            _ffmpeg_path = str(c)
            print(f"使用 ffmpeg: {_ffmpeg_path}")
            return _ffmpeg_path
        except (subprocess.CalledProcessError, FileNotFoundError,
                subprocess.TimeoutExpired, OSError):
            continue

    _ffmpeg_path = None
    return None


# ============================================================ yt-dlp 探测

_ytdlp_cmd = None
_ytdlp_checked = False


def find_ytdlp():
    """返回调用 yt-dlp 的命令前缀（list）；未找到返回 None。结果缓存。"""
    global _ytdlp_cmd, _ytdlp_checked
    if _ytdlp_checked:
        return _ytdlp_cmd
    _ytdlp_checked = True

    exe = shutil.which('yt-dlp')
    if exe:
        _ytdlp_cmd = [exe]
        return _ytdlp_cmd

    # 回退：作为 Python 模块调用
    try:
        subprocess.run(
            [sys.executable, '-m', 'yt_dlp', '--version'],
            capture_output=True, check=True, timeout=20,
        )
        _ytdlp_cmd = [sys.executable, '-m', 'yt_dlp']
        return _ytdlp_cmd
    except (subprocess.CalledProcessError, FileNotFoundError,
            subprocess.TimeoutExpired, OSError):
        _ytdlp_cmd = None
        return None


# ============================================================ 平台识别

def detect_platform(url: str) -> str:
    if re.search(r'(youtube\.com|youtu\.be)', url, re.I):
        return 'youtube'
    if re.search(r'(bilibili\.com|b23\.tv)', url, re.I):
        return 'bilibili'
    return 'other'


# ============================================================ 下载

def download_with_ytdlp(
    url: str,
    output_path: str,
    download_type: str,
    audio_format: str = None,
    quality_spec: str = None,
    write_subs: bool = False,
    write_auto_subs: bool = False,
    write_thumbnail: bool = False,
    cookies_from_browser: str = None,
) -> bool:
    ytdlp = find_ytdlp()
    if not ytdlp:
        print("错误：未检测到 yt-dlp。请安装后重试：pip install -U yt-dlp")
        return False

    try:
        os.makedirs(output_path, exist_ok=True)
    except OSError as e:
        print(f"错误：无法创建输出目录 {output_path}: {e}")
        return False

    cmd = ytdlp + [
        '--progress', '--newline', '--no-playlist', '--continue',
    ]

    ffmpeg = find_ffmpeg()
    if ffmpeg:
        cmd.extend(['--ffmpeg-location', ffmpeg])

    if sys.platform.startswith('win'):
        cmd.append('--windows-filenames')

    if cookies_from_browser:
        cmd.extend(['--cookies-from-browser', cookies_from_browser])

    outtmpl = os.path.join(output_path, '%(title)s.%(ext)s')
    platform = detect_platform(url)

    if download_type == 'video':
        # 默认取最高规格视频流 + 最佳音频流，回退到单文件最佳
        spec = quality_spec or 'bestvideo+bestaudio/best'
        cmd.extend(['-f', spec])
        # mkv 可无损容纳绝大多数编码，避免因容器限制被迫转码
        cmd.extend(['--merge-output-format', 'mkv'])
        # 嵌入标题、作者等元数据（需要 ffmpeg）
        cmd.extend(['--embed-metadata'])
        cmd.extend(['-o', outtmpl])
    elif download_type == 'audio':
        cmd.extend(['-x', '--audio-quality', '0'])
        if audio_format:
            cmd.extend(['--audio-format', audio_format])
        cmd.extend(['-o', outtmpl])
    else:
        print(f"无效的下载类型: {download_type}")
        return False

    if write_subs:
        cmd.append('--write-subs')
        cmd.extend(['--sub-langs', 'all'])
        if write_auto_subs and platform == 'youtube':
            cmd.append('--write-auto-subs')

    if write_thumbnail:
        cmd.append('--write-thumbnail')

    cmd.append(url)

    print(f"\n执行命令: {' '.join(cmd)}\n")
    rc = _run_with_tee(cmd, _log_fp)
    if rc != 0:
        print(f"\n下载失败 (yt-dlp 退出码 {rc})")
        return False
    print("\n下载完成！")
    return True


# ============================================================ 交互辅助

# 只保留“最佳原画”，默认即最高规格，不做画质/帧率降级限制
QUALITY_OPTIONS = [
    ('最佳原画 (视频+音频自动合并，最高规格)', 'bestvideo+bestaudio/best'),
]

BROWSERS = {'chrome', 'firefox', 'edge', 'safari', 'brave', 'opera', 'vivaldi', 'chromium'}


def ask_cookies(platform: str):
    if platform == 'bilibili':
        prompt = (
            "Bilibili 获取 4K / 1080P60 / 高码率原画通常需要登录 cookies。\n"
            "建议从已登录 B 站账号的浏览器读取（chrome/firefox/edge/...，留空跳过，"
            "但跳过可能只能下载 1080P 30fps 版本）: "
        )
    else:
        prompt = "是否从浏览器读取 cookies（用于受限内容/高画质）？(如 chrome/firefox，留空跳过): "
    val = input(prompt).strip().lower()
    return val if val in BROWSERS else None


# ============================================================ 主流程

def main() -> int:
    print("=" * 52)
    print("  yt-dlp 视频 / 音频下载器")
    print("=" * 52)

    url = input("请输入视频链接（支持 YouTube / Bilibili 等）: ").strip()
    if not url:
        print("链接不能为空！")
        return 1

    platform = detect_platform(url)
    print(f"检测到平台: {platform.capitalize() if platform != 'other' else '通用 (yt-dlp 自动适配)'}")

    default_dir = os.getcwd()
    output_path = input(f"请输入下载目录（留空为 {default_dir}）: ").strip()
    if not output_path:
        output_path = default_dir

    print("\n选择下载类型：")
    print("  1. 下载视频（原画，MKV 无损合并）")
    print("  2. 提取音频")

    choice = ''
    while choice not in ('1', '2'):
        choice = input("请输入选项 (1/2): ").strip()
        if choice not in ('1', '2'):
            print("无效选项，请重新输入。")

    # ---------- 视频 ----------
    if choice == '1':
        if not find_ffmpeg():
            print("警告：未检测到可用 ffmpeg，视频合并可能会失败。")

        # 默认走最佳原画，不再让用户选画质/帧率
        quality_spec = QUALITY_OPTIONS[0][1]

        write_subs = input("是否下载字幕/弹幕？(y/n，默认 n): ").strip().lower() == 'y'
        write_auto_subs = False
        if write_subs and platform == 'youtube':
            write_auto_subs = input("是否包含自动生成字幕？(y/n，默认 n): ").strip().lower() == 'y'

        write_thumbnail = input("是否下载封面？(y/n，默认 n): ").strip().lower() == 'y'

        cookies = ask_cookies(platform)

        ok = download_with_ytdlp(
            url, output_path, 'video',
            quality_spec=quality_spec,
            write_subs=write_subs,
            write_auto_subs=write_auto_subs,
            write_thumbnail=write_thumbnail,
            cookies_from_browser=cookies,
        )
        return 0 if ok else 1

    # ---------- 音频 ----------
    if not find_ffmpeg():
        print("错误：音频提取需要 ffmpeg，请安装后重试。")
        return 1

    formats = ['mp3', 'm4a', 'opus', 'flac', 'wav', 'aac', 'vorbis']
    hints = {
        'mp3':  '通用，兼容性最好',
        'm4a':  '高品质 AAC，兼容性好',
        'opus': '推荐，接近无损，文件小',
        'flac': '无损，文件极大',
        'wav':  '无损，文件极大',
    }
    print("\n支持的音频格式：")
    for i, fmt in enumerate(formats, 1):
        hint = f"  ({hints[fmt]})" if fmt in hints else ""
        print(f"  {i}. {fmt}{hint}")

    raw = input("请选择音频格式（数字或名称，默认 opus）: ").strip().lower()
    audio_format = 'opus'
    if raw.isdigit():
        idx = int(raw) - 1
        if 0 <= idx < len(formats):
            audio_format = formats[idx]
    elif raw in formats:
        audio_format = raw

    cookies = ask_cookies(platform)

    ok = download_with_ytdlp(
        url, output_path, 'audio',
        audio_format=audio_format,
        cookies_from_browser=cookies,
    )
    return 0 if ok else 1


# ============================================================ 入口

def _parse_args():
    p = argparse.ArgumentParser(description="yt-dlp 视频/音频下载器")
    p.add_argument('--no-pause', action='store_true', help='结束后不等待回车')
    p.add_argument('--no-log', action='store_true', help='不保存日志文件')
    p.add_argument('--log-dir', default=None, help='日志目录（默认为脚本目录下 logs/）')
    args, _ = p.parse_known_args()
    return args


def _setup_logging(log_dir: Path):
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f'ybe_{time.strftime("%Y%m%d_%H%M%S")}.log'
    fp = open(log_path, 'a', encoding='utf-8-sig')
    return log_path, fp


def _pause_if_needed(enabled: bool):
    if not enabled:
        return
    if not sys.stdin or not hasattr(sys.stdin, 'isatty'):
        return
    try:
        if sys.stdin.isatty():
            input("\n按回车键退出...")
    except (EOFError, KeyboardInterrupt):
        pass


if __name__ == "__main__":
    args = _parse_args()

    log_path = None
    if not args.no_log:
        try:
            log_dir = Path(args.log_dir) if args.log_dir else (SCRIPT_DIR / 'logs')
            log_path, _log_fp = _setup_logging(log_dir)
            sys.stdout = _Tee(sys.__stdout__, _log_fp)
            sys.stderr = _Tee(sys.__stderr__, _log_fp)
        except OSError as e:
            _log_fp = None
            print(f"警告：无法创建日志文件：{e}")

    exit_code = 0
    try:
        result = main()
        exit_code = result if isinstance(result, int) else 0
    except KeyboardInterrupt:
        print("\n已取消。", file=sys.stderr)
        exit_code = 130
    except SystemExit as e:
        code = e.code
        if code is None:
            exit_code = 0
        elif isinstance(code, int):
            exit_code = code
        else:
            exit_code = 1
    except Exception:
        print("\n发生未处理异常：", file=sys.stderr)
        traceback.print_exc()
        exit_code = 1
    finally:
        if log_path:
            print(f"\n日志已保存：{log_path}")
        for s in (sys.stdout, sys.stderr):
            try:
                s.flush()
            except Exception:
                pass
        if _log_fp:
            try:
                _log_fp.close()
            except Exception:
                pass
            _log_fp = None
        sys.stdout = sys.__stdout__ or sys.stdout
        sys.stderr = sys.__stderr__ or sys.stderr
        _pause_if_needed(not args.no_pause)

    sys.exit(exit_code)
