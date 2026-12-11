# -*- coding: utf-8 -*-
"""可折叠面板 (对应 JavaFX TitledPane) + 标签+控件的辅助布局。"""

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QToolButton, QSizePolicy,
)


class TitledPane(QWidget):
    def __init__(self, title: str, expanded: bool = True, parent=None):
        super().__init__(parent)
        self._expanded = expanded
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.header_btn = QToolButton()
        self.header_btn.setText(title)
        self.header_btn.setCheckable(True)
        self.header_btn.setChecked(expanded)
        self.header_btn.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.header_btn.setArrowType(
            Qt.DownArrow if expanded else Qt.RightArrow)
        self.header_btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.header_btn.setStyleSheet("""
            QToolButton {
                text-align: left;
                padding: 5px 8px;
                background-color: #f0f0f0;
                border: 1px solid #ccc;
                font-weight: bold;
            }
            QToolButton:checked { background-color: #e6e6e6; }
        """)
        self.header_btn.clicked.connect(self._on_toggle)
        outer.addWidget(self.header_btn)

        self.content = QWidget()
        self.content_layout = QVBoxLayout(self.content)
        self.content_layout.setContentsMargins(8, 6, 8, 6)
        self.content_layout.setSpacing(6)
        self.content.setVisible(expanded)
        outer.addWidget(self.content)

    def _on_toggle(self):
        self._expanded = self.header_btn.isChecked()
        self.content.setVisible(self._expanded)
        self.header_btn.setArrowType(
            Qt.DownArrow if self._expanded else Qt.RightArrow)

    def set_expanded(self, expanded: bool):
        self.header_btn.setChecked(expanded)
        self._on_toggle()


def field_row(text: str, ctl: QWidget) -> QWidget:
    w = QWidget()
    h = QHBoxLayout(w)
    h.setContentsMargins(0, 0, 0, 0)
    h.setSpacing(4)
    h.addWidget(QLabel(text))
    h.addWidget(ctl)
    return w
