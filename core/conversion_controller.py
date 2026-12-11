# -*- coding: utf-8 -*-
"""转换调度器 (对应 Java ConversionController)。

- 信号驱动 UI 更新（log_message / overall_progress / task_progress / finished）
- generation 机制防止旧任务的回调误触发收尾（对齐 Java 版）
- 所有状态操作在主线程（QThread 信号天然排队）
"""

import os

from PyQt5.QtCore import QObject, pyqtSignal

from core.conversion_task import ConversionTask


class ConversionController(QObject):
    log_message = pyqtSignal(str)
    overall_progress = pyqtSignal(int, int)  # completed, total
    task_progress = pyqtSignal(int, str, float, float)
    finished = pyqtSignal(bool, list)        # cancelled, failed_paths

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pending: list = []
        self._active: list = []
        self._failed: list = []
        self._completed = 0
        self._total = 0
        self._generation = 0
        self._is_converting = False
        self._cancel_requested = False
        self._output_dir = ""
        self._params = None
        self._concurrency = 1

    # ------------------------------------------------------- API
    def start(self, files: list, out_dir: str, params: dict,
              concurrency: int) -> bool:
        if self._is_converting or self._active:
            self.log_message.emit("上一次任务尚未完成，请稍候重试。")
            return False
        self._generation += 1
        self._is_converting = True
        self._cancel_requested = False
        self._completed = 0
        self._total = len(files)
        self._pending = list(files)
        self._active = []
        self._failed = []
        self._output_dir = out_dir
        self._params = params
        self._concurrency = max(1, concurrency)

        self.log_message.emit("=" * 50)
        self.log_message.emit(
            f"开始转换任务：{self._total} 个文件，并发：{self._concurrency}")
        self._run_next()
        return True

    def cancel(self):
        if not self._is_converting:
            return
        self._cancel_requested = True
        self._pending.clear()
        self._generation += 1  # 使旧回调失效
        tasks = list(self._active)
        self._is_converting = False
        for t in tasks:
            t.cancel()
        self.log_message.emit("任务已取消。")
        self.finished.emit(True, list(self._failed))

    def is_converting(self) -> bool:
        return self._is_converting

    def shutdown(self):
        self._cancel_requested = True
        self._generation += 1
        for t in list(self._active):
            t.cancel()

    # ------------------------------------------------------- 内部
    def _run_next(self):
        if not self._is_converting or self._cancel_requested:
            return

        gen = self._generation
        while (len(self._active) < self._concurrency
               and self._pending
               and not self._cancel_requested):
            fp = self._pending.pop(0)
            task = ConversionTask(fp, self._output_dir, self._params,
                                  generation=gen)
            task.file_done.connect(self._on_task_done)
            task.progress.connect(self._on_task_progress)
            self._active.append(task)
            task.start()

        if not self._active and not self._pending:
            self._is_converting = False
            self.log_message.emit("=" * 50)
            self.log_message.emit("所有转换任务已完成。")
            self.finished.emit(False, list(self._failed))

    def _on_task_progress(self, percent, filename, speed, eta):
        self.task_progress.emit(percent, filename, speed, eta)

    def _on_task_done(self, filename, success, error_msg, elapsed):
        sender = self.sender()
        if sender is None or getattr(sender, 'generation', -1) != self._generation:
            if sender is not None and sender in self._active:
                self._active.remove(sender)
                sender.deleteLater()
            return

        self._completed += 1
        self.overall_progress.emit(self._completed, self._total)

        base = os.path.basename(filename)
        status = "✔ 成功: " if success else "✘ 失败: "
        extra = "" if success else f"  原因: {error_msg}"
        self.log_message.emit(f"{status}{base} ({elapsed:.2f}s){extra}")

        if not success and error_msg != "用户取消":
            self._failed.append(filename)

        if sender in self._active:
            self._active.remove(sender)
            sender.deleteLater()

        self._run_next()
