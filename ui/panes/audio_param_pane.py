# -*- coding: utf-8 -*-
"""音频参数 (对应 Java AudioParamPane)。"""

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
)

AUDIO_PRESET_DEFAULT = "默认"
AUDIO_PRESET_CD = "CD 音质 (44.1kHz / 16bit / 立体声)"
AUDIO_PRESET_WAV_HQ = "WAV 高品质 (96kHz / 32bit / 立体声)"


class AudioParamPane(QWidget):
    params_changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._applying = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        # 行1：预设
        row1 = QHBoxLayout()
        row1.addWidget(QLabel("预设:"))
        self.preset_combo = QComboBox()
        self.preset_combo.addItems([AUDIO_PRESET_DEFAULT, AUDIO_PRESET_CD])
        self.preset_combo.setMinimumWidth(280)
        row1.addWidget(self.preset_combo)
        row1.addStretch()
        layout.addLayout(row1)

        # 行2：明细
        row2 = QHBoxLayout()
        row2.setSpacing(16)
        row2.addWidget(QLabel("比特率(kbps):"))
        self.bitrate_combo = QComboBox()
        self.bitrate_combo.addItems(["128", "192", "256", "320"])
        self.bitrate_combo.setCurrentText("320")
        self.bitrate_combo.setFixedWidth(80)
        row2.addWidget(self.bitrate_combo)
        row2.addSpacing(16)

        row2.addWidget(QLabel("采样率(Hz):"))
        self.samplerate_combo = QComboBox()
        self.samplerate_combo.addItems(["44100", "48000", "96000"])
        self.samplerate_combo.setCurrentText("48000")
        self.samplerate_combo.setFixedWidth(100)
        row2.addWidget(self.samplerate_combo)
        row2.addSpacing(16)

        row2.addWidget(QLabel("声道:"))
        self.channels_combo = QComboBox()
        self.channels_combo.addItems(["1", "2"])
        self.channels_combo.setCurrentText("2")
        self.channels_combo.setFixedWidth(60)
        row2.addWidget(self.channels_combo)
        row2.addSpacing(16)

        row2.addWidget(QLabel("位深度(WAV):"))
        self.bitdepth_combo = QComboBox()
        self.bitdepth_combo.addItems(["16", "24", "32"])
        self.bitdepth_combo.setEnabled(False)
        self.bitdepth_combo.setFixedWidth(60)
        row2.addWidget(self.bitdepth_combo)
        row2.addStretch()
        layout.addLayout(row2)

        self.preset_combo.currentTextChanged.connect(self._on_preset_changed)
        self.bitrate_combo.currentTextChanged.connect(self._on_manual_changed)
        self.samplerate_combo.currentTextChanged.connect(
            self._on_manual_changed)
        self.channels_combo.currentTextChanged.connect(self._on_manual_changed)
        self.bitdepth_combo.currentTextChanged.connect(
            self._on_manual_changed)

    # ------------------------------------------------------- 对外接口
    def set_bitdepth_enabled(self, enabled: bool):
        self.bitdepth_combo.setEnabled(enabled)
        self.bitrate_combo.setEnabled(not enabled)

        cur = self.preset_combo.currentText()
        self._applying = True
        try:
            self.preset_combo.blockSignals(True)
            self.preset_combo.clear()
            self.preset_combo.addItem(AUDIO_PRESET_DEFAULT)
            if enabled:
                self.preset_combo.addItem(AUDIO_PRESET_WAV_HQ)
            self.preset_combo.addItem(AUDIO_PRESET_CD)
            idx = self.preset_combo.findText(cur)
            if idx >= 0:
                self.preset_combo.setCurrentIndex(idx)
            else:
                self.preset_combo.setCurrentIndex(0)
                if (not enabled
                        and self.samplerate_combo.currentText() == "96000"):
                    self.samplerate_combo.setCurrentText("48000")
            self.preset_combo.blockSignals(False)
        finally:
            self._applying = False

    def apply_wav_high_quality(self):
        idx = self.preset_combo.findText(AUDIO_PRESET_WAV_HQ)
        if idx >= 0:
            self.preset_combo.setCurrentIndex(idx)

    def get_preset(self) -> str:
        return self.preset_combo.currentText()

    def set_preset(self, preset: str):
        if not preset:
            return
        idx = self.preset_combo.findText(preset)
        if idx >= 0:
            self._applying = True
            try:
                self.preset_combo.setCurrentIndex(idx)
            finally:
                self._applying = False

    def set_converting(self, converting: bool):
        self.preset_combo.setEnabled(not converting)
        self.bitrate_combo.setEnabled(not converting
                                      and not self.bitdepth_combo.isEnabled())
        self.samplerate_combo.setEnabled(not converting)
        self.channels_combo.setEnabled(not converting)
        self.bitdepth_combo.setEnabled(
            not converting and self.bitdepth_combo.isEnabled())

    def apply_to(self, params: dict):
        params['bitrate'] = int(self.bitrate_combo.currentText())
        params['sample_rate'] = int(self.samplerate_combo.currentText())
        params['channels'] = int(self.channels_combo.currentText())
        params['bit_depth'] = int(self.bitdepth_combo.currentText())
        params['audio_preset'] = self.preset_combo.currentText()

    # ------------------------------------------------------- 内部
    def _on_preset_changed(self, preset: str):
        if self._applying or not preset:
            return
        self._applying = True
        try:
            if preset == AUDIO_PRESET_WAV_HQ:
                self.samplerate_combo.setCurrentText("96000")
                self.channels_combo.setCurrentText("2")
                if self.bitdepth_combo.isEnabled():
                    self.bitdepth_combo.setCurrentText("32")
            elif preset == AUDIO_PRESET_CD:
                self.samplerate_combo.setCurrentText("44100")
                self.channels_combo.setCurrentText("2")
                if self.bitdepth_combo.isEnabled():
                    self.bitdepth_combo.setCurrentText("16")
        finally:
            self._applying = False
        self.params_changed.emit()

    def _on_manual_changed(self, *args):
        if self._applying:
            return
        if self.preset_combo.currentText() != AUDIO_PRESET_DEFAULT:
            self._applying = True
            try:
                self.preset_combo.blockSignals(True)
                self.preset_combo.setCurrentIndex(0)
                self.preset_combo.blockSignals(False)
            finally:
                self._applying = False
        self.params_changed.emit()
