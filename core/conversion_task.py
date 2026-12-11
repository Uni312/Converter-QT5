# -*- coding: utf-8 -*-
"""转换任务线程

命令构造采用纯函数(对应 Java AudioConverter/VideoConverter),
便于单元测试；_run_ffmpeg 只负责执行与进度解析。
"""

import os
import re
import subprocess
import tempfile
import time
from pathlib import Path

from PIL import Image
from PyQt5.QtCore import QThread, pyqtSignal

from config import FFMPEG_CMD
from utils.file_utils import get_unique_path
from utils.ffmpeg_utils import split_args, translate_ffmpeg_error

# ---------------- 视频编码相关映射（对应 Java 常量） ----------------
HW_MAP = {
    ('libx264', 'NVIDIA (CUDA)'): 'h264_nvenc',
    ('libx265', 'NVIDIA (CUDA)'): 'hevc_nvenc',
    ('libx264', 'Intel (QSV)'): 'h264_qsv',
    ('libx265', 'Intel (QSV)'): 'hevc_qsv',
    ('libx264', 'AMD (AMF)'): 'h264_amf',
    ('libx265', 'AMD (AMF)'): 'hevc_amf',
}

# NVENC 新版 preset 为 p1~p7，旧 x264 名称部分版本已不识别
NVENC_PRESET = {
    'ultrafast': 'p1', 'superfast': 'p1',
    'veryfast': 'p2', 'faster': 'p3',
    'fast': 'p4', 'medium': 'p5',
    'slow': 'p6', 'slower': 'p7', 'veryslow': 'p7',
}

# hwaccel 后端依据 hw_accel 而非目标编码器
HW_ACCEL_MAP = {
    'NVIDIA (CUDA)': 'cuda',
    'Intel (QSV)': 'qsv',
    'AMD (AMF)': 'd3d11va',
}

AUDIO_CODEC_MAP = {
    'mp3': 'libmp3lame',
    'flac': 'flac',
    'aac': 'aac',
    'm4a': 'aac',
    'ogg': 'libvorbis',
}
WAV_CODEC_MAP = {16: 'pcm_s16le', 24: 'pcm_s24le', 32: 'pcm_s32le'}


# ============================================================
# 纯函数：命令构造
# ============================================================
def build_audio_cmd(src: str, dst: str, params: dict) -> list:
    fmt = params['target_format'].lower()
    if fmt == 'wav':
        codec = WAV_CODEC_MAP.get(params.get('bit_depth', 16), 'pcm_s16le')
    else:
        codec = AUDIO_CODEC_MAP.get(fmt)
        if codec is None:
            raise ValueError(f"不支持的音频格式: {fmt}")

    cmd = [FFMPEG_CMD, '-y', '-i', src, '-acodec', codec]
    if fmt not in ('wav', 'flac'):
        cmd.extend(['-b:a', f"{params.get('bitrate', 320)}k"])
    cmd.extend(['-ar', str(params.get('sample_rate', 48000))])
    cmd.extend(['-ac', str(params.get('channels', 2))])
    if params.get('extra_args'):
        cmd.extend(split_args(params['extra_args']))
    cmd.append(dst)
    return cmd


def build_extract_cmd(src: str, dst: str, params: dict) -> list:
    fmt = params['target_format'].lower()
    if fmt == 'wav':
        codec = WAV_CODEC_MAP.get(params.get('bit_depth', 16), 'pcm_s16le')
    else:
        codec = AUDIO_CODEC_MAP.get(fmt, 'copy')

    cmd = [FFMPEG_CMD, '-y', '-i', src, '-vn', '-acodec', codec]
    if codec != 'copy':
        if fmt not in ('wav', 'flac'):
            cmd.extend(['-b:a', f"{params.get('bitrate', 320)}k"])
        cmd.extend(['-ar', str(params.get('sample_rate', 48000))])
        cmd.extend(['-ac', str(params.get('channels', 2))])
    if params.get('extra_args'):
        cmd.extend(split_args(params['extra_args']))
    cmd.append(dst)
    return cmd


def build_video_cmd(src: str, dst: str, params: dict) -> list:
    video_codec = params.get('video_codec', 'libx264')
    hw_accel = params.get('hw_accel', '无')
    hw_decode = params.get('hw_decode', False)
    preset = params.get('preset', 'medium')
    crf = params.get('crf', 23)
    pix_fmt = params.get('pix_fmt', 'yuv420p')
    resolution = params.get('resolution', 'original')
    frame_rate = params.get('frame_rate', 'original')
    audio_codec = params.get('audio_codec', 'aac')
    audio_bitrate = params.get('audio_bitrate', 192)

    if hw_accel != '无' and video_codec != 'copy':
        mapped = HW_MAP.get((video_codec, hw_accel))
        if mapped:
            video_codec = mapped

    cmd = [FFMPEG_CMD, '-y']
    if hw_decode:
        cmd.extend(['-hwaccel', HW_ACCEL_MAP.get(hw_accel, 'auto')])
    cmd.extend(['-i', src])

    if video_codec != 'copy':
        cmd.extend(['-c:v', video_codec])
        if 'nvenc' in video_codec:
            cmd.extend(['-preset', NVENC_PRESET.get(preset, preset),
                        '-rc', 'vbr', '-cq', str(crf), '-b:v', '0'])
        elif 'qsv' in video_codec:
            cmd.extend(['-preset', preset, '-global_quality', str(crf)])
        elif 'amf' in video_codec:
            cmd.extend(['-quality', 'balanced', '-rc', 'cqp',
                        '-qp_i', str(crf), '-qp_p', str(crf)])
        else:
            cmd.extend(['-preset', preset, '-crf', str(crf)])

        if pix_fmt != 'same':
            cmd.extend(['-pix_fmt', pix_fmt])
        if resolution != 'original':
            cmd.extend(['-vf', f'scale={resolution}'])
        if frame_rate != 'original':
            cmd.extend(['-r', frame_rate])
    else:
        cmd.extend(['-c:v', 'copy'])

    if audio_codec != 'copy':
        cmd.extend(['-c:a', audio_codec, '-b:a', f'{audio_bitrate}k'])
    else:
        cmd.extend(['-c:a', 'copy'])

    if params.get('extra_args'):
        cmd.extend(split_args(params['extra_args']))
    cmd.append(dst)
    return cmd


def build_gif_cmds(src: str, dst: str, params: dict,
                   palette_path: str) -> tuple:
    gif_fps = params.get('gif_fps', 10)
    gif_scale = params.get('gif_scale', 'original')
    gif_palette = params.get('gif_palette', 'optimized')
    gif_dither = params.get('gif_dither', 'bayer')

    base_filters = []
    if gif_scale != 'original':
        base_filters.append(f'scale={gif_scale}')
    if gif_fps > 0:
        base_filters.append(f'fps={int(gif_fps)}')

    if gif_palette == 'optimized':
        palette_filter = (','.join(base_filters) + ',palettegen=stats_mode=diff'
                          if base_filters else 'palettegen=stats_mode=diff')
    else:
        palette_filter = (','.join(base_filters) + ',palettegen'
                          if base_filters else 'palettegen')

    palette_cmd = [FFMPEG_CMD, '-y', '-i', src, '-an',
                   '-vf', palette_filter, palette_path]

    gif_cmd = [FFMPEG_CMD, '-y', '-i', src, '-i', palette_path, '-an']
    chain = ','.join(base_filters) if base_filters else 'null'
    filter_complex = f'[0:v]{chain}[v];[v][1:v]paletteuse'
    if gif_dither != 'none':
        filter_complex += f'=dither={gif_dither}'
    gif_cmd.extend(['-lavfi', filter_complex, dst])
    return palette_cmd, gif_cmd


def build_mux_cmd(video_src: str, audio_src: str, dst: str, params: dict) -> list:
    cmd = [FFMPEG_CMD, '-y', '-i', video_src, '-i', audio_src,
           '-c:v', 'copy', '-map', '0:v:0', '-map', '1:a:0', '-shortest']
    fmt = params['target_format'].lower()
    if fmt == 'webm':
        cmd.extend(['-c:a', 'libopus', '-b:a', '192k'])
    elif fmt in ('mp4', 'mkv', 'mov', 'avi'):
        cmd.extend(['-c:a', 'aac', '-b:a', '192k'])
    else:
        cmd.extend(['-c:a', 'copy'])
    if params.get('extra_args'):
        cmd.extend(split_args(params['extra_args']))
    cmd.append(dst)
    return cmd


# ============================================================
# 线程任务
# ============================================================
class ConversionTask(QThread):
    progress = pyqtSignal(int, str, float, float)  # (百分比, 文件名, 速度, 剩余秒)
    file_done = pyqtSignal(str, bool, str, float)  # (完整路径, 成功, 错误, 耗时)

    def __init__(self, file_path: str, output_dir: str, params: dict,
                 generation: int = 0):
        super().__init__()
        self.file_path = file_path
        self.output_dir = output_dir
        self.params = params
        self.generation = generation  # 供上层识别是否属于当前批次
        self._is_cancelled = False
        self._ffmpeg_process = None
        self._stderr_lines: list = []
        self.start_time = None
        self.timeout = params.get('timeout', 300)
        self.current_file = Path(file_path).name

    def cancel(self):
        self._is_cancelled = True
        self._kill_process()

    # -------------------------------------------------- run
    def run(self):
        self.start_time = time.time()
        base_name = Path(self.file_path).stem
        target_type = self.params['target_type']
        target_format = self.params['target_format'].lower()
        operation_mode = self.params.get('operation_mode', 'convert')
        audio_source = self.params.get('audio_source')
        overwrite = self.params.get('overwrite', True)

        out_path = os.path.join(self.output_dir, f"{base_name}.{target_format}")
        out_path = get_unique_path(out_path, overwrite)

        if self._is_cancelled:
            self.file_done.emit(self.file_path, False, "用户取消", 0)
            return

        try:
            if operation_mode == 'extract_audio':
                success, err = self._run_ffmpeg(
                    build_extract_cmd(self.file_path, out_path, self.params))
            elif operation_mode == 'mux':
                if not audio_source or not os.path.exists(audio_source):
                    success, err = False, "未选择有效的音频文件"
                else:
                    success, err = self._run_ffmpeg(
                        build_mux_cmd(self.file_path, audio_source,
                                      out_path, self.params))
            elif target_type == 'image':
                success, err = self.convert_image(out_path)
            elif target_type == 'audio':
                success, err = self._run_ffmpeg(
                    build_audio_cmd(self.file_path, out_path, self.params))
            else:
                if target_format == 'gif':
                    success, err = self._convert_to_gif(out_path)
                else:
                    success, err = self._run_ffmpeg(
                        build_video_cmd(self.file_path, out_path, self.params))
        except Exception as e:
            success, err = False, str(e)

        if self._is_cancelled:
            success, err = False, "用户取消"

        elapsed = time.time() - self.start_time if self.start_time else 0
        self.file_done.emit(self.file_path, success,
                            err if not success else "", elapsed)

    def _convert_to_gif(self, out_path: str) -> tuple:
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            palette_path = tmp.name
        try:
            palette_cmd, gif_cmd = build_gif_cmds(
                self.file_path, out_path, self.params, palette_path)
            ok, err = self._run_ffmpeg(palette_cmd)
            if not ok:
                return False, f"调色板生成失败: {err}"
            if self._is_cancelled:
                return False, "用户取消"
            ok, err = self._run_ffmpeg(gif_cmd)
            if not ok:
                return False, f"GIF 生成失败: {err}"
            return True, ""
        finally:
            if os.path.exists(palette_path):
                try:
                    os.remove(palette_path)
                except Exception:
                    pass

    # -------------------------------------------------- 图片
    def convert_image(self, out_path: str) -> tuple:
        try:
            img = Image.open(self.file_path)

            # 1) 旋转（顺时针；PIL.rotate 为逆时针，取负值）
            rotation = int(self.params.get('rotation_deg', 0))
            if rotation in (90, 180, 270):
                img = img.rotate(-rotation, expand=True)

            # 2) 缩放 / 裁剪（独立开关）
            if (self.params.get('enable_resize', False)
                    or self.params.get('enable_crop', False)):
                img = self._resize_and_crop(img)

            # 3) 水平翻转（在旋转/缩放之后）
            if self.params.get('flip_horizontal', False):
                img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)

            save_kwargs = {}
            fmt = self.params['target_format'].upper()

            if fmt in ('JPEG', 'JPG'):
                if img.mode not in ('RGB', 'L'):
                    img = img.convert('RGB')
                save_kwargs['quality'] = self.params.get('quality', 100)
                save_kwargs['subsampling'] = 0
                save_kwargs['optimize'] = False
            elif fmt == 'PNG':
                compress = self.params.get('quality', 0)
                if not (0 <= compress <= 9):
                    compress = 0
                save_kwargs['compress_level'] = compress
                if img.mode in ('LA', 'PA'):
                    img = img.convert('RGBA')
                elif img.mode not in ('RGB', 'RGBA', 'L'):
                    img = (img.convert('RGBA')
                           if (img.mode == 'P' and 'transparency' in img.info)
                           else img.convert('RGB'))
            elif fmt == 'ICO':
                size_option = self.params.get('ico_size', 'original')
                if size_option == 'original':
                    w, h = img.size
                    side = min(w, h)
                    if w != h:
                        left = (w - side) // 2
                        top = (h - side) // 2
                        img = img.crop((left, top, left + side, top + side))
                else:
                    side = int(size_option.split('x')[0])
                    img = img.resize((side, side), Image.Resampling.LANCZOS)
                if img.mode != 'RGBA':
                    img = img.convert('RGBA')
                img.save(out_path, format='ICO',
                         sizes=[(img.width, img.height)])
                return True, ""
            elif fmt == 'TIFF':
                save_kwargs['compression'] = None

            img.save(out_path, **save_kwargs)
            return True, ""
        except Exception as e:
            return False, f"图片保存失败: {str(e)}"

    def _resize_and_crop(self, img):
        """缩放与裁剪相互独立：可只缩放、也可只裁剪，或组合。"""
        ow, oh = img.size
        tw = int(self.params.get('resize_width', 0))
        th = int(self.params.get('resize_height', 0))
        enable_resize = self.params.get('enable_resize', False)
        enable_crop = self.params.get('enable_crop', False)
        keep_ratio = self.params.get('keep_aspect', True)

        if enable_resize:
            if keep_ratio:
                ratio = (max(tw / ow, th / oh) if enable_crop
                         else min(tw / ow, th / oh))
                nw = max(1, int(round(ow * ratio)))
                nh = max(1, int(round(oh * ratio)))
                img = img.resize((nw, nh), Image.Resampling.LANCZOS)
            else:
                img = img.resize((tw, th), Image.Resampling.LANCZOS)

        if enable_crop and tw > 0 and th > 0 and img.size != (tw, th):
            w, h = img.size
            left = max(0, (w - tw) // 2)
            top = max(0, (h - th) // 2)
            cw = min(tw, w)
            ch = min(th, h)
            img = img.crop((left, top, left + cw, top + ch))
        return img

    # -------------------------------------------------- 底层执行
    def _kill_process(self):
        try:
            if self._ffmpeg_process and self._ffmpeg_process.poll() is None:
                self._ffmpeg_process.kill()
                try:
                    self._ffmpeg_process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    pass
        except Exception:
            pass

    def _run_ffmpeg(self, cmd):
        import queue as _queue
        import threading

        self._stderr_lines = []
        stderr_queue: "_queue.Queue" = _queue.Queue()

        try:
            self._ffmpeg_process = subprocess.Popen(
                cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                text=True, universal_newlines=True, bufsize=1
            )

            def _reader():
                try:
                    for line in iter(self._ffmpeg_process.stderr.readline, ''):
                        stderr_queue.put(line)
                except Exception:
                    pass
                finally:
                    try:
                        stderr_queue.put(None)
                    except Exception:
                        pass

            reader = threading.Thread(target=_reader, daemon=True)
            reader.start()

            duration_pattern = re.compile(
                r'Duration: (\d+):(\d{2}):(\d{2})\.(\d{2})')
            time_pattern = re.compile(r'time=(\d{2}):(\d{2}):(\d{2})\.(\d{2})')
            duration_sec = None

            while True:
                if (self.start_time and self.timeout > 0
                        and time.time() - self.start_time > self.timeout):
                    self._kill_process()
                    return False, f"转换超时（超过 {self.timeout} 秒）"
                if self._is_cancelled:
                    self._kill_process()
                    return False, "用户取消"

                try:
                    line = stderr_queue.get(timeout=0.2)
                except _queue.Empty:
                    if (self._ffmpeg_process.poll() is not None
                            and not reader.is_alive()):
                        break
                    continue

                if line is None:
                    break

                if not duration_sec:
                    m = duration_pattern.search(line)
                    if m:
                        h, mi, s, cs = map(int, m.groups())
                        duration_sec = h * 3600 + mi * 60 + s + cs / 100

                mt = time_pattern.search(line)
                if mt and duration_sec and duration_sec > 0:
                    h, mi, s, cs = map(int, mt.groups())
                    cur = h * 3600 + mi * 60 + s + cs / 100
                    progress = int((cur / duration_sec) * 100)
                    elapsed = (time.time() - self.start_time
                               if self.start_time else 1)
                    speed = cur / elapsed if elapsed > 0 else 0
                    eta = ((duration_sec - cur) / speed
                           if speed > 0 else 0)
                    self.progress.emit(progress, self.current_file,
                                       speed, eta)

                self._stderr_lines.append(line)

            self._ffmpeg_process.wait()
            if self._ffmpeg_process.returncode != 0:
                return False, translate_ffmpeg_error(
                    ''.join(self._stderr_lines))
            return True, ""
        except Exception as e:
            return False, str(e)
        finally:
            self._ffmpeg_process = None
