# -*- coding: utf-8 -*-
"""FFmpeg / FFprobe 相关工具"""

import json
import subprocess
import os
from functools import lru_cache
from config import FFMPEG_CMD, FFPROBE_CMD
from utils.file_utils import get_file_ext

# 图片扩展名——注意 .gif 不在其中：GIF 同时是图片容器和可转码视频源，
# 为统一"GIF→MP4 / 视频→GIF"都走视频管线，.gif 归 VIDEO_EXTS。
IMAGE_EXTS = {'.png', '.jpg', '.jpeg', '.bmp', '.tiff', '.tif', '.ico', '.webp'}
AUDIO_EXTS = {'.mp3', '.wav', '.flac', '.aac', '.m4a', '.ogg'}
VIDEO_EXTS = {'.mp4', '.avi', '.mkv', '.mov', '.webm', '.flv', '.wmv', '.gif'}

# 判定"video 流其实是图片"的编码集合——刻意不含 gif，
# 保证带/不带 ffprobe 时 GIF 都稳定归为 video。
IMAGE_CODECS = {'png', 'mjpeg', 'bmp', 'tiff', 'webp'}


@lru_cache(maxsize=1)
def check_ffmpeg() -> bool:
    try:
        subprocess.run([FFMPEG_CMD, '-version'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except FileNotFoundError:
        return False


@lru_cache(maxsize=1)
def check_ffprobe() -> bool:
    try:
        subprocess.run([FFPROBE_CMD, '-version'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except FileNotFoundError:
        return False


def _by_ext(ext: str) -> str:
    if ext in IMAGE_EXTS:
        return 'image'
    if ext in VIDEO_EXTS:
        return 'video'
    if ext in AUDIO_EXTS:
        return 'audio'
    return 'unknown'


@lru_cache(maxsize=1024)
def _get_file_type_cached(file_path: str, mtime: float, size: int) -> str:
    ext = get_file_ext(file_path)
    if ext in IMAGE_EXTS:
        return 'image'

    if not check_ffprobe():
        return _by_ext(ext)

    try:
        cmd = [FFPROBE_CMD, '-v', 'quiet', '-print_format', 'json',
               '-show_streams', file_path]
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        streams = json.loads(result.stdout).get('streams', [])
        if not streams:
            return _by_ext(ext)

        has_video = False
        has_audio = False
        all_video_are_image = True
        for stream in streams:
            ctype = stream.get('codec_type', '')
            cname = stream.get('codec_name', '')
            if ctype == 'video':
                has_video = True
                if cname not in IMAGE_CODECS:
                    all_video_are_image = False
            elif ctype == 'audio':
                has_audio = True

        if has_video and all_video_are_image and not has_audio:
            return 'image'
        if has_video:
            return 'video'
        if has_audio:
            return 'audio'
        return _by_ext(ext)
    except Exception:
        return _by_ext(ext)


def get_file_type_advanced(file_path: str) -> str:
    try:
        st = os.stat(file_path)
        mtime, size = st.st_mtime, st.st_size
    except Exception:
        mtime, size = 0.0, 0
    return _get_file_type_cached(file_path, mtime, size)


def is_image_file(file_path: str) -> bool:
    return get_file_type_advanced(file_path) == 'image'


def is_audio_file(file_path: str) -> bool:
    return get_file_type_advanced(file_path) == 'audio'


def is_video_file(file_path: str) -> bool:
    return get_file_type_advanced(file_path) == 'video'


def get_metadata(file_path: str) -> dict:
    if not check_ffprobe():
        return {"错误": "未找到 ffprobe，请安装 FFmpeg 并加入 PATH"}
    cmd = [FFPROBE_CMD, '-v', 'quiet', '-print_format', 'json',
           '-show_format', '-show_streams', file_path]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        return json.loads(result.stdout)
    except Exception as e:
        return {"错误": str(e)}


def split_args(extra: str) -> list:
    """支持单/双引号与反斜杠转义（对应 Java FfmpegUtils.splitArgs）。"""
    if not extra:
        return []
    out: list = []
    cur: list = []
    in_single = False
    in_double = False
    i = 0
    while i < len(extra):
        c = extra[i]
        if c == '\\' and i + 1 < len(extra):
            cur.append(extra[i + 1])
            i += 2
            continue
        if c == "'" and not in_double:
            in_single = not in_single
            i += 1
            continue
        if c == '"' and not in_single:
            in_double = not in_double
            i += 1
            continue
        if c.isspace() and not in_single and not in_double:
            if cur:
                out.append(''.join(cur))
                cur = []
            i += 1
            continue
        cur.append(c)
        i += 1
    if cur:
        out.append(''.join(cur))
    return out


def translate_ffmpeg_error(stderr: str) -> str:
    if not stderr:
        return "未知错误"
    if "No such file or directory" in stderr:
        return "文件不存在或路径错误"
    if "Invalid data found" in stderr:
        return "文件格式损坏或不支持"
    if "Codec not found" in stderr:
        return "缺少编解码器，请检查 FFmpeg 安装"
    if "Encoder not found" in stderr:
        return "编码器不可用，请更换编码或检查 FFmpeg 版本"
    if "Permission denied" in stderr:
        return "权限不足，无法写入输出文件"
    if "Connection refused" in stderr:
        return "网络连接被拒绝（若涉及网络流）"
    return stderr[:200] + ("..." if len(stderr) > 200 else "")
