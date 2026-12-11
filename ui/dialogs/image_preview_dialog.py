# -*- coding: utf-8 -*-
"""图片预览对话框（独立窗口，支持滚轮缩放 / 拖动）"""

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QSizePolicy,
)


class ImagePreviewDialog(QDialog):
    """独立的图片预览窗口，非模态，可同时操作主窗口。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("图片预览")
        self.resize(800, 600)
        self.setModal(False)

        self.pixmap_original = None
        self.zoom_factor = 1.0
        self.drag_start_pos = None
        self.drag_scroll_values = None

        layout = QVBoxLayout(self)

        # 顶部：路径 + 重置缩放
        top = QHBoxLayout()
        self.path_label = QLabel("(未选择图片)")
        self.path_label.setStyleSheet("color: #555;")
        self.path_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        top.addWidget(self.path_label)
        self.reset_btn = QPushButton("重置缩放")
        self.reset_btn.clicked.connect(self.reset_zoom)
        top.addWidget(self.reset_btn)
        layout.addLayout(top)

        # 中间：滚动 + 图片
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setStyleSheet("border: 1px solid gray; background: #f0f0f0;")
        self.image_view = QLabel()
        self.image_view.setAlignment(Qt.AlignCenter)
        self.image_view.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.image_view.setText("请选择图片文件")
        self.scroll_area.setWidget(self.image_view)
        self.image_view.installEventFilter(self)
        layout.addWidget(self.scroll_area, 1)

        # 底部：缩放比例 + 关闭
        bottom = QHBoxLayout()
        self.zoom_label = QLabel("缩放: 100%")
        bottom.addWidget(self.zoom_label)
        bottom.addStretch()
        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.close)
        bottom.addWidget(close_btn)
        layout.addLayout(bottom)

    # ---------- 对外接口 ----------
    def load_image(self, file_path: str):
        if not file_path:
            return
        self.path_label.setText(file_path)
        pixmap = QPixmap(file_path)
        if pixmap.isNull():
            self.pixmap_original = None
            self.image_view.clear()
            self.image_view.setText("无法加载图片")
            return
        self.pixmap_original = pixmap
        self.zoom_factor = 1.0
        self.update_image()

    def clear(self):
        self.pixmap_original = None
        self.path_label.setText("(未选择图片)")
        self.image_view.clear()
        self.image_view.setText("请选择图片文件")
        self.zoom_factor = 1.0
        self.zoom_label.setText("缩放: 100%")

    def reset_zoom(self):
        self.zoom_factor = 1.0
        self.update_image()

    def update_image(self):
        if self.pixmap_original is None:
            return
        scaled = self.pixmap_original.scaled(
            self.pixmap_original.size() * self.zoom_factor,
            Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.image_view.setPixmap(scaled)
        self.zoom_label.setText(f"缩放: {int(self.zoom_factor * 100)}%")

    # ---------- 事件 ----------
    def eventFilter(self, obj, event):
        if obj == self.image_view and self.pixmap_original is not None:
            if event.type() == event.MouseButtonPress and event.button() == Qt.LeftButton:
                self.drag_start_pos = event.pos()
                self.drag_scroll_values = (
                    self.scroll_area.horizontalScrollBar().value(),
                    self.scroll_area.verticalScrollBar().value(),
                )
                return True
            elif event.type() == event.MouseMove and self.drag_start_pos is not None:
                delta = event.pos() - self.drag_start_pos
                self.scroll_area.horizontalScrollBar().setValue(
                    self.drag_scroll_values[0] - delta.x())
                self.scroll_area.verticalScrollBar().setValue(
                    self.drag_scroll_values[1] - delta.y())
                return True
            elif event.type() == event.MouseButtonRelease and event.button() == Qt.LeftButton:
                self.drag_start_pos = None
                self.drag_scroll_values = None
                return True
            elif event.type() == event.Wheel:
                delta = event.angleDelta().y()
                self.zoom_factor *= 1.1 if delta > 0 else 1 / 1.1
                self.zoom_factor = max(0.1, min(5.0, self.zoom_factor))
                self.update_image()
                return True
        return super().eventFilter(obj, event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.pixmap_original is not None:
            self.update_image()
