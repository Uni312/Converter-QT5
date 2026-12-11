# -*- coding: utf-8 -*-
"""主窗口 —— 仅装配 + 事件接线。

所有 UI 组件已拆为 ui.panes.* 独立类；
转换调度走 core.ConversionController；
IO 探测走 core.ProbeCoordinator。
"""

import json
import os
import subprocess
import sys
from datetime import datetime

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QAction, QStatusBar,
    QSplitter, QToolButton, QMenu, QFileDialog, QMessageBox, QDialog,
)

from config import FFMPEG_CMD
from core.conversion_controller import ConversionController
from core.probe_coordinator import ProbeCoordinator
from ui.dialogs import (
    BatchRenameDialog, MetadataEditDialog, ImagePreviewDialog, AboutDialog,
)
from ui.panes import (
    FileListPane, BasicSettingsPane, ParamSettingsPane, AdvancedPane,
    BottomTabsPane,
)
from utils.ffmpeg_utils import check_ffmpeg, is_image_file, is_video_file


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Converter-QT5")
        self.setGeometry(100, 100, 1300, 850)

        # ---------- 状态 ----------
        self._current_preview_file = ""
        self._suppress_auto_preset = False
        self._suppress_audio_bitdepth_change = False

        self._conversion = ConversionController(self)
        self._probe = ProbeCoordinator(self)

        self._image_preview_dialog = None

        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("就绪")

        self._build_ui()
        self._wire_events()

        self._append_log("程序启动，准备就绪。")
        self._initialize_defaults()

    # ============================================================
    # 构建
    # ============================================================
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        self._build_toolbar()

        self.file_list_pane = FileListPane()
        self.basic_pane = BasicSettingsPane()
        self.param_pane = ParamSettingsPane()
        self.advanced_pane = AdvancedPane()
        self.bottom_tabs = BottomTabsPane()
        self.preview_pane = self.bottom_tabs.get_preview_pane()

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(6, 6, 6, 6)
        right_layout.setSpacing(6)
        right_layout.addWidget(self.basic_pane)
        right_layout.addWidget(self.param_pane)
        right_layout.addWidget(self.advanced_pane)
        right_layout.addWidget(self.bottom_tabs, 1)

        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(self.file_list_pane)
        splitter.addWidget(right)
        splitter.setSizes([300, 1000])
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        main_layout.addWidget(splitter)

    def _build_toolbar(self):
        tb = self.addToolBar("文件")

        self.add_action = QAction("添加文件", self)
        tb.addAction(self.add_action)
        self.add_folder_action = QAction("添加文件夹", self)
        tb.addAction(self.add_folder_action)
        self.clear_action = QAction("清空列表", self)
        tb.addAction(self.clear_action)

        tb.addSeparator()

        self.preview_image_btn = QToolButton()
        self.preview_image_btn.setText("预览图片")
        self.preview_image_btn.setPopupMode(QToolButton.InstantPopup)
        menu = QMenu(self.preview_image_btn)
        menu.addAction("选择要预览的图片", self._choose_image_to_preview)
        menu.addAction("添加预览图片", self._add_image_to_preview)
        menu.addAction("预览图片", self._open_image_preview)
        self.preview_image_btn.setMenu(menu)
        tb.addWidget(self.preview_image_btn)

        self.rename_action = QAction("批量重命名", self)
        tb.addAction(self.rename_action)

        tb.addSeparator()

        self.save_queue_action = QAction("保存队列", self)
        tb.addAction(self.save_queue_action)
        self.load_queue_action = QAction("加载队列", self)
        tb.addAction(self.load_queue_action)

        tb.addSeparator()

        self.export_log_action = QAction("导出日志", self)
        tb.addAction(self.export_log_action)

        tb.addSeparator()

        self.about_action = QAction("关于", self)
        tb.addAction(self.about_action)

    # ============================================================
    # 接线
    # ============================================================
    def _wire_events(self):
        # 顶部动作
        self.add_action.triggered.connect(self._add_files)
        self.add_folder_action.triggered.connect(self._add_folder)
        self.clear_action.triggered.connect(self._clear_list)
        self.rename_action.triggered.connect(self._batch_rename)
        self.save_queue_action.triggered.connect(self._save_queue)
        self.load_queue_action.triggered.connect(self._load_queue)
        self.export_log_action.triggered.connect(self._export_log)
        self.about_action.triggered.connect(self._show_about)

        # FileListPane
        self.file_list_pane.selection_changed.connect(self._on_item_selected)
        self.file_list_pane.rows_reordered.connect(
            lambda _: self._refresh_status())
        self.file_list_pane.context_requested.connect(self._show_context_menu)

        # BasicSettingsPane
        self.basic_pane.type_changed.connect(self._on_type_changed)
        self.basic_pane.mode_changed.connect(self._on_mode_changed)
        self.basic_pane.format_changed.connect(self._on_format_changed)
        self.basic_pane.convert_clicked.connect(self._start_conversion)
        self.basic_pane.cancel_clicked.connect(self._conversion.cancel)
        self.basic_pane.browse_clicked.connect(self._choose_output_dir)

        # ParamSettingsPane
        self.param_pane.params_changed.connect(self._refresh_status)

        # AdvancedPane
        self.advanced_pane.choose_audio_source.connect(
            self._choose_audio_source)
        self.advanced_pane.params_changed.connect(self._refresh_status)

        # PreviewPane
        self.preview_pane.external_play_requested.connect(
            self._open_external_player)

        # ConversionController
        self._conversion.log_message.connect(self._append_log)
        self._conversion.overall_progress.connect(self._on_overall_progress)
        self._conversion.task_progress.connect(self._on_task_progress)
        self._conversion.finished.connect(self._on_conversion_finished)

        # ProbeCoordinator
        self._probe.type_probed.connect(self._on_type_probed)
        self._probe.metadata_ready.connect(self._on_metadata_ready)
        self._probe.environment_checked.connect(self._on_environment_checked)

    def _initialize_defaults(self):
        self.basic_pane.type_combo.blockSignals(True)
        self.basic_pane.set_type("音频")
        self.basic_pane.type_combo.blockSignals(False)
        self._on_type_changed("音频")
        self._refresh_status()
        self._probe.check_environment()

    # ============================================================
    # 类型 / 格式 / 模式
    # ============================================================
    def _on_type_changed(self, t: str):
        if not t:
            return
        self.param_pane.show_for_type(t)
        self._update_mode_combo()
        self._update_format_combo(t, self.basic_pane.get_mode())
        self._on_format_changed(self.basic_pane.get_format())
        self._refresh_preview()
        self._refresh_status()

    def _on_mode_changed(self, mode: str):
        is_mux = (mode == "混流")
        is_extract = (mode == "提取音频")
        self.advanced_pane.set_mux_visible(is_mux)
        if is_mux:
            self.basic_pane.type_combo.blockSignals(True)
            self.basic_pane.set_type("视频")
            self.basic_pane.type_combo.blockSignals(False)
            self.param_pane.show_for_type("视频")
        if is_extract:
            self.param_pane.show_for_type("音频")

        self._update_format_combo(self.basic_pane.get_type(), mode)
        self._on_format_changed(self.basic_pane.get_format())
        self._refresh_status()

    def _on_format_changed(self, fmt: str):
        if not fmt:
            return
        ttype = self.basic_pane.get_type()
        is_video = (ttype == "视频")
        self.param_pane.set_gif_mode(
            is_video and fmt.upper() == "GIF")

        is_wav = fmt.upper() == "WAV"
        self._suppress_audio_bitdepth_change = True
        self.param_pane.set_audio_bitdepth_enabled(is_wav)
        self._suppress_audio_bitdepth_change = False
        if is_wav and not self._suppress_auto_preset:
            self.param_pane.apply_wav_high_quality()

        # 图片格式切换：JPEG/PNG/ICO 的副作用
        if ttype == "图片":
            fmt_u = fmt.upper()
            ip = self.param_pane.image_pane
            if fmt_u in ("JPEG", "JPG"):
                ip.image_quality_spin.setRange(1, 100)
                ip.image_quality_spin.setValue(100)
                ip.image_quality_spin.setToolTip("JPEG 质量 (1-100)")
            elif fmt_u == "PNG":
                ip.image_quality_spin.setRange(0, 9)
                ip.image_quality_spin.setValue(0)
                ip.image_quality_spin.setToolTip("PNG 压缩级别 (0-9)")
            ip.set_ico_mode(fmt_u == "ICO")
            if fmt_u == "ICO" and ip.enable_resize_cb.isChecked():
                ip.enable_resize_cb.setChecked(False)

        self._refresh_status()

    def _update_mode_combo(self):
        cur_type = self.basic_pane.get_type()
        cur_mode = self.basic_pane.get_mode()
        self.basic_pane.mode_combo.blockSignals(True)
        self.basic_pane.mode_combo.clear()
        if cur_type == "视频":
            self.basic_pane.mode_combo.addItems(
                ["转换", "提取音频", "混流"])
        else:
            self.basic_pane.mode_combo.addItems(["转换"])
        items = [self.basic_pane.mode_combo.itemText(i)
                 for i in range(self.basic_pane.mode_combo.count())]
        self.basic_pane.mode_combo.setCurrentText(
            cur_mode if cur_mode in items else "转换")
        self.basic_pane.mode_combo.blockSignals(False)

    def _update_format_combo(self, ttype: str, mode: str):
        prev = self.basic_pane.get_format()
        cb = self.basic_pane.format_combo
        cb.blockSignals(True)
        cb.clear()
        if mode == "提取音频":
            cb.addItems(["MP3", "WAV", "FLAC", "AAC", "OGG", "M4A"])
        elif mode == "混流":
            cb.addItems(["MP4", "MKV", "MOV", "WEBM", "AVI"])
        else:
            if ttype == "图片":
                cb.addItems(["PNG", "JPEG", "BMP", "TIFF", "ICO"])
            elif ttype == "音频":
                cb.addItems(["MP3", "WAV", "FLAC", "AAC", "OGG", "M4A"])
            else:
                cb.addItems(["MP4", "AVI", "MKV", "MOV", "WEBM", "GIF"])
        idx = cb.findText(prev)
        if idx >= 0:
            cb.setCurrentIndex(idx)
        cb.blockSignals(False)

    def _refresh_status(self):
        if self._conversion.is_converting():
            return
        parts = [
            f"文件数: {len(self.file_list_pane.get_files())}",
            f"{self.basic_pane.get_type()} → {self.basic_pane.get_format()}",
        ]
        mode = self.basic_pane.get_mode()
        if mode != "转换":
            parts.append(f"模式: {mode}")
        if self._current_preview_file:
            parts.append(f"当前: {os.path.basename(self._current_preview_file)}")
        self.status_bar.showMessage("  |  ".join(parts))

    # ============================================================
    # 文件列表事件
    # ============================================================
    def _add_files(self):
        if self._conversion.is_converting():
            return
        files, _ = QFileDialog.getOpenFileNames(
            self, "选择文件", "",
            "所有文件 (*);;图片 (*.png *.jpg *.jpeg *.bmp *.tiff *.ico *.webp);;"
            "音频 (*.mp3 *.wav *.flac *.aac *.m4a *.ogg);;"
            "视频 (*.mp4 *.avi *.mkv *.mov *.webm *.gif)")
        existing = set(self.file_list_pane.get_files())
        for f in files:
            if f not in existing:
                self.file_list_pane.add_file(f)
        self._refresh_status()

    def _add_folder(self):
        if self._conversion.is_converting():
            return
        folder = QFileDialog.getExistingDirectory(self, "选择文件夹")
        if not folder:
            return
        existing = set(self.file_list_pane.get_files())
        for root, _, files in os.walk(folder):
            for f in files:
                full = os.path.join(root, f)
                if full not in existing:
                    self.file_list_pane.add_file(full)
        self._refresh_status()

    def _clear_list(self):
        if self._conversion.is_converting():
            return
        self.file_list_pane.clear()
        self._current_preview_file = ""
        self.preview_pane.clear()
        self.bottom_tabs.clear_metadata()
        self._append_log("已清空文件列表。")
        self._refresh_status()

    def _on_item_selected(self, path: str):
        self._current_preview_file = path
        self._probe.probe_metadata(path)
        self._probe.probe_type(path)

    def _on_type_probed(self, path: str, ttype: str):
        if path != self._current_preview_file:
            return
        map_ = {'image': '图片', 'audio': '音频', 'video': '视频'}
        target = map_.get(ttype)
        if target and self.basic_pane.get_type() != target:
            self.basic_pane.set_type(target)
        else:
            self._refresh_preview()

    def _on_metadata_ready(self, path: str, text: str):
        if path == self._current_preview_file:
            self.bottom_tabs.set_metadata(text)

    def _refresh_preview(self):
        path = self._current_preview_file
        if self.basic_pane.get_type() == "图片":
            self.preview_pane.switch_to_image_mode()
            if path:
                self.preview_pane.show_thumbnail(path)
        else:
            self.preview_pane.switch_to_media_mode()
            if path and os.path.exists(path):
                self.preview_pane.show_media(path)
            else:
                self.preview_pane.show_no_media(
                    f"请选择{self.basic_pane.get_type()}文件")

    # ============================================================
    # 右键菜单
    # ============================================================
    def _show_context_menu(self, path: str, global_pos):
        menu = QMenu()
        if path:
            if is_image_file(path):
                menu.addAction("预览图片",
                               lambda: self._open_image_preview(path))
                menu.addSeparator()
            menu.addAction("删除选中", self.file_list_pane.remove_selected)
            menu.addAction("上移", self.file_list_pane.move_up)
            menu.addAction("下移", self.file_list_pane.move_down)
            menu.addSeparator()
            menu.addAction("查看信息", lambda: self._show_info(path))
            menu.addAction("编辑元数据", lambda: self._edit_metadata(path))
            menu.addSeparator()
        menu.addAction("批量重命名", self._batch_rename)
        menu.addAction("清空全部", self._clear_list)
        menu.exec_(global_pos)

    def _show_info(self, path: str):
        def _on_ready(p, text):
            if p == path:
                QMessageBox.information(self, "元数据信息", text)
                self._probe.metadata_ready.disconnect(_on_ready)
        self._probe.metadata_ready.connect(_on_ready)
        self._probe.probe_metadata(path)

    # ============================================================
    # 图片预览
    # ============================================================
    def _ensure_image_preview(self):
        if self._image_preview_dialog is None:
            self._image_preview_dialog = ImagePreviewDialog(self)
        return self._image_preview_dialog

    def _open_image_preview(self, file_path=None):
        if file_path is None:
            file_path = self.file_list_pane.get_selected()
        if not file_path or not os.path.exists(file_path):
            QMessageBox.information(self, "提示",
                                    "请先在列表中选择一个图片文件。")
            return
        if not is_image_file(file_path):
            QMessageBox.information(self, "提示", "当前选中的文件不是图片。")
            return
        dlg = self._ensure_image_preview()
        dlg.load_image(file_path)
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def _choose_image_to_preview(self):
        fp, _ = QFileDialog.getOpenFileName(
            self, "选择要预览的图片", "",
            "图片文件 (*.png *.jpg *.jpeg *.bmp *.tiff *.tif *.ico *.webp)")
        if not fp:
            return
        dlg = self._ensure_image_preview()
        dlg.load_image(fp)
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def _add_image_to_preview(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "添加预览图片", "",
            "图片文件 (*.png *.jpg *.jpeg *.bmp *.tiff *.tif *.ico *.webp)")
        if not files:
            return
        existing = set(self.file_list_pane.get_files())
        added = 0
        last = None
        for f in files:
            if f not in existing:
                self.file_list_pane.add_file(f)
                added += 1
                last = f
        if added:
            self._refresh_status()
            self._append_log(f"已添加 {added} 个图片到文件列表。")

    # ============================================================
    # 元数据编辑
    # ============================================================
    def _edit_metadata(self, path: str):
        from utils.ffmpeg_utils import get_file_type_advanced, get_metadata
        ftype = get_file_type_advanced(path)
        if ftype not in ('audio', 'video'):
            QMessageBox.warning(self, "不支持",
                                "该文件类型不支持编辑元数据。")
            return
        meta = get_metadata(path)
        tags = meta.get('format', {}).get('tags', {})
        current = {k: tags.get(k, '') for k in MetadataEditDialog.FIELDS}
        dlg = MetadataEditDialog(current, self)
        if dlg.exec_() != QDialog.Accepted:
            return
        new_tags = dlg.get_new_tags()
        temp_out = path + ".tmp" + os.path.splitext(path)[1]
        try:
            cmd = [FFMPEG_CMD, '-y', '-i', path]
            for k, v in new_tags.items():
                if v:
                    cmd.extend(['-metadata', f'{k}={v}'])
            cmd.extend(['-codec', 'copy', temp_out])
            res = subprocess.run(cmd, capture_output=True, text=True)
            if res.returncode == 0:
                os.replace(temp_out, path)
                self._append_log(
                    f"元数据已更新: {os.path.basename(path)}")
                self._probe.probe_metadata(path)
                QMessageBox.information(self, "成功", "元数据已更新。")
            else:
                QMessageBox.critical(self, "错误",
                                     f"更新失败：{res.stderr}")
        except Exception as e:
            QMessageBox.critical(self, "错误", str(e))
        finally:
            if os.path.exists(temp_out):
                try:
                    os.remove(temp_out)
                except Exception:
                    pass

    # ============================================================
    # 批量重命名
    # ============================================================
    def _batch_rename(self):
        if self._conversion.is_converting():
            return
        files = self.file_list_pane.get_files()
        if not files:
            QMessageBox.warning(self, "警告", "文件列表为空。")
            return
        dlg = BatchRenameDialog(files, self)
        if dlg.exec_() != QDialog.Accepted:
            return
        new_paths = dlg.get_new_paths()
        plan = [(o, n) for o, n in zip(files, new_paths) if o != n]
        targets = [n for _, n in plan]
        if len(targets) != len(set(targets)):
            QMessageBox.warning(self, "警告",
                                "重命名后存在重复文件名，请调整规则。")
            return

        current_set = set(files)
        pending_old = {o for o, _ in plan}
        for _, new in plan:
            if new in current_set and new not in pending_old:
                QMessageBox.warning(
                    self, "警告",
                    f"目标文件已存在，无法重命名：\n{os.path.basename(new)}")
                return

        success = 0
        errors = []
        temp_map = []
        for old, new in plan:
            if not os.path.exists(old):
                errors.append(f"源文件不存在: {old}")
                continue
            tmp = old + ".renaming_tmp"
            try:
                os.rename(old, tmp)
                temp_map.append((tmp, new, old))
            except Exception as e:
                errors.append(f"{os.path.basename(old)}: {e}")

        for tmp, new, old in temp_map:
            try:
                os.rename(tmp, new)
                self._append_log(
                    f"重命名: {os.path.basename(old)} -> "
                    f"{os.path.basename(new)}")
                success += 1
            except Exception as e:
                try:
                    os.rename(tmp, old)
                except Exception:
                    pass
                errors.append(f"{os.path.basename(old)}: {e}")

        for err in errors:
            self._append_log(f"重命名失败 {err}")
        self._append_log(f"批量重命名完成，成功 {success} 个。")

        # 用最新结果刷新列表（保留顺序）
        new_list = []
        mapping = {o: n for o, n in plan}
        for f in files:
            new_list.append(mapping.get(f, f))
        self.file_list_pane.clear()
        for p in new_list:
            if os.path.exists(p):
                self.file_list_pane.add_file(p)
        self._refresh_status()

    # ============================================================
    # 队列 / 日志 / 输出目录 / 混流音频
    # ============================================================
    def _save_queue(self):
        files = self.file_list_pane.get_files()
        if not files:
            QMessageBox.warning(self, "警告", "文件列表为空，无需保存。")
            return
        file_path, _ = QFileDialog.getSaveFileName(
            self, "保存任务队列", "", "Converter队列 (*.conv)")
        if not file_path:
            return
        try:
            params = self._collect_params()
            data = {
                'files': files,
                'output_dir': self.basic_pane.get_output_dir(),
                'concurrent': self.basic_pane.get_concurrency(),
                'timeout': self.basic_pane.get_timeout(),
                'overwrite': self.basic_pane.is_overwrite(),
                'type': self.basic_pane.get_type(),
                'format': self.basic_pane.get_format(),
                'mode': self.basic_pane.get_mode(),
                'advanced_enabled': self.advanced_pane.is_advanced_enabled(),
                'extra_args': self.advanced_pane.extra_args_edit.text(),
                'params': params,
                'timestamp': datetime.now().isoformat(),
            }
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            self._append_log(f"队列已保存至：{file_path}")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"保存失败：{e}")

    def _load_queue(self):
        if self._conversion.is_converting():
            return
        file_path, _ = QFileDialog.getOpenFileName(
            self, "加载任务队列", "", "Converter队列 (*.conv)")
        if not file_path:
            return
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            self._clear_list()
            for p in data.get('files', []):
                if os.path.exists(p):
                    self.file_list_pane.add_file(p)

            out_dir = data.get('output_dir', '')
            if out_dir and os.path.exists(out_dir):
                self.basic_pane.set_output_dir(out_dir)

            self._suppress_auto_preset = True
            try:
                params = data.get('params')
                if params:
                    self._apply_params(params)
                else:
                    self._apply_legacy_queue(data)
            finally:
                self._suppress_auto_preset = False

            if 'concurrent' in data:
                self.basic_pane.set_concurrency(int(data['concurrent']))
            if 'timeout' in data:
                self.basic_pane.set_timeout(int(data['timeout']))
            if 'overwrite' in data:
                self.basic_pane.set_overwrite(bool(data['overwrite']))
            if 'advanced_enabled' in data:
                self.advanced_pane.set_advanced_enabled(
                    bool(data['advanced_enabled']))
            if 'extra_args' in data:
                self.advanced_pane.set_extra_args(str(data['extra_args']))

            self._refresh_status()
            self._append_log(f"队列已加载：{file_path}")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"加载失败：{e}")

    def _apply_params(self, p: dict):
        from ui.panes.image_param_pane import ROTATION_MAP
        type_map = {'image': '图片', 'audio': '音频', 'video': '视频'}
        mode_map = {'convert': '转换', 'extract_audio': '提取音频',
                    'mux': '混流'}
        tt = type_map.get(p.get('target_type'), '音频')
        self.basic_pane.set_type(tt)
        mm = mode_map.get(p.get('operation_mode'), '转换')
        if self.basic_pane.mode_combo.findText(mm) >= 0:
            self.basic_pane.set_mode(mm)
        fmt = p.get('target_format', '')
        if fmt and self.basic_pane.format_combo.findText(fmt) >= 0:
            self.basic_pane.set_format(fmt)

        ip = self.param_pane.image_pane
        ap = self.param_pane.audio_pane
        vp = self.param_pane.video_pane

        if p.get('target_type') == 'image':
            if 'quality' in p:
                ip.image_quality_spin.setValue(int(p['quality']))
            if 'ico_size' in p:
                s = p['ico_size']
                text = '原始尺寸' if s == 'original' else s
                if ip.ico_size_combo.findText(text) >= 0:
                    ip.ico_size_combo.setCurrentText(text)
            if 'resize_width' in p:
                ip.set_resize_defaults(
                    int(p.get('resize_width', 800)),
                    int(p.get('resize_height', 600)))
            if 'keep_aspect' in p:
                ip.keep_aspect_cb.setChecked(bool(p['keep_aspect']))
            if 'enable_resize' in p:
                ip.enable_resize_cb.setChecked(bool(p['enable_resize']))
            if 'enable_crop' in p:
                ip.enable_crop_cb.setChecked(bool(p['enable_crop']))
            if 'rotation_deg' in p:
                ip.set_rotation_deg(int(p['rotation_deg']))
            if 'flip_horizontal' in p:
                ip.flip_horizontal_cb.setChecked(
                    bool(p['flip_horizontal']))
        elif p.get('target_type') == 'audio' or \
                p.get('operation_mode') == 'extract_audio':
            if 'bitrate' in p:
                ap.bitrate_combo.setCurrentText(str(p['bitrate']))
            if 'sample_rate' in p:
                ap.samplerate_combo.setCurrentText(str(p['sample_rate']))
            if 'channels' in p:
                ap.channels_combo.setCurrentText(str(p['channels']))
            if 'bit_depth' in p:
                ap.bitdepth_combo.setCurrentText(str(p['bit_depth']))
            if 'audio_preset' in p:
                ap.set_preset(p['audio_preset'])
        elif p.get('target_type') == 'video':
            is_gif = str(p.get('target_format', '')).upper() == 'GIF'
            if is_gif:
                if 'gif_fps' in p:
                    vp.gif_fps_combo.setCurrentText(
                        str(int(float(p['gif_fps']))))
                if 'gif_scale' in p:
                    vp.gif_scale_combo.setCurrentText(p['gif_scale'])
                if 'gif_palette' in p:
                    vp.gif_palette_combo.setCurrentText(p['gif_palette'])
                if 'gif_dither' in p:
                    vp.gif_dither_combo.setCurrentText(p['gif_dither'])
            else:
                if 'video_codec' in p:
                    vp.codec_combo.setCurrentText(p['video_codec'])
                if 'preset' in p:
                    vp.preset_combo.setCurrentText(p['preset'])
                if 'crf' in p:
                    vp.crf_spin.setValue(int(p['crf']))
                if 'pix_fmt' in p:
                    vp.pixfmt_combo.setCurrentText(p['pix_fmt'])
                if 'resolution' in p:
                    vp.resolution_combo.setCurrentText(p['resolution'])
                if 'frame_rate' in p:
                    vp.framerate_combo.setCurrentText(p['frame_rate'])
                if 'audio_codec' in p:
                    vp.audio_codec_combo.setCurrentText(p['audio_codec'])
                if 'audio_bitrate' in p:
                    vp.audio_bitrate_combo.setCurrentText(
                        str(p['audio_bitrate']))
                if 'hw_accel' in p:
                    vp.hw_accel_combo.setCurrentText(p['hw_accel'])
                if 'hw_decode' in p:
                    vp.hw_decode_cb.setChecked(bool(p['hw_decode']))
        if p.get('operation_mode') == 'mux' and 'audio_source' in p:
            self.advanced_pane.set_audio_source(p['audio_source'])

    def _apply_legacy_queue(self, data: dict):
        tt = data.get('type', '音频')
        self.basic_pane.set_type(tt)
        mm = data.get('mode')
        if mm and self.basic_pane.mode_combo.findText(mm) >= 0:
            self.basic_pane.set_mode(mm)
        fmt = data.get('format')
        if fmt and self.basic_pane.format_combo.findText(fmt) >= 0:
            self.basic_pane.set_format(fmt)
        if tt == '图片':
            ip = self.param_pane.image_pane
            if 'keep_aspect' in data:
                ip.keep_aspect_cb.setChecked(bool(data['keep_aspect']))
            if 'resize_width' in data:
                ip.set_resize_defaults(
                    int(data.get('resize_width', 800)),
                    int(data.get('resize_height', 600)))
            if 'resize_enabled' in data:
                ip.enable_resize_cb.setChecked(
                    bool(data['resize_enabled']))
            if 'crop_enabled' in data:
                ip.enable_crop_cb.setChecked(bool(data['crop_enabled']))

    def _export_log(self):
        file_path, _ = QFileDialog.getSaveFileName(
            self, "保存日志", "converter_log.txt", "文本文件 (*.txt)")
        if not file_path:
            return
        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(self.bottom_tabs.get_log_text())
            QMessageBox.information(self, "成功",
                                    f"日志已保存至：{file_path}")
        except Exception as e:
            QMessageBox.warning(self, "错误", f"保存失败：{e}")

    def _choose_output_dir(self):
        d = QFileDialog.getExistingDirectory(self, "选择输出目录")
        if d:
            self.basic_pane.set_output_dir(d)
            self._append_log(f"输出目录更改为: {d}")

    def _choose_audio_source(self):
        fp, _ = QFileDialog.getOpenFileName(
            self, "选择混流音频文件", "",
            "音频文件 (*.mp3 *.wav *.aac *.m4a *.ogg)")
        if fp:
            self.advanced_pane.set_audio_source(fp)

    # ============================================================
    # 转换
    # ============================================================
    def _collect_params(self) -> dict:
        params: dict = {}
        self.basic_pane.apply_to(params)
        self.param_pane.apply_to(params, self.basic_pane.get_type())
        self.advanced_pane.apply_to(params)

        if params.get('operation_mode') == 'extract_audio':
            params.pop('extra_args', None)
            self.advanced_pane.apply_to(params)
        if params.get('target_format', '').upper() == 'GIF':
            params['video_codec'] = 'gif'
            params['pix_fmt'] = 'rgb24'
            params['preset'] = 'medium'
            params['crf'] = 23
            params['resolution'] = 'original'
            params['frame_rate'] = 'original'
            params['audio_codec'] = 'copy'
            params['audio_bitrate'] = 192
        if params.get('target_type') == 'audio' or \
                params.get('operation_mode') == 'extract_audio':
            if params.get('target_format', '').upper() != 'WAV':
                params.pop('bit_depth', None)
        return params

    def _start_conversion(self):
        files = self.file_list_pane.get_files()
        if not files:
            QMessageBox.warning(self, "警告", "文件列表为空，请添加文件。")
            return
        output_dir = self.basic_pane.get_output_dir()
        if not output_dir or not os.path.exists(output_dir):
            QMessageBox.warning(self, "警告", "输出目录无效，请选择有效目录。")
            return

        ttype = self.basic_pane.get_type()
        mode = self.basic_pane.get_mode()
        needs_ffmpeg = (ttype != "图片") or (mode in ("提取音频", "混流"))
        if needs_ffmpeg and not check_ffmpeg():
            QMessageBox.critical(
                self, "错误",
                "当前操作需要 FFmpeg，但未检测到。\n\n"
                "请安装 FFmpeg 并将其加入系统 PATH，\n"
                "或将 ffmpeg 文件夹放到程序目录下。")
            return

        if mode == "混流":
            src = self.advanced_pane.get_audio_source()
            if not src or not os.path.exists(src):
                QMessageBox.warning(
                    self, "警告", "请选择一个有效的音频文件用于混流。")
                return
            if not any(is_video_file(f) for f in files):
                QMessageBox.warning(self, "警告",
                                    "混流模式需要至少一个视频文件。")
                return

        params = self._collect_params()
        self.basic_pane.set_converting(True)
        self.param_pane.set_converting(True)
        self.advanced_pane.set_converting(True)
        self.file_list_pane.set_editable(False)
        self.add_action.setEnabled(False)
        self.add_folder_action.setEnabled(False)
        self.clear_action.setEnabled(False)
        self.rename_action.setEnabled(False)
        self.save_queue_action.setEnabled(False)
        self.load_queue_action.setEnabled(False)

        self.basic_pane.set_overall_progress(0)
        self.basic_pane.set_task_progress(0)
        self.basic_pane.set_detail("正在准备...")
        self.basic_pane.set_convert_text("转换中...")
        self.bottom_tabs.select_log()

        self._conversion.log_message.emit(
            f"模式：{mode}，类型：{ttype}，格式："
            f"{self.basic_pane.get_format()}")
        self._conversion.log_message.emit(f"输出目录：{output_dir}")
        if params.get('extra_args'):
            self._conversion.log_message.emit(
                f"额外参数：{params['extra_args']}")

        started = self._conversion.start(
            list(files), output_dir, params,
            self.basic_pane.get_concurrency())
        if not started:
            self.basic_pane.set_converting(False)
            self.param_pane.set_converting(False)
            self.advanced_pane.set_converting(False)
            self.file_list_pane.set_editable(True)
            self.add_action.setEnabled(True)
            self.add_folder_action.setEnabled(True)
            self.clear_action.setEnabled(True)
            self.rename_action.setEnabled(True)
            self.save_queue_action.setEnabled(True)
            self.load_queue_action.setEnabled(True)
            self.basic_pane.set_convert_text("开始转换")

    def _on_overall_progress(self, completed: int, total: int):
        self.basic_pane.set_overall_progress(
            int((completed / max(1, total)) * 100))
        self.status_bar.showMessage(f"已完成 {completed}/{total}")

    def _on_task_progress(self, percent: int, filename: str,
                          speed: float, eta: float):
        if not self._conversion.is_converting():
            return
        self.basic_pane.set_task_progress(percent)
        speed_str = (f"{speed:.2f}x" if speed < 1 else f"{speed:.1f}x") \
            if speed > 0 else "N/A"
        eta_str = f"{int(eta)}s" if eta > 0 else "计算中..."
        self.basic_pane.set_detail(
            f"正在转换: {filename}  速度: {speed_str}  剩余: {eta_str}")

    def _on_conversion_finished(self, cancelled: bool,
                                failed: list):
        self.basic_pane.set_converting(False)
        self.param_pane.set_converting(False)
        self.advanced_pane.set_converting(False)
        self.file_list_pane.set_editable(True)
        self.add_action.setEnabled(True)
        self.add_folder_action.setEnabled(True)
        self.clear_action.setEnabled(True)
        self.rename_action.setEnabled(True)
        self.save_queue_action.setEnabled(True)
        self.load_queue_action.setEnabled(True)
        self.basic_pane.set_convert_text("开始转换")

        # 标记列表项状态
        for p in self.file_list_pane.get_files():
            self.file_list_pane.mark_success(p)

        if cancelled:
            self.basic_pane.set_detail("已取消")
            self.basic_pane.set_task_progress(0)
            self._refresh_status()
            return

        self.basic_pane.set_detail("所有任务已完成")
        self.basic_pane.set_overall_progress(100)
        self.basic_pane.set_task_progress(100)
        self._refresh_status()

        if failed:
            reply = QMessageBox.question(
                self, "有文件转换失败",
                f"{len(failed)} 个文件转换失败，是否立即重试？",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
            if reply == QMessageBox.Yes:
                self.file_list_pane.clear()
                for f in failed:
                    self.file_list_pane.add_file(f)
                self._start_conversion()
                return
        QMessageBox.information(self, "完成", "所有文件转换完成！")

    # ============================================================
    # 环境 / 其他
    # ============================================================
    def _on_environment_checked(self, ff: bool, fp: bool):
        if not ff or not fp:
            self._append_log(
                "提示：未检测到 FFmpeg/FFprobe。\n"
                "  - 图片转换：可用（Pillow）\n"
                "  - 音频/视频转换、提取音频、混流：不可用")
            self.status_bar.showMessage(
                "未检测到 FFmpeg（仅图片转换可用）")

    def _append_log(self, msg: str):
        self.bottom_tabs.append_log(msg)

    def _open_external_player(self):
        path = self._current_preview_file
        if not path or not os.path.exists(path):
            return
        try:
            if sys.platform == "win32":
                os.startfile(path)
            elif sys.platform == "darwin":
                subprocess.Popen(["open", path])
            else:
                subprocess.Popen(["xdg-open", path])
        except Exception as e:
            QMessageBox.warning(self, "错误", f"无法启动外部播放器：{e}")

    def _show_about(self):
        AboutDialog(self).exec_()

    # ============================================================
    # 生命周期
    # ============================================================
    def closeEvent(self, event):
        try:
            self._conversion.shutdown()
            self._probe.shutdown()
            self.bottom_tabs.dispose()
        except Exception:
            pass
        super().closeEvent(event)
