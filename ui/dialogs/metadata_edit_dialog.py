# -*- coding: utf-8 -*-
"""编辑元数据对话框"""

from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
)


class MetadataEditDialog(QDialog):
    FIELDS = ['title', 'artist', 'album', 'year', 'comment']

    def __init__(self, current_tags: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("编辑元数据")
        self.setModal(True)
        layout = QVBoxLayout(self)

        self.edit_widgets = {}
        for field in self.FIELDS:
            row = QHBoxLayout()
            row.addWidget(QLabel(field.capitalize() + ":"))
            edit = QLineEdit()
            edit.setText(current_tags.get(field, ''))
            row.addWidget(edit)
            layout.addLayout(row)
            self.edit_widgets[field] = edit

        btn_layout = QHBoxLayout()
        ok_btn = QPushButton("保存")
        cancel_btn = QPushButton("取消")
        btn_layout.addStretch()
        btn_layout.addWidget(ok_btn)
        btn_layout.addWidget(cancel_btn)
        layout.addLayout(btn_layout)

        ok_btn.clicked.connect(self.accept)
        cancel_btn.clicked.connect(self.reject)

    def get_new_tags(self) -> dict:
        return {field: widget.text().strip()
                for field, widget in self.edit_widgets.items()}
