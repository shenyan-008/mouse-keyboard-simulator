#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""保存调度器：把短时间内的多次保存请求合并成一次写入。"""

from PyQt5.QtCore import QObject, QTimer


DEFAULT_SAVE_INTERVAL_MS = 500


class SaveScheduler(QObject):
    """单入口、单次触发的防抖保存队列。

    连续调用 ``schedule`` 只保留最后一次任务；计时窗口结束或显式
    ``flush`` 时执行一次。所有调用都应发生在 GUI 线程。
    """

    def __init__(self, parent=None, interval_ms=DEFAULT_SAVE_INTERVAL_MS):
        super().__init__(parent)
        self._interval = max(1, int(interval_ms))
        self._job = None
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._run)

    def schedule(self, job):
        """登记保存任务并重置计时窗口。"""
        self._job = job
        self._timer.start(self._interval)

    def cancel(self):
        """取消尚未执行的保存任务。"""
        self._timer.stop()
        self._job = None

    def has_pending(self):
        return self._job is not None and self._timer.isActive()

    def flush(self):
        """立即执行挂起任务；没有挂起任务时什么也不做。"""
        self._timer.stop()
        job, self._job = self._job, None
        if job is None:
            return
        try:
            job()
        except Exception as exc:  # 自动保存失败不打断用户操作
            print(f"自动保存执行失败: {exc}")

    def _run(self):
        self.flush()
