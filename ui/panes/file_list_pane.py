# -*- coding: utf-8 -*-
"""文件列表 (对应 Java FileListPane)。"""

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QDragEnterEvent, QDropEvent
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QMenu,
)
from PyQt5.QtGui import QFont

from utils.file_utils import get_file_size_str, get_file_ext


class FileListPane(QWidget):
    selection_changed = pyqtSignal(str)
    context_requested = pyqtSignal(str, object)     # 选中项, 全局pos
    preview_image_requested = pyqtSignal(str)
    delete_selected_requested = pyqtSignal()
    show_info_requested = pyqtSignal(str)
    edit_metadata_requested = pyqtSignal(str)
    rename_requested = pyqtSignal()
    clear_requested = pyqtSignal()
    rows_reordered = pyqtSignal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._editable = True

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        header = QHBoxLayout()
        title = QLabel("文件列表")
        f = QFont()
        f.setBold(True)
        f.setPointSize(10)
        title.setFont(f)
        header.addWidget(title)
        self.count_label = QLabel("(0)")
        self.count_label.setStyleSheet("color: #888;")
        header.addWidget(self.count_label)
        header.addStretch()
        layout.addLayout(header)

        self.list_widget = QListWidget()
        self.list_widget.itemSelectionChanged.connect(self._on_selection_changed)
        self.list_widget.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list_widget.customContextMenuRequested.connect(
            self._on_context_menu)
        self.list_widget.model().rowsInserted.connect(self._refresh_count)
        self.list_widget.model().rowsRemoved.connect(self._refresh_count)
        self.list_widget.model().rowsMoved.connect(self._on_rows_moved)

        # 拖放
        self.list_widget.setAcceptDrops(True)
        self.list_widget.dragEnterEvent = self._drag_enter_event
        self.list_widget.dropEvent = self._drop_event
        self.list_widget.setDragDropMode(QListWidget.InternalMove)
        self.list_widget.setDefaultDropAction(Qt.MoveAction)
        layout.addWidget(self.list_widget, 1)

    # ---------------------------------------------------------------- API
    def set_editable(self, editable: bool):
        self._editable = editable
        self.list_widget.setDragDropMode(
            QListWidget.InternalMove if editable else QListWidget.NoDragDrop)
        self.list_widget.setAcceptDrops(editable)

    def get_files(self) -> list:
        return [self.list_widget.item(i).text()
                for i in range(self.list_widget.count())]

    def get_selected(self) -> str:
        items = self.list_widget.selectedItems()
        return items[0].text() if items else ""

    def add_file(self, full: str):
        item = QListWidgetItem(full)
        ext = get_file_ext(full)
        item.setToolTip(
            f"类型: {ext.upper()[1:] if ext else '未知'}\n"
            f"大小: {get_file_size_str(full)}")
        self.list_widget.addItem(item)

    def add_files(self, paths):
        for p in paths:
            self.add_file(p)

    def clear(self):
        self.list_widget.clear()

    def update_item_tooltip(self, path: str, extra: str):
        items = self.list_widget.findItems(path, Qt.MatchExactly)
        for item in items:
            item.setToolTip(item.toolTip() + "\n" + extra)

    def mark_success(self, path: str):
        items = self.list_widget.findItems(path, Qt.MatchExactly)
        for item in items:
            item.setForeground(Qt.darkGreen)
            item.setToolTip(item.toolTip() + "\n转换成功")

    def mark_failure(self, path: str, error: str):
        items = self.list_widget.findItems(path, Qt.MatchExactly)
        for item in items:
            item.setForeground(Qt.red)
            item.setToolTip(item.toolTip() + f"\n转换失败: {error}")

    def remove_selected(self):
        for item in self.list_widget.selectedItems():
            self.list_widget.takeItem(self.list_widget.row(item))

    def move_up(self):
        items = self.list_widget.selectedItems()
        if not items:
            return
        item = items[0]
        row = self.list_widget.row(item)
        if row > 0:
            self.list_widget.takeItem(row)
            self.list_widget.insertItem(row - 1, item)
            self.list_widget.setCurrentItem(item)

    def move_down(self):
        items = self.list_widget.selectedItems()
        if not items:
            return
        item = items[0]
        row = self.list_widget.row(item)
        if row < self.list_widget.count() - 1:
            self.list_widget.takeItem(row)
            self.list_widget.insertItem(row + 1, item)
            self.list_widget.setCurrentItem(item)

    # ---------------------------------------------------------------- 内部
    def _refresh_count(self, *args):
        self.count_label.setText(f"({self.list_widget.count()})")

    def _on_selection_changed(self):
        s = self.get_selected()
        if s:
            self.selection_changed.emit(s)

    def _on_rows_moved(self, *args):
        self.rows_reordered.emit(self.get_files())

    def _drag_enter_event(self, event: QDragEnterEvent):
        if self._editable and event.mimeData().hasUrls():
            event.acceptProposedAction()

    def _drop_event(self, event: QDropEvent):
        if not self._editable:
            event.ignore()
            return
        added = []
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if path:
                added.append(path)
        if added:
            event.acceptProposedAction()
        else:
            event.ignore()

    def _on_context_menu(self, pos):
        selected = self.get_selected()
        if selected:
            self.context_requested.emit(
                selected, self.list_widget.mapToGlobal(pos))
        else:
            self.context_requested.emit("", self.list_widget.mapToGlobal(pos))
