# -*- coding: utf-8 -*-
"""预览 (对应 Java PreviewPane): 媒体播放 + 波形 + 缩略图。"""

import os
import subprocess
import sys

import matplotlib
matplotlib.use('Qt5Agg')
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

from PyQt5.QtCore import Qt, QUrl, pyqtSignal
from PyQt5.QtGui import QPixmap, QImageReader
from PyQt5.QtMultimedia import QMediaPlayer, QMediaContent
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QSlider, QStackedWidget, QSizePolicy, QMessageBox,
)

from config import FFMPEG_CMD
from ui.workers.waveform_worker import WaveformWorker
from utils.file_utils import get_file_size_str
from utils.ffmpeg_utils import get_file_type_advanced, is_image_file


class PreviewPane(QWidget):
    external_play_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._current_media_path = ""
        self._waveform_worker = None
        self._is_slider_dragging = False

        self.stack = QStackedWidget()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self.stack)

        self._build_media_page()
        self._build_image_page()

        self.player = QMediaPlayer()
        self.player.mediaStatusChanged.connect(self._on_media_status_changed)
        self.player.stateChanged.connect(self._on_player_state_changed)
        if hasattr(self.player, 'errorOccurred'):
            self.player.errorOccurred.connect(self._on_player_error)
        else:
            self.player.error.connect(self._on_player_error)
        self.player.positionChanged.connect(self._on_player_position_changed)

    # ---------------------------------------------------------- 构建
    def _build_media_page(self):
        self.media_page = QWidget()
        layout = QVBoxLayout(self.media_page)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setAlignment(Qt.AlignCenter)

        self.waveform_canvas = FigureCanvas(Figure(figsize=(5, 2)))
        self.waveform_ax = self.waveform_canvas.figure.subplots()
        self._clear_waveform()
        self.waveform_canvas.figure.tight_layout(pad=0)
        layout.addWidget(self.waveform_canvas)

        self.audio_label = QLabel("选择音频/视频文件以播放")
        self.audio_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.audio_label)

        ctrl = QHBoxLayout()
        ctrl.addStretch()
        self.play_btn = QPushButton("播放")
        self.pause_btn = QPushButton("暂停")
        self.stop_btn = QPushButton("停止")
        self.external_play_btn = QPushButton("外部播放")
        self.play_btn.clicked.connect(self._play)
        self.pause_btn.clicked.connect(self._pause)
        self.stop_btn.clicked.connect(self._stop)
        self.external_play_btn.clicked.connect(
            self.external_play_requested.emit)
        self.external_play_btn.setEnabled(False)
        ctrl.addWidget(self.play_btn)
        ctrl.addWidget(self.pause_btn)
        ctrl.addWidget(self.stop_btn)
        ctrl.addWidget(self.external_play_btn)
        ctrl.addStretch()
        layout.addLayout(ctrl)

        self.time_slider = QSlider(Qt.Horizontal)
        self.time_slider.setRange(0, 0)
        self.time_slider.sliderPressed.connect(self._on_slider_pressed)
        self.time_slider.sliderReleased.connect(self._on_slider_released)
        layout.addWidget(self.time_slider)

        self.stack.addWidget(self.media_page)

    def _build_image_page(self):
        self.image_page = QWidget()
        layout = QVBoxLayout(self.image_page)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setAlignment(Qt.AlignCenter)

        self.thumbnail_label = QLabel("选择图片文件以查看缩略图")
        self.thumbnail_label.setAlignment(Qt.AlignCenter)
        self.thumbnail_label.setMinimumSize(200, 150)
        self.thumbnail_label.setSizePolicy(
            QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.thumbnail_label.setStyleSheet(
            "border: 1px dashed #aaa; background: #fafafa; color: #888;")
        layout.addWidget(self.thumbnail_label, 1)

        self.thumbnail_info_label = QLabel("")
        self.thumbnail_info_label.setAlignment(Qt.AlignCenter)
        self.thumbnail_info_label.setStyleSheet("color: #666;")
        layout.addWidget(self.thumbnail_info_label)

        self.stack.addWidget(self.image_page)

    # ---------------------------------------------------------- 对外
    def switch_to_image_mode(self):
        self.stack.setCurrentWidget(self.image_page)
        self._stop()

    def switch_to_media_mode(self):
        self.stack.setCurrentWidget(self.media_page)

    def show_thumbnail(self, file_path: str):
        if not file_path or not os.path.exists(file_path):
            self.thumbnail_label.clear()
            self.thumbnail_label.setText("选择图片文件以查看缩略图")
            self.thumbnail_info_label.setText("")
            return
        if not is_image_file(file_path):
            self.thumbnail_label.clear()
            self.thumbnail_label.setText("当前文件不是图片")
            self.thumbnail_info_label.setText("")
            return

        reader = QImageReader(file_path)
        reader.setAutoTransform(True)
        original_size = reader.size()
        if original_size.isValid() and original_size.width() > 0:
            preview = original_size.scaled(1200, 600, Qt.KeepAspectRatio)
            if (preview.width() < original_size.width()
                    or preview.height() < original_size.height()):
                reader.setScaledSize(preview)
        image = reader.read()
        if image.isNull():
            self.thumbnail_label.clear()
            self.thumbnail_label.setText("无法加载图片")
            self.thumbnail_info_label.setText("")
            return

        pixmap = QPixmap.fromImage(image)
        max_w, max_h = 600, 300
        if pixmap.width() > max_w or pixmap.height() > max_h:
            pixmap = pixmap.scaled(max_w, max_h, Qt.KeepAspectRatio,
                                   Qt.SmoothTransformation)
        self.thumbnail_label.setPixmap(pixmap)
        w = original_size.width() if original_size.isValid() else image.width()
        h = original_size.height() if original_size.isValid() else image.height()
        self.thumbnail_info_label.setText(
            f"{w} × {h}  ·  {get_file_size_str(file_path)}")

    def show_media(self, file_path: str):
        self._stop()
        self.player.setMedia(QMediaContent())
        try:
            self.player.setMedia(QMediaContent(QUrl.fromLocalFile(file_path)))
            self.play_btn.setEnabled(True)
            self.pause_btn.setEnabled(False)
            self.stop_btn.setEnabled(False)
            self.time_slider.setRange(0, 0)
            self._current_media_path = file_path
            self._start_waveform(file_path)
            self.audio_label.setText(os.path.basename(file_path))
            self.external_play_btn.setEnabled(True)
        except Exception as e:
            self.audio_label.setText(f"预览初始化失败: {str(e)}")
            self.play_btn.setEnabled(False)
            self.external_play_btn.setEnabled(False)

    def show_no_media(self, msg: str):
        self.audio_label.setText(msg)
        self.play_btn.setEnabled(False)
        self.pause_btn.setEnabled(False)
        self.stop_btn.setEnabled(False)
        self.time_slider.setRange(0, 0)
        self.external_play_btn.setEnabled(False)

    def clear(self):
        self._stop()
        self.player.setMedia(QMediaContent())
        self._clear_waveform()
        self.audio_label.setText("选择音频/视频文件以播放")
        self.thumbnail_label.clear()
        self.thumbnail_label.setText("选择图片文件以查看缩略图")
        self.thumbnail_info_label.setText("")
        self.external_play_btn.setEnabled(False)
        self._current_media_path = ""

    def stop_audio(self):
        self._stop()

    def dispose(self):
        if self._waveform_worker is not None:
            try:
                self._waveform_worker.finished_data.disconnect()
            except Exception:
                pass
            self._waveform_worker = None
        self._stop()
        self.player.setMedia(QMediaContent())

    def get_current_media_path(self) -> str:
        return self._current_media_path

    # ---------------------------------------------------------- 内部
    def _play(self):
        if self.player.mediaStatus() == QMediaPlayer.NoMedia:
            return
        self.player.play()
        self.play_btn.setEnabled(False)
        self.pause_btn.setEnabled(True)
        self.stop_btn.setEnabled(True)

    def _pause(self):
        self.player.pause()
        self.play_btn.setEnabled(True)
        self.pause_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)

    def _stop(self):
        self.player.stop()
        self.play_btn.setEnabled(
            self.player.mediaStatus() != QMediaPlayer.NoMedia)
        self.pause_btn.setEnabled(False)
        self.stop_btn.setEnabled(False)
        self.time_slider.setValue(0)
        if self.player.mediaStatus() == QMediaPlayer.NoMedia:
            self.external_play_btn.setEnabled(False)

    def _on_slider_pressed(self):
        self._is_slider_dragging = True

    def _on_slider_released(self):
        self._is_slider_dragging = False
        self.player.setPosition(self.time_slider.value())

    def _on_player_position_changed(self, pos):
        if not self._is_slider_dragging:
            self.time_slider.setValue(pos)

    def _on_media_status_changed(self, status):
        if status == QMediaPlayer.LoadedMedia:
            d = self.player.duration()
            if d > 0:
                self.time_slider.setRange(0, d)
        elif status == QMediaPlayer.EndOfMedia:
            self._stop()

    def _on_player_state_changed(self, state):
        if state == QMediaPlayer.StoppedState:
            self.play_btn.setEnabled(True)
            self.pause_btn.setEnabled(False)
            self.stop_btn.setEnabled(False)
            self.time_slider.setValue(0)

    def _on_player_error(self, *args):
        self._stop()
        error_str = self.player.errorString()
        self.audio_label.setText(f"播放失败: {error_str}")

    # 波形
    def _start_waveform(self, file_path: str):
        if self._waveform_worker is not None:
            try:
                self._waveform_worker.finished_data.disconnect()
            except Exception:
                pass
            self._waveform_worker = None
        worker = WaveformWorker(file_path, FFMPEG_CMD, self)
        worker.finished_data.connect(
            lambda data, fp=file_path: self._on_waveform_ready(fp, data))
        self._waveform_worker = worker
        worker.start()

    def _on_waveform_ready(self, file_path: str, samples):
        if file_path != self._current_media_path:
            return
        if samples is None:
            self._clear_waveform()
            return
        self._draw_waveform(samples)

    def _clear_waveform(self):
        try:
            self.waveform_ax.clear()
            self.waveform_ax.set_facecolor('#f0f0f0')
            for spine in ('top', 'right', 'bottom', 'left'):
                self.waveform_ax.spines[spine].set_visible(False)
            self.waveform_ax.set_xticks([])
            self.waveform_ax.set_yticks([])
            self.waveform_canvas.draw()
        except Exception:
            pass

    def _draw_waveform(self, samples):
        try:
            self.waveform_ax.clear()
            self.waveform_ax.set_facecolor('#f0f0f0')
            for spine in ('top', 'right', 'bottom', 'left'):
                self.waveform_ax.spines[spine].set_visible(False)
            self.waveform_ax.fill_between(
                range(len(samples)), -samples, samples,
                facecolor='#1f77b4', alpha=0.7)
            self.waveform_ax.set_xlim(0, len(samples))
            self.waveform_ax.set_ylim(-1, 1)
            self.waveform_ax.set_xticks([])
            self.waveform_ax.set_yticks([])
            self.waveform_canvas.draw()
        except Exception:
            pass
