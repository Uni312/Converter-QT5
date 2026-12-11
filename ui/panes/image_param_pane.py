# -*- coding: utf-8 -*-
"""图片参数 (对应 Java ImageParamPane)。"""

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
    QCheckBox, QSpinBox,
)

ROTATION_LABELS = ["不旋转", "顺时针 90°", "180°", "逆时针 90°"]
ROTATION_MAP = {"不旋转": 0, "顺时针 90°": 90, "180°": 180, "逆时针 90°": 270}

DEFAULT_CROP_WIDTH = 1940
DEFAULT_CROP_HEIGHT = 1080


class ImageParamPane(QWidget):
    params_changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._resize_touched = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        # 行1：质量 / ICO
        row1 = QHBoxLayout()
        row1.addWidget(QLabel("质量/压缩:"))
        self.image_quality_spin = QSpinBox()
        self.image_quality_spin.setRange(1, 100)
        self.image_quality_spin.setValue(100)
        self.image_quality_spin.setFixedWidth(80)
        row1.addWidget(self.image_quality_spin)
        row1.addSpacing(20)
        row1.addWidget(QLabel("ICO尺寸:"))
        self.ico_size_combo = QComboBox()
        self.ico_size_combo.addItems(["原始尺寸", "16x16", "32x32", "48x48",
                                      "64x64", "128x128", "256x256"])
        self.ico_size_combo.setEnabled(False)
        self.ico_size_combo.setFixedWidth(110)
        row1.addWidget(self.ico_size_combo)
        row1.addStretch()
        layout.addLayout(row1)

        # 行2：缩放 / 裁剪
        row2 = QHBoxLayout()
        self.enable_resize_cb = QCheckBox("启用缩放")
        self.enable_resize_cb.setChecked(False)
        row2.addWidget(self.enable_resize_cb)
        row2.addWidget(QLabel("宽:"))
        self.resize_width_spin = QSpinBox()
        self.resize_width_spin.setRange(1, 8192)
        self.resize_width_spin.setValue(800)
        self.resize_width_spin.setFixedWidth(80)
        self.resize_width_spin.setEnabled(False)
        row2.addWidget(self.resize_width_spin)
        row2.addWidget(QLabel("高:"))
        self.resize_height_spin = QSpinBox()
        self.resize_height_spin.setRange(1, 8192)
        self.resize_height_spin.setValue(600)
        self.resize_height_spin.setFixedWidth(80)
        self.resize_height_spin.setEnabled(False)
        row2.addWidget(self.resize_height_spin)
        self.keep_aspect_cb = QCheckBox("保持宽高比")
        self.keep_aspect_cb.setChecked(True)
        self.keep_aspect_cb.setEnabled(False)
        row2.addWidget(self.keep_aspect_cb)
        self.enable_crop_cb = QCheckBox("裁剪到目标分辨率")
        self.enable_crop_cb.setEnabled(False)
        self.enable_crop_cb.setToolTip(
            "· 与“启用缩放”独立：可只裁剪、只缩放或组合\n"
            "· 与“保持宽高比”配合：等比填满后居中裁剪（推荐）")
        row2.addWidget(self.enable_crop_cb)
        row2.addStretch()
        layout.addLayout(row2)

        # 行3：旋转 / 翻转
        row3 = QHBoxLayout()
        row3.addWidget(QLabel("旋转:"))
        self.rotation_combo = QComboBox()
        self.rotation_combo.addItems(ROTATION_LABELS)
        self.rotation_combo.setFixedWidth(110)
        row3.addWidget(self.rotation_combo)
        row3.addSpacing(20)
        self.flip_horizontal_cb = QCheckBox("水平翻转（左右镜像）")
        self.flip_horizontal_cb.setToolTip(
            "在旋转与缩放/裁剪之后应用，只是最终图像的左右镜像")
        row3.addWidget(self.flip_horizontal_cb)
        row3.addStretch()
        layout.addLayout(row3)

        self._connect_signals()

    def _connect_signals(self):
        self.image_quality_spin.valueChanged.connect(self._on_changed)
        self.ico_size_combo.currentTextChanged.connect(self._on_changed)
        self.enable_resize_cb.toggled.connect(self._on_resize_toggled)
        self.enable_crop_cb.toggled.connect(self._on_crop_toggled)
        self.resize_width_spin.valueChanged.connect(
            self._on_resize_value_changed)
        self.resize_height_spin.valueChanged.connect(
            self._on_resize_value_changed)
        self.keep_aspect_cb.toggled.connect(self._on_changed)
        self.rotation_combo.currentTextChanged.connect(self._on_changed)
        self.flip_horizontal_cb.toggled.connect(self._on_changed)

    # ------------------------------------------------------- UI 状态接口
    def set_ico_mode(self, is_ico: bool):
        self.ico_size_combo.setEnabled(is_ico)
        self.image_quality_spin.setEnabled(not is_ico)
        self.enable_resize_cb.setEnabled(not is_ico)
        self.enable_crop_cb.setEnabled(not is_ico)
        resize_on = self.enable_resize_cb.isChecked()
        crop_on = self.enable_crop_cb.isChecked()
        any_on = resize_on or crop_on
        self.resize_width_spin.setEnabled(any_on and not is_ico)
        self.resize_height_spin.setEnabled(any_on and not is_ico)
        self.keep_aspect_cb.setEnabled(resize_on and not is_ico)

    def set_converting(self, converting: bool):
        is_ico = self.ico_size_combo.isEnabled()
        self.image_quality_spin.setEnabled(not converting and not is_ico)
        self.ico_size_combo.setEnabled(not converting and is_ico)
        self.enable_resize_cb.setEnabled(not converting and not is_ico)
        self.enable_crop_cb.setEnabled(not converting and not is_ico)
        resize_on = self.enable_resize_cb.isChecked()
        crop_on = self.enable_crop_cb.isChecked()
        self.resize_width_spin.setEnabled(
            not converting and not is_ico and (resize_on or crop_on))
        self.resize_height_spin.setEnabled(
            not converting and not is_ico and (resize_on or crop_on))
        self.keep_aspect_cb.setEnabled(
            not converting and not is_ico and resize_on)
        self.rotation_combo.setEnabled(not converting)
        self.flip_horizontal_cb.setEnabled(not converting)

    # ------------------------------------------------------- 供 MainWindow
    def set_resize_defaults(self, w: int, h: int):
        self.resize_width_spin.blockSignals(True)
        self.resize_height_spin.blockSignals(True)
        self.resize_width_spin.setValue(w)
        self.resize_height_spin.setValue(h)
        self.resize_width_spin.blockSignals(False)
        self.resize_height_spin.blockSignals(False)

    def get_rotation_deg(self) -> int:
        return ROTATION_MAP.get(self.rotation_combo.currentText(), 0)

    def set_rotation_deg(self, deg: int):
        for label, d in ROTATION_MAP.items():
            if d == deg:
                self.rotation_combo.setCurrentText(label)
                return

    # ------------------------------------------------------- 参数读取
    def apply_to(self, params: dict):
        params['quality'] = self.image_quality_spin.value()
        s = self.ico_size_combo.currentText()
        params['ico_size'] = 'original' if s == '原始尺寸' else s
        params['enable_resize'] = self.enable_resize_cb.isChecked()
        params['enable_crop'] = self.enable_crop_cb.isChecked()
        params['resize_width'] = self.resize_width_spin.value()
        params['resize_height'] = self.resize_height_spin.value()
        params['keep_aspect'] = self.keep_aspect_cb.isChecked()
        params['rotation_deg'] = self.get_rotation_deg()
        params['flip_horizontal'] = self.flip_horizontal_cb.isChecked()

    # ------------------------------------------------------- 内部
    def _on_changed(self, *args):
        self.params_changed.emit()

    def _on_resize_value_changed(self, *args):
        self._resize_touched = True
        self.params_changed.emit()

    def _on_resize_toggled(self, checked: bool):
        crop_on = self.enable_crop_cb.isChecked()
        self.resize_width_spin.setEnabled(checked or crop_on)
        self.resize_height_spin.setEnabled(checked or crop_on)
        self.keep_aspect_cb.setEnabled(checked)
        self.params_changed.emit()

    def _on_crop_toggled(self, checked: bool):
        if checked:
            self.keep_aspect_cb.setChecked(True)
            if not self._resize_touched:
                self.set_resize_defaults(
                    DEFAULT_CROP_WIDTH, DEFAULT_CROP_HEIGHT)
        resize_on = self.enable_resize_cb.isChecked()
        self.resize_width_spin.setEnabled(resize_on or checked)
        self.resize_height_spin.setEnabled(resize_on or checked)
        self.params_changed.emit()
