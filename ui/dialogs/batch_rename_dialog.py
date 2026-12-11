# -*- coding: utf-8 -*-
"""批量重命名对话框"""

import os

from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
    QLineEdit, QListWidget, QPushButton,
)


class BatchRenameDialog(QDialog):
    def __init__(self, file_list, parent=None):
        super().__init__(parent)
        self.file_list = file_list
        self.setWindowTitle("批量重命名")
        self.setModal(True)
        self.setMinimumWidth(500)

        layout = QVBoxLayout(self)

        mode_layout = QHBoxLayout()
        mode_layout.addWidget(QLabel("模式:"))
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["添加前缀", "添加后缀", "替换文本", "序号命名"])
        mode_layout.addWidget(self.mode_combo)
        layout.addLayout(mode_layout)

        param_layout = QHBoxLayout()
        self.param_label = QLabel("内容:")
        self.param_edit = QLineEdit()
        self.param_edit.setPlaceholderText("输入文本")
        param_layout.addWidget(self.param_label)
        param_layout.addWidget(self.param_edit)
        layout.addLayout(param_layout)

        self.preview_list = QListWidget()
        self.preview_list.setMinimumHeight(200)
        layout.addWidget(QLabel("预览:"))
        layout.addWidget(self.preview_list)

        btn_layout = QHBoxLayout()
        self.ok_btn = QPushButton("确定")
        self.cancel_btn = QPushButton("取消")
        btn_layout.addStretch()
        btn_layout.addWidget(self.ok_btn)
        btn_layout.addWidget(self.cancel_btn)
        layout.addLayout(btn_layout)

        self.ok_btn.clicked.connect(self.accept)
        self.cancel_btn.clicked.connect(self.reject)
        self.mode_combo.currentTextChanged.connect(self.update_preview)
        self.param_edit.textChanged.connect(self.update_preview)

        self.update_preview()

    def _compute_new_name(self, old_path: str, idx: int, mode: str, param: str) -> str:
        old_name = os.path.basename(old_path)
        name, ext = os.path.splitext(old_name)
        if mode == "添加前缀":
            return param + old_name
        if mode == "添加后缀":
            return name + param + ext
        if mode == "替换文本":
            parts = param.split('|')
            return old_name.replace(parts[0], parts[1]) if len(parts) == 2 else old_name
        idx_num = idx + 1
        return f"{param}_{idx_num:02d}{ext}" if param else f"{idx_num:02d}{ext}"

    def update_preview(self):
        mode = self.mode_combo.currentText()
        param = self.param_edit.text()
        self.preview_list.clear()
        for idx, old_path in enumerate(self.file_list):
            old_name = os.path.basename(old_path)
            new_name = self._compute_new_name(old_path, idx, mode, param)
            self.preview_list.addItem(f"{old_name} -> {new_name}")

    def get_new_paths(self):
        mode = self.mode_combo.currentText()
        param = self.param_edit.text()
        new_paths = []
        for idx, old_path in enumerate(self.file_list):
            dirname = os.path.dirname(old_path)
            new_name = self._compute_new_name(old_path, idx, mode, param)
            new_paths.append(os.path.join(dirname, new_name))
        return new_paths
