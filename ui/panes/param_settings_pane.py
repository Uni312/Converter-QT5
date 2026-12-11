# -*- coding: utf-8 -*-
"""参数设置容器 (对应 Java ParamSettingsPane)。"""

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import QWidget, QVBoxLayout

from ui.widgets.titled_pane import TitledPane
from ui.panes.image_param_pane import ImageParamPane
from ui.panes.audio_param_pane import AudioParamPane
from ui.panes.video_param_pane import VideoParamPane


class ParamSettingsPane(TitledPane):
    params_changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__("参数设置", expanded=True, parent=parent)

        self.image_pane = ImageParamPane()
        self.audio_pane = AudioParamPane()
        self.video_pane = VideoParamPane()

        container = QWidget()
        v = QVBoxLayout(container)
        v.setContentsMargins(0, 0, 0, 0)
        v.addWidget(self.image_pane)
        v.addWidget(self.audio_pane)
        v.addWidget(self.video_pane)
        self.content_layout.addWidget(container)

        self.image_pane.params_changed.connect(self.params_changed)
        self.audio_pane.params_changed.connect(self.params_changed)
        self.video_pane.params_changed.connect(self.params_changed)

        self.show_for_type("音频")

    def show_for_type(self, t: str):
        self.image_pane.setVisible(t == "图片")
        self.audio_pane.setVisible(t == "音频")
        self.video_pane.setVisible(t == "视频")

    def set_gif_mode(self, gif: bool):
        self.video_pane.set_gif_mode(gif)

    def set_audio_bitdepth_enabled(self, enabled: bool):
        self.audio_pane.set_bitdepth_enabled(enabled)

    def apply_wav_high_quality(self):
        self.audio_pane.apply_wav_high_quality()

    def set_converting(self, converting: bool):
        self.image_pane.set_converting(converting)
        self.audio_pane.set_converting(converting)
        self.video_pane.set_converting(converting)

    def apply_to(self, params: dict, type_str: str):
        if type_str == "图片":
            self.image_pane.apply_to(params)
        elif type_str == "音频":
            self.audio_pane.apply_to(params)
        else:
            self.video_pane.apply_to(params)
