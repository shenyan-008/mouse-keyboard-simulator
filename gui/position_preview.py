#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
目标屏幕坐标红圈靶心预览浮层与跨平台光标/前台窗口辅助函数
"""

import os
import sys
from PyQt5.QtWidgets import QWidget, QApplication
from PyQt5.QtCore import Qt, QPoint, QRect
from PyQt5.QtGui import QFont, QFontMetrics, QPainter, QPen, QColor, QCursor


class PositionPreviewOverlay(QWidget):
    """目标位置准星与坐标气泡穿透提示框（OS 级鼠标穿透、不抢焦点、自适应高分屏宽度）。"""

    HALF_W = 220
    HALF_H = 84

    def __init__(self, target_x, target_y):
        super().__init__(None)
        self.target_x = int(target_x)
        self.target_y = int(target_y)
        self._label = f"({self.target_x}, {self.target_y})"
        font_family = "PingFang SC" if sys.platform == "darwin" else "Microsoft YaHei UI"
        font_pt = 12 if sys.platform == "darwin" else 10
        self._font = QFont(font_family, font_pt, QFont.Bold)
        fm = QFontMetrics(self._font)
        self._pill_w = fm.horizontalAdvance(self._label) + 26
        self._pill_h = fm.height() + 14
        self.half_w = max(self.HALF_W, 40 + self._pill_w + 18)
        self.half_h = max(self.HALF_H, max(34, self._pill_h // 2) + 18)

        flags = (
            Qt.Tool
            | Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.WindowDoesNotAcceptFocus
            | getattr(Qt, "WindowTransparentForInput", 0)
        )
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_DeleteOnClose, True)
        self.setGeometry(
            self.target_x - self.half_w,
            self.target_y - self.half_h,
            self.half_w * 2,
            self.half_h * 2,
        )

    def _release_darwin_backing_surface(self):
        if sys.platform == "darwin" and not getattr(self, "_surface_released", False):
            self._surface_released = True
            try:
                if self.isVisible():
                    self.resize(1, 1)
                    self.repaint()
            except Exception:
                pass

    def closeEvent(self, event):
        self._release_darwin_backing_surface()
        super().closeEvent(event)
        self.deleteLater()

    def showEvent(self, event):
        super().showEvent(event)
        if os.name == "nt":
            try:
                import ctypes
                hwnd = int(self.winId())
                if hwnd:
                    gwl_exstyle = -20
                    ws_ex_transparent = 0x00000020
                    ws_ex_noactivate = 0x08000000
                    cur = ctypes.windll.user32.GetWindowLongW(hwnd, gwl_exstyle)
                    ctypes.windll.user32.SetWindowLongW(
                        hwnd, gwl_exstyle, cur | ws_ex_transparent | ws_ex_noactivate
                    )
            except Exception:
                pass

    def paintEvent(self, event):
        if getattr(self, "_surface_released", False):
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        cx, cy = self.half_w, self.half_h
        if sys.platform == "darwin":
            local_pt = self.mapFromGlobal(QPoint(self.target_x, self.target_y))
            if 0 <= local_pt.x() <= self.width() and 0 <= local_pt.y() <= self.height():
                cx, cy = local_pt.x(), local_pt.y()

        # 外圈半透明红色光晕（内圈挖空保持 100% 透明，绝不给指针尖端下的真实画面蒙上红雾）
        painter.setBrush(QColor(255, 59, 48, 48))
        painter.setPen(QPen(QColor(255, 59, 48, 175), 2))
        painter.drawEllipse(QPoint(cx, cy), 30, 30)
        painter.save()
        painter.setCompositionMode(QPainter.CompositionMode_Clear)
        painter.setBrush(Qt.transparent)
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(QPoint(cx, cy), 12, 12)
        painter.restore()

        # 白色反差衬底环 + 红色内靶环（黑白背景均清晰可见）
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(QColor(255, 255, 255, 220), 4))
        painter.drawEllipse(QPoint(cx, cy), 14, 14)
        painter.setPen(QPen(QColor(255, 59, 48, 250), 2.5))
        painter.drawEllipse(QPoint(cx, cy), 14, 14)

        # 四向十字准星（中心留出 10x10 空白窗口，绝不遮挡指针尖端下的真实像素）
        painter.setPen(QPen(QColor(255, 59, 48, 250), 2))
        painter.drawLine(cx - 26, cy, cx - 6, cy)
        painter.drawLine(cx + 6, cy, cx + 26, cy)
        painter.drawLine(cx, cy - 26, cx, cy - 6)
        painter.drawLine(cx, cy + 6, cx, cy + 26)

        # 坐标气泡（贴近屏幕右边缘时自动翻到左侧，高分屏自适应宽度绝不裁切）
        painter.setFont(self._font)
        pill_w = self._pill_w
        pill_h = self._pill_h

        place_left = False
        app = QApplication.instance()
        screen = app.screenAt(QPoint(self.target_x, self.target_y)) if app else None
        if screen is None and app is not None:
            screen = app.primaryScreen()
        if screen is not None:
            srect = screen.geometry()
            if self.target_x + 36 + pill_w > srect.right():
                place_left = True

        pill_x = (cx - 36 - pill_w) if place_left else (cx + 36)
        pill_y = cy - pill_h // 2
        pill_rect = QRect(pill_x, pill_y, pill_w, pill_h)

        painter.setBrush(QColor(20, 25, 34, 230))
        painter.setPen(QPen(QColor(255, 107, 107, 230), 1.5))
        painter.drawRoundedRect(pill_rect, 8, 8)
        painter.setPen(QColor(255, 255, 255, 250))
        painter.drawText(pill_rect, Qt.AlignCenter, self._label)


def query_foreground_window_origin():
    """读取当前系统活动目标窗口左上角坐标（与执行引擎共用 core.window_locator 逻辑）。"""
    from core.window_locator import get_target_window_origin
    return get_target_window_origin(prefer_external_to_pid=os.getpid())


def move_cursor_safely(x, y):
    """只移动系统鼠标指针到 (x, y)，绝不触发点击；受限环境忽略权限异常。"""
    tx, ty = int(x), int(y)
    try:
        QCursor.setPos(tx, ty)
    except Exception:
        pass
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.user32.SetCursorPos(tx, ty)
        except Exception:
            pass
    elif sys.platform == "darwin":
        if os.environ.get("QT_QPA_PLATFORM", "").strip().lower() in ("offscreen", "minimal"):
            return
        try:
            import Quartz
            Quartz.CGWarpMouseCursorPosition((float(tx), float(ty)))
            ev = Quartz.CGEventCreateMouseEvent(None, Quartz.kCGEventMouseMoved, (float(tx), float(ty)), 0)
            Quartz.CGEventPost(Quartz.kCGHIDEventTap, ev)
            return
        except Exception:
            pass
        try:
            import pyautogui
            pyautogui.moveTo(tx, ty, _pause=False)
        except Exception:
            pass
