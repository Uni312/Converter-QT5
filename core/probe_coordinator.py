# -*- coding: utf-8 -*-
"""IO 调度器 (对应 Java ProbeCoordinator)。

单线程执行所有 ffprobe / 元数据 / 环境探测，结果通过信号回主线程。
"""

from concurrent.futures import ThreadPoolExecutor

from PyQt5.QtCore import QObject, pyqtSignal

from utils.ffmpeg_utils import (
    check_ffmpeg, check_ffprobe, get_file_type_advanced, get_metadata,
)
from utils.format_utils import format_metadata


class ProbeCoordinator(QObject):
    type_probed = pyqtSignal(str, str)          # path, type
    metadata_ready = pyqtSignal(str, str)       # path, text
    environment_checked = pyqtSignal(bool, bool)  # ffmpeg, ffprobe

    def __init__(self, parent=None):
        super().__init__(parent)
        self._executor = ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="probe-worker")

    def probe_type(self, path: str):
        def _work():
            try:
                t = get_file_type_advanced(path)
            except Exception:
                t = "unknown"
            self.type_probed.emit(path, t)
        self._executor.submit(_work)

    def probe_metadata(self, path: str):
        def _work():
            try:
                text = format_metadata(get_metadata(path))
            except Exception as e:
                text = f"获取元数据失败: {e}"
            self.metadata_ready.emit(path, text)
        self._executor.submit(_work)

    def check_environment(self):
        def _work():
            ff = check_ffmpeg()
            fp = check_ffprobe()
            self.environment_checked.emit(ff, fp)
        self._executor.submit(_work)

    def submit(self, fn):
        self._executor.submit(fn)

    def shutdown(self):
        self._executor.shutdown(wait=False, cancel_futures=True)
