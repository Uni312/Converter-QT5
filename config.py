# -*- coding: utf-8 -*-
"""全局配置：FFmpeg / FFprobe 路径检测（对应 Java AppConfig）。"""
import os
import sys


def _find_executable(name: str) -> str:
    base_dir = os.path.dirname(os.path.abspath(sys.argv[0]))
    candidates = [
        os.path.join(base_dir, "library", "ffmpeg", "bin", name),
        os.path.join(base_dir, "library", "ffmpeg", name),
        os.path.join(base_dir, "ffmpeg", "bin", name),
        os.path.join(base_dir, "ffmpeg", name),
        os.path.join(base_dir, "library", "ffmpeg", "bin", name + ".exe"),
        os.path.join(base_dir, "library", "ffmpeg", name + ".exe"),
        os.path.join(base_dir, "ffmpeg", "bin", name + ".exe"),
        os.path.join(base_dir, "ffmpeg", name + ".exe"),
    ]
    for cand in candidates:
        if os.path.isfile(cand):
            return cand
    return name


def get_local_ffmpeg_path() -> str:
    return _find_executable("ffmpeg")


def get_local_ffprobe_path() -> str:
    return _find_executable("ffprobe")


FFMPEG_CMD = get_local_ffmpeg_path()
FFPROBE_CMD = get_local_ffprobe_path()
