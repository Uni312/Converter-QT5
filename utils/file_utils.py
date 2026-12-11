# -*- coding: utf-8 -*-
"""文件相关工具函数"""

import os
from pathlib import Path


def get_file_size_str(file_path: str) -> str:
    try:
        size = os.path.getsize(file_path)
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024.0:
                return f"{size:.1f} {unit}"
            size /= 1024.0
        return f"{size:.1f} TB"
    except Exception:
        return "未知"


def get_file_ext(file_path: str) -> str:
    return Path(file_path).suffix.lower()


def get_unique_path(path: str, overwrite: bool) -> str:
    """只在文件名部分找扩展名，避免目录名中的点被误判。"""
    if overwrite:
        return path
    if not os.path.exists(path):
        return path
    parent = os.path.dirname(path)
    name = os.path.basename(path)
    dot = name.rfind('.')
    if dot <= 0:
        base, ext = name, ''
    else:
        base, ext = name[:dot], name[dot:]
    counter = 1
    while True:
        candidate = f"{base} ({counter}){ext}"
        cand_path = os.path.join(parent, candidate) if parent else candidate
        if not os.path.exists(cand_path):
            return cand_path
        counter += 1
