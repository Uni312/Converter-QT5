# -*- coding: utf-8 -*-
"""视频参数 (对应 Java VideoParamPane)。"""

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
    QCheckBox, QSpinBox,
)


class VideoParamPane(QWidget):
    params_changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        # 视频主区
        self.video_main_widget = QWidget()
        vm = QVBoxLayout(self.video_main_widget)
        vm.setContentsMargins(0, 0, 0, 0)
        vm.setSpacing(6)

        # 行1
        row1 = QHBoxLayout()
        row1.setSpacing(10)
        row1.addWidget(QLabel("视频编码:"))
        self.codec_combo = QComboBox()
        self.codec_combo.addItems(["libx264", "libx265", "copy"])
        self.codec_combo.setFixedWidth(110)
        row1.addWidget(self.codec_combo)
        row1.addSpacing(10)

        row1.addWidget(QLabel("预设:"))
        self.preset_combo = QComboBox()
        self.preset_combo.addItems(
            ["ultrafast", "superfast", "veryfast", "faster",
             "fast", "medium", "slow", "slower", "veryslow"])
        self.preset_combo.setCurrentText("medium")
        self.preset_combo.setFixedWidth(110)
        row1.addWidget(self.preset_combo)
        row1.addSpacing(10)

        row1.addWidget(QLabel("CRF:"))
        self.crf_spin = QSpinBox()
        self.crf_spin.setRange(0, 51)
        self.crf_spin.setValue(23)
        self.crf_spin.setFixedWidth(70)
        row1.addWidget(self.crf_spin)
        row1.addSpacing(10)

        row1.addWidget(QLabel("像素格式:"))
        self.pixfmt_combo = QComboBox()
        self.pixfmt_combo.addItems(
            ["yuv420p", "yuv422p", "yuv444p", "rgb24", "same"])
        self.pixfmt_combo.setCurrentText("yuv420p")
        self.pixfmt_combo.setFixedWidth(100)
        row1.addWidget(self.pixfmt_combo)
        row1.addStretch()
        vm.addLayout(row1)

        # 行2
        row2 = QHBoxLayout()
        row2.setSpacing(10)
        row2.addWidget(QLabel("分辨率:"))
        self.resolution_combo = QComboBox()
        self.resolution_combo.addItems(
            ["original", "640x480", "1280x720", "1920x1080", "3840x2160"])
        self.resolution_combo.setFixedWidth(110)
        row2.addWidget(self.resolution_combo)
        row2.addSpacing(10)

        row2.addWidget(QLabel("帧率:"))
        self.framerate_combo = QComboBox()
        self.framerate_combo.addItems(["original", "24", "25", "30", "60"])
        self.framerate_combo.setFixedWidth(100)
        row2.addWidget(self.framerate_combo)
        row2.addSpacing(10)

        row2.addWidget(QLabel("音频编码:"))
        self.audio_codec_combo = QComboBox()
        self.audio_codec_combo.addItems(["aac", "mp3", "copy"])
        self.audio_codec_combo.setFixedWidth(80)
        row2.addWidget(self.audio_codec_combo)
        row2.addSpacing(10)

        row2.addWidget(QLabel("音频比特率:"))
        self.audio_bitrate_combo = QComboBox()
        self.audio_bitrate_combo.addItems(["128", "192", "256", "320"])
        self.audio_bitrate_combo.setFixedWidth(80)
        row2.addWidget(self.audio_bitrate_combo)
        row2.addStretch()
        vm.addLayout(row2)

        # 行3
        row3 = QHBoxLayout()
        row3.setSpacing(10)
        row3.addWidget(QLabel("硬件加速:"))
        self.hw_accel_combo = QComboBox()
        self.hw_accel_combo.addItems(
            ["无", "NVIDIA (CUDA)", "Intel (QSV)", "AMD (AMF)"])
        self.hw_accel_combo.setToolTip("选择硬件编码器（需对应显卡及驱动）")
        self.hw_accel_combo.setFixedWidth(140)
        row3.addWidget(self.hw_accel_combo)
        row3.addSpacing(20)
        self.hw_decode_cb = QCheckBox("启用硬件解码加速")
        self.hw_decode_cb.setToolTip("使用 -hwaccel 加速解码（可能提升性能）")
        row3.addWidget(self.hw_decode_cb)
        row3.addStretch()
        vm.addLayout(row3)

        layout.addWidget(self.video_main_widget)

        # GIF 行
        self.gif_widget = QWidget()
        gif = QHBoxLayout(self.gif_widget)
        gif.setContentsMargins(0, 0, 0, 0)
        gif.setSpacing(16)

        gif.addWidget(QLabel("GIF帧率:"))
        self.gif_fps_combo = QComboBox()
        self.gif_fps_combo.addItems(["5", "10", "15", "20", "25", "30"])
        self.gif_fps_combo.setCurrentText("10")
        self.gif_fps_combo.setFixedWidth(70)
        gif.addWidget(self.gif_fps_combo)
        gif.addSpacing(16)

        gif.addWidget(QLabel("GIF缩放:"))
        self.gif_scale_combo = QComboBox()
        self.gif_scale_combo.addItems(
            ["original", "640x480", "320x240", "160x120"])
        self.gif_scale_combo.setCurrentText("original")
        self.gif_scale_combo.setFixedWidth(110)
        gif.addWidget(self.gif_scale_combo)
        gif.addSpacing(16)

        gif.addWidget(QLabel("调色板:"))
        self.gif_palette_combo = QComboBox()
        self.gif_palette_combo.addItems(["optimized", "simple"])
        self.gif_palette_combo.setCurrentText("optimized")
        self.gif_palette_combo.setFixedWidth(100)
        gif.addWidget(self.gif_palette_combo)
        gif.addSpacing(16)

        gif.addWidget(QLabel("抖动:"))
        self.gif_dither_combo = QComboBox()
        self.gif_dither_combo.addItems(
            ["bayer", "none", "sierra2", "sierra2_4a"])
        self.gif_dither_combo.setCurrentText("bayer")
        self.gif_dither_combo.setFixedWidth(120)
        gif.addWidget(self.gif_dither_combo)
        gif.addStretch()

        self.gif_widget.setVisible(False)
        layout.addWidget(self.gif_widget)

        # 信号
        self.codec_combo.currentTextChanged.connect(self._on_changed)
        self.preset_combo.currentTextChanged.connect(self._on_changed)
        self.crf_spin.valueChanged.connect(self._on_changed)
        self.pixfmt_combo.currentTextChanged.connect(self._on_changed)
        self.resolution_combo.currentTextChanged.connect(self._on_changed)
        self.framerate_combo.currentTextChanged.connect(self._on_changed)
        self.audio_codec_combo.currentTextChanged.connect(self._on_changed)
        self.audio_bitrate_combo.currentTextChanged.connect(self._on_changed)
        self.hw_accel_combo.currentTextChanged.connect(self._on_changed)
        self.hw_decode_cb.toggled.connect(self._on_changed)
        self.gif_fps_combo.currentTextChanged.connect(self._on_changed)
        self.gif_scale_combo.currentTextChanged.connect(self._on_changed)
        self.gif_palette_combo.currentTextChanged.connect(self._on_changed)
        self.gif_dither_combo.currentTextChanged.connect(self._on_changed)

    def set_gif_mode(self, gif: bool):
        self.video_main_widget.setVisible(not gif)
        self.gif_widget.setVisible(gif)

    def set_converting(self, converting: bool):
        is_gif = self.gif_widget.isVisible()
        main_enabled = not converting and not is_gif
        for c in (self.codec_combo, self.preset_combo, self.crf_spin,
                  self.pixfmt_combo, self.resolution_combo,
                  self.framerate_combo, self.audio_codec_combo,
                  self.audio_bitrate_combo, self.hw_accel_combo,
                  self.hw_decode_cb):
            c.setEnabled(main_enabled)
        gif_enabled = not converting and is_gif
        for c in (self.gif_fps_combo, self.gif_scale_combo,
                  self.gif_palette_combo, self.gif_dither_combo):
            c.setEnabled(gif_enabled)

    def apply_to(self, params: dict):
        params['video_codec'] = self.codec_combo.currentText()
        params['preset'] = self.preset_combo.currentText()
        params['crf'] = self.crf_spin.value()
        params['pix_fmt'] = self.pixfmt_combo.currentText()
        params['resolution'] = self.resolution_combo.currentText()
        params['frame_rate'] = self.framerate_combo.currentText()
        params['audio_codec'] = self.audio_codec_combo.currentText()
        params['audio_bitrate'] = int(self.audio_bitrate_combo.currentText())
        params['hw_accel'] = self.hw_accel_combo.currentText()
        params['hw_decode'] = self.hw_decode_cb.isChecked()
        params['gif_fps'] = float(self.gif_fps_combo.currentText())
        params['gif_scale'] = self.gif_scale_combo.currentText()
        params['gif_palette'] = self.gif_palette_combo.currentText()
        params['gif_dither'] = self.gif_dither_combo.currentText()

    def _on_changed(self, *args):
        self.params_changed.emit()
