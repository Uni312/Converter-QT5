# -*- coding: utf-8 -*-
"""后台提取音频波形采样 (独立 QThread)。"""

import subprocess

import numpy as np
from PyQt5.QtCore import QThread, pyqtSignal


class WaveformWorker(QThread):
    finished_data = pyqtSignal(object)  # np.ndarray 或 None

    def __init__(self, file_path: str, ffmpeg_cmd: str, parent=None):
        super().__init__(parent)
        self.file_path = file_path
        self.ffmpeg_cmd = ffmpeg_cmd

    def run(self):
        try:
            cmd = [self.ffmpeg_cmd, '-i', self.file_path,
                   '-f', 'wav', '-ac', '1', '-ar', '8000', '-t', '600',
                   'pipe:1']
            proc = subprocess.Popen(
                cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            raw, _ = proc.communicate()
            if proc.returncode != 0 or len(raw) < 44:
                self.finished_data.emit(None)
                return
            pos = raw.find(b'data', 12)
            audio_bytes = raw[(pos + 8)
                              if pos >= 0 and pos + 8 <= len(raw) else 44:]
            if not audio_bytes:
                self.finished_data.emit(None)
                return
            samples = np.frombuffer(
                audio_bytes, dtype=np.int16).astype(np.float32) / 32768.0
            if len(samples) == 0:
                self.finished_data.emit(None)
                return
            step = max(1, len(samples) // 2000)
            self.finished_data.emit(samples[::step])
        except Exception:
            self.finished_data.emit(None)
