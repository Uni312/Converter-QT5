# -*- coding: utf-8 -*-
"""后台加载元数据 (独立 QThread)。"""

from PyQt5.QtCore import QThread, pyqtSignal

from utils.ffmpeg_utils import get_metadata
from utils.format_utils import format_metadata


class MetadataWorker(QThread):
    finished_text = pyqtSignal(str, str)  # (path, formatted_text)

    def __init__(self, file_path: str, parent=None):
        super().__init__(parent)
        self.file_path = file_path

    def run(self):
        try:
            text = format_metadata(get_metadata(self.file_path))
        except Exception as e:
            text = f"获取元数据失败: {e}"
        self.finished_text.emit(self.file_path, text)
