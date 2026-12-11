# -*- coding: utf-8 -*-
"""高级选项 (对应 Java AdvancedPane)。"""

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import (
    QWidget, QHBoxLayout, QLabel, QLineEdit, QPushButton, QCheckBox,
)

from ui.widgets.titled_pane import TitledPane


class AdvancedPane(TitledPane):
    choose_audio_source = pyqtSignal()
    params_changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__("高级选项", expanded=False, parent=parent)
        layout = self.content_layout

        args_row = QHBoxLayout()
        self.advanced_enable_cb = QCheckBox("启用高级参数")
        args_row.addWidget(self.advanced_enable_cb)
        self.extra_args_edit = QLineEdit()
        self.extra_args_edit.setPlaceholderText("例如: -tune film -b:v 5M")
        self.extra_args_edit.setEnabled(False)
        args_row.addWidget(self.extra_args_edit, 1)
        layout.addLayout(args_row)

        self.mux_source_row = QWidget()
        mux = QHBoxLayout(self.mux_source_row)
        mux.setContentsMargins(0, 0, 0, 0)
        mux.addWidget(QLabel("混流音频:"))
        self.audio_source_edit = QLineEdit()
        self.audio_source_edit.setReadOnly(True)
        self.audio_source_edit.setPlaceholderText("选择用于混流的音频文件")
        mux.addWidget(self.audio_source_edit, 1)
        self.audio_source_btn = QPushButton("选择")
        mux.addWidget(self.audio_source_btn)
        self.mux_source_row.setVisible(False)
        layout.addWidget(self.mux_source_row)

        self.advanced_enable_cb.toggled.connect(
            self.extra_args_edit.setEnabled)
        self.advanced_enable_cb.toggled.connect(self.params_changed)
        self.extra_args_edit.textChanged.connect(self.params_changed)
        self.audio_source_btn.clicked.connect(self.choose_audio_source)

    def set_mux_visible(self, v: bool):
        self.mux_source_row.setVisible(v)

    def get_audio_source(self) -> str:
        return self.audio_source_edit.text()

    def set_audio_source(self, s: str):
        self.audio_source_edit.setText(s)

    def is_advanced_enabled(self) -> bool:
        return self.advanced_enable_cb.isChecked()

    def set_advanced_enabled(self, v: bool):
        self.advanced_enable_cb.setChecked(v)

    def set_extra_args(self, args: str):
        self.extra_args_edit.setText(args)

    def set_converting(self, converting: bool):
        self.advanced_enable_cb.setEnabled(not converting)
        self.extra_args_edit.setEnabled(
            not converting and self.advanced_enable_cb.isChecked())
        self.audio_source_btn.setEnabled(not converting)

    def apply_to(self, params: dict):
        params['extra_args'] = (
            self.extra_args_edit.text().strip()
            if self.advanced_enable_cb.isChecked() else "")
        params['audio_source'] = self.audio_source_edit.text()
