# -*- coding: utf-8 -*-
"""基本设置 (对应 Java BasicSettingsPane)。"""

import multiprocessing
import os
import sys

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import (
    QWidget, QHBoxLayout, QLabel, QComboBox, QLineEdit, QPushButton,
    QSpinBox, QCheckBox, QProgressBar,
)

from ui.widgets.titled_pane import TitledPane, field_row


class BasicSettingsPane(TitledPane):
    type_changed = pyqtSignal(str)
    mode_changed = pyqtSignal(str)
    format_changed = pyqtSignal(str)
    convert_clicked = pyqtSignal()
    cancel_clicked = pyqtSignal()
    browse_clicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__("基本设置", expanded=True, parent=parent)
        layout = self.content_layout

        # 行1
        row1 = QHBoxLayout()
        row1.setSpacing(10)

        self.type_combo = QComboBox()
        self.type_combo.blockSignals(True)
        self.type_combo.addItems(["图片", "音频", "视频"])
        self.type_combo.blockSignals(False)
        self.type_combo.setFixedWidth(90)
        row1.addWidget(field_row("类型:", self.type_combo))

        self.format_combo = QComboBox()
        self.format_combo.setFixedWidth(110)
        row1.addWidget(field_row("格式:", self.format_combo))

        self.mode_combo = QComboBox()
        self.mode_combo.blockSignals(True)
        self.mode_combo.addItems(["转换"])
        self.mode_combo.blockSignals(False)
        self.mode_combo.setFixedWidth(110)
        row1.addWidget(field_row("模式:", self.mode_combo))

        self.concurrent_spin = QSpinBox()
        self.concurrent_spin.setRange(1, 16)
        self.concurrent_spin.setValue(min(multiprocessing.cpu_count(), 8))
        self.concurrent_spin.setFixedWidth(80)
        row1.addWidget(field_row("并发:", self.concurrent_spin))

        self.timeout_spin = QSpinBox()
        self.timeout_spin.setRange(10, 3600)
        self.timeout_spin.setValue(300)
        self.timeout_spin.setFixedWidth(100)
        row1.addWidget(field_row("超时(秒):", self.timeout_spin))

        self.overwrite_cb = QCheckBox("覆盖已有文件")
        self.overwrite_cb.setChecked(True)
        row1.addWidget(self.overwrite_cb)
        row1.addStretch()
        layout.addLayout(row1)

        # 行2：输出目录
        output_row = QHBoxLayout()
        output_row.addWidget(QLabel("输出目录:"))
        self.output_edit = QLineEdit()
        self.output_edit.setReadOnly(True)
        self.output_edit.setText(
            os.path.dirname(os.path.abspath(sys.argv[0])))
        output_row.addWidget(self.output_edit, 1)
        self.output_btn = QPushButton("浏览")
        output_row.addWidget(self.output_btn)
        layout.addLayout(output_row)

        # 行3：动作
        action_row = QHBoxLayout()
        self.convert_btn = QPushButton("开始转换")
        action_row.addWidget(self.convert_btn)
        self.cancel_btn = QPushButton("取消")
        self.cancel_btn.setEnabled(False)
        action_row.addWidget(self.cancel_btn)

        self.overall_progress_bar = QProgressBar()
        self.overall_progress_bar.setValue(0)
        self.overall_progress_bar.setFormat("总进度 %p%")
        self.overall_progress_bar.setFixedWidth(200)
        action_row.addWidget(self.overall_progress_bar)

        self.task_progress_bar = QProgressBar()
        self.task_progress_bar.setValue(0)
        self.task_progress_bar.setFormat("当前 %p%")
        self.task_progress_bar.setFixedWidth(150)
        action_row.addWidget(self.task_progress_bar)

        self.detail_label = QLabel("就绪")
        self.detail_label.setStyleSheet("color: #666;")
        self.detail_label.setMinimumWidth(220)
        action_row.addWidget(self.detail_label, 1)
        layout.addLayout(action_row)

        # 接线
        self.type_combo.currentTextChanged.connect(self.type_changed)
        self.mode_combo.currentTextChanged.connect(self.mode_changed)
        self.format_combo.currentTextChanged.connect(self.format_changed)
        self.convert_btn.clicked.connect(self.convert_clicked)
        self.cancel_btn.clicked.connect(self.cancel_clicked)
        self.output_btn.clicked.connect(self.browse_clicked)

    # ------------------------------------------------------- Getter
    def get_type(self) -> str:
        return self.type_combo.currentText()

    def get_format(self) -> str:
        return self.format_combo.currentText()

    def get_mode(self) -> str:
        return self.mode_combo.currentText()

    def get_output_dir(self) -> str:
        return self.output_edit.text()

    def get_concurrency(self) -> int:
        return self.concurrent_spin.value()

    def get_timeout(self) -> int:
        return self.timeout_spin.value()

    def is_overwrite(self) -> bool:
        return self.overwrite_cb.isChecked()

    # ------------------------------------------------------- Setter
    def set_type(self, t: str):
        self.type_combo.setCurrentText(t)

    def set_format(self, f: str):
        self.format_combo.setCurrentText(f)

    def set_mode(self, m: str):
        self.mode_combo.setCurrentText(m)

    def set_output_dir(self, d: str):
        self.output_edit.setText(d)

    def set_concurrency(self, c: int):
        self.concurrent_spin.setValue(c)

    def set_timeout(self, t: int):
        self.timeout_spin.setValue(t)

    def set_overwrite(self, b: bool):
        self.overwrite_cb.setChecked(b)

    # ------------------------------------------------------- 状态
    def set_converting(self, converting: bool):
        self.convert_btn.setEnabled(not converting)
        self.cancel_btn.setEnabled(converting)
        self.type_combo.setEnabled(not converting)
        self.format_combo.setEnabled(not converting)
        self.mode_combo.setEnabled(not converting)
        self.concurrent_spin.setEnabled(not converting)
        self.timeout_spin.setEnabled(not converting)
        self.output_btn.setEnabled(not converting)
        self.overwrite_cb.setEnabled(not converting)

    def set_overall_progress(self, p: int):
        self.overall_progress_bar.setValue(p)

    def set_task_progress(self, p: int):
        self.task_progress_bar.setValue(p)

    def set_detail(self, s: str):
        self.detail_label.setText(s)

    def set_convert_text(self, text: str):
        self.convert_btn.setText(text)

    # ------------------------------------------------------- 参数
    def apply_to(self, params: dict):
        type_map = {'图片': 'image', '音频': 'audio', '视频': 'video'}
        mode_map = {'转换': 'convert', '提取音频': 'extract_audio',
                    '混流': 'mux'}
        params['target_type'] = type_map[self.type_combo.currentText()]
        params['target_format'] = self.format_combo.currentText()
        params['operation_mode'] = mode_map.get(
            self.mode_combo.currentText(), 'convert')
        params['overwrite'] = self.overwrite_cb.isChecked()
        params['timeout'] = self.timeout_spin.value()
