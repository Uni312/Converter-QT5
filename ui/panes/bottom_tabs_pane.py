# -*- coding: utf-8 -*-
"""底部 Tab (对应 Java BottomTabsPane): 预览 / 元数据 / 日志。"""

from PyQt5.QtCore import QTimer
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (
    QTabWidget, QWidget, QVBoxLayout, QTextEdit, QPlainTextEdit,
)

from ui.panes.preview_pane import PreviewPane


class BottomTabsPane(QTabWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.preview_pane = PreviewPane()
        self.meta_text = QTextEdit()
        self.log_text = QPlainTextEdit()

        self.meta_text.setReadOnly(True)
        self.meta_text.setFont(QFont("Consolas", 9))
        self.meta_text.setStyleSheet("background: #fafafa; border: none;")

        self.log_text.setReadOnly(True)
        f = QFont("Consolas", 9)
        if not f.exactMatch():
            f.setFamily("Monospace")
        self.log_text.setFont(f)

        self.addTab(self.preview_pane, "预览")
        self.addTab(self.meta_text, "元数据")
        self.addTab(self.log_text, "日志")

        # 日志批量刷新（原 main_window 中的逻辑移到这里）
        self._log_buffer: list = []
        self._log_timer = QTimer(self)
        self._log_timer.timeout.connect(self._flush_log)
        self._log_timer.start(500)

    def get_preview_pane(self) -> PreviewPane:
        return self.preview_pane

    def set_metadata(self, text: str):
        self.meta_text.setPlainText(text)

    def clear_metadata(self):
        self.meta_text.clear()

    def get_log_text(self) -> str:
        return self.log_text.toPlainText()

    def append_log(self, msg: str):
        self._log_buffer.append(msg)

    def _flush_log(self):
        if not self._log_buffer:
            return
        text = "\n".join(self._log_buffer)
        self.log_text.appendPlainText(text)
        if self.log_text.blockCount() > 500:
            cursor = self.log_text.textCursor()
            cursor.movePosition(cursor.Start)
            cursor.movePosition(cursor.Down, cursor.KeepAnchor,
                                self.log_text.blockCount() - 500)
            cursor.removeSelectedText()
        self._log_buffer.clear()

    def select_preview(self):
        self.setCurrentIndex(0)

    def select_metadata(self):
        self.setCurrentIndex(1)

    def select_log(self):
        self.setCurrentIndex(2)

    def dispose(self):
        self.preview_pane.dispose()
