#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
屏幕位置选择GUI组件
"""

import os
import sys
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGroupBox, 
                           QLabel, QSpinBox, QPushButton, QFormLayout, 
                           QComboBox, QCheckBox, QApplication, QDesktopWidget,
                           QMessageBox, QFrame, QGridLayout, QDialog)
from PyQt5.QtCore import Qt, pyqtSignal, QTimer, QPoint, QRect
from PyQt5.QtGui import QFont, QFontMetrics, QPainter, QPen, QColor, QCursor, QPixmap

from gui.button_styles import apply_button_style
from gui.position_preview import (
    PositionPreviewOverlay,
    move_cursor_safely,
    query_foreground_window_origin,
)

class PositionCaptureWidget(QWidget):
    """位置捕获覆盖窗口 - 支持多屏幕"""
    
    position_captured = pyqtSignal(int, int)
    cancelled = pyqtSignal()
    
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_DeleteOnClose, True)
        self.setWindowOpacity(0.3)
        
        # 获取所有屏幕的联合区域（虚拟桌面）
        desktop = QApplication.desktop()
        
        # 计算所有屏幕的边界矩形
        virtual_rect = desktop.screenGeometry(0)  # 从主屏幕开始
        screen_count = desktop.screenCount()
        
        print(f"🖥️  检测到 {screen_count} 个显示器")
        
        for i in range(screen_count):
            screen_rect = desktop.screenGeometry(i)
            print(f"   显示器 {i+1}: {screen_rect.width()}x{screen_rect.height()} 位置:({screen_rect.x()}, {screen_rect.y()})")
            virtual_rect = virtual_rect.united(screen_rect)
        
        print(f"🖥️  虚拟桌面总尺寸: {virtual_rect.width()}x{virtual_rect.height()} 位置:({virtual_rect.x()}, {virtual_rect.y()})")
        
        # 设置窗口覆盖整个虚拟桌面
        self.setGeometry(virtual_rect)
        
        # 存储虚拟桌面信息
        self.virtual_rect = virtual_rect
        self.screen_count = screen_count
        
        # 设置光标
        self.setCursor(Qt.CrossCursor)
        
        # 当前鼠标位置
        self.current_pos = QPoint()
        
        # 启动定时器更新鼠标位置（绑定 parent 防止析构泄漏）
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_mouse_position)
        self.timer.start(50)  # 20 FPS
        
    def update_mouse_position(self):
        """更新鼠标位置"""
        self.current_pos = QCursor.pos()
        self.update()
        
    def paintEvent(self, event):
        """绘制事件 - 支持多屏幕"""
        if getattr(self, "_surface_released", False):
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        
        # 绘制半透明背景
        painter.fillRect(self.rect(), QColor(0, 0, 0, 100))
        
        # 绘制各个屏幕的边界
        desktop = QApplication.desktop()
        for i in range(self.screen_count):
            screen_rect = desktop.screenGeometry(i)
            # 转换到窗口坐标系
            local_screen_rect = screen_rect.translated(-self.virtual_rect.x(), -self.virtual_rect.y())
            
            # 绘制屏幕边界
            painter.setPen(QPen(QColor(0, 255, 0, 150), 2))
            painter.drawRect(local_screen_rect)
            
            # 绘制屏幕编号
            painter.setPen(QPen(QColor(0, 255, 0, 200), 1))
            painter.setFont(QFont("Arial", 14, QFont.Bold))
            screen_label = f"屏幕 {i+1}"
            painter.drawText(local_screen_rect.x() + 10, local_screen_rect.y() + 30, screen_label)
        
        # 绘制十字线
        pen = QPen(QColor(255, 0, 0, 200), 2)
        painter.setPen(pen)
        
        # 转换全局坐标到窗口坐标
        local_pos = self.mapFromGlobal(self.current_pos)
        
        # 绘制垂直线
        painter.drawLine(local_pos.x(), 0, local_pos.x(), self.height())
        # 绘制水平线
        painter.drawLine(0, local_pos.y(), self.width(), local_pos.y())
        
        # 绘制坐标信息和屏幕信息
        painter.setPen(QPen(QColor(255, 255, 255, 255), 1))
        painter.setFont(QFont("Arial", 12))
        
        # 确定当前鼠标在哪个屏幕上
        current_screen = -1
        for i in range(self.screen_count):
            screen_rect = desktop.screenGeometry(i)
            if screen_rect.contains(self.current_pos):
                current_screen = i
                break
        
        if current_screen >= 0:
            coord_text = f"({self.current_pos.x()}, {self.current_pos.y()}) - 屏幕 {current_screen + 1}"
        else:
            coord_text = f"({self.current_pos.x()}, {self.current_pos.y()}) - 屏幕外"
            
        text_rect = painter.fontMetrics().boundingRect(coord_text)
        
        # 确保文本在窗口内
        text_x = local_pos.x() + 10
        text_y = local_pos.y() - 10
        
        if text_x + text_rect.width() > self.width():
            text_x = local_pos.x() - text_rect.width() - 10
        if text_y < text_rect.height():
            text_y = local_pos.y() + text_rect.height() + 10
            
        # 绘制文本背景
        bg_rect = text_rect.translated(text_x, text_y - text_rect.height())
        bg_rect.adjust(-5, -2, 5, 2)
        painter.fillRect(bg_rect, QColor(0, 0, 0, 180))
        
        # 绘制文本
        painter.drawText(text_x, text_y, coord_text)
        
    def _stop_capture_timer(self):
        if hasattr(self, "timer") and self.timer is not None and self.timer.isActive():
            self.timer.stop()

    def _release_darwin_backing_surface(self):
        """macOS Retina 下关闭全屏透明窗口前先缩至 1x1 并同步刷新，立即释放 ~27MB QIOSurface 缓冲。"""
        if sys.platform == "darwin" and not getattr(self, "_surface_released", False):
            self._surface_released = True
            try:
                if self.isVisible():
                    self.resize(1, 1)
                    self.repaint()
            except Exception:
                pass

    def closeEvent(self, event):
        self._stop_capture_timer()
        self._release_darwin_backing_surface()
        super().closeEvent(event)
        self.deleteLater()

    def mousePressEvent(self, event):
        """鼠标点击事件"""
        if event.button() == Qt.LeftButton:
            self._stop_capture_timer()
            global_pos = self.mapToGlobal(event.pos())
            self.position_captured.emit(global_pos.x(), global_pos.y())
            self.close()
        elif event.button() == Qt.RightButton:
            self._stop_capture_timer()
            self.cancelled.emit()  # 发出取消信号
            self.close()
            
    def keyPressEvent(self, event):
        """键盘事件"""
        if event.key() == Qt.Key_Escape:
            self._stop_capture_timer()
            self.cancelled.emit()  # 发出取消信号
            self.close()
        super().keyPressEvent(event)


class ScreenPositionWidget(QWidget):
    """屏幕位置选择组件"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_x = 0
        self.current_y = 0
        self.capture_widget = None
        self._preview_overlay = None
        self._preview_hid_window = False
        self._evaded_window_states = []
        self.destroyed.connect(lambda *_: (self._cleanup_capture_widget(), self._close_preview_overlay_only()))
        self.init_ui()
        
        # 连接主题变化信号
        self.connect_theme_signals()
        
    def init_ui(self):
        """初始化用户界面"""
        layout = QVBoxLayout(self)
        
        # 多屏幕信息显示
        self.create_screen_info_section(layout)
        
        # 位置设置组
        self.position_group = QGroupBox("📍 屏幕位置")
        self.position_group.setFont(QFont("Microsoft YaHei UI", 10, QFont.Bold))
        # 样式将根据主题动态设置
        position_layout = QFormLayout(self.position_group)
        position_layout.setSpacing(10)
        
        # 坐标输入
        coord_layout = QHBoxLayout()
        
        self.x_spin = QSpinBox()
        self.x_spin.setRange(-9999, 9999)
        self.x_spin.setValue(0)
        self.x_spin.setFont(QFont("Microsoft YaHei UI", 9))
        # 样式将根据主题动态设置
        self.x_spin.valueChanged.connect(self.on_position_changed)
        
        self.y_spin = QSpinBox()
        self.y_spin.setRange(-9999, 9999)
        self.y_spin.setValue(0)
        self.y_spin.setFont(QFont("Microsoft YaHei UI", 9))
        # 样式将根据主题动态设置
        self.y_spin.valueChanged.connect(self.on_position_changed)
        
        x_label = QLabel("➡️ X:")
        x_label.setFont(QFont("Microsoft YaHei UI", 9))
        coord_layout.addWidget(x_label)
        coord_layout.addWidget(self.x_spin)
        
        y_label = QLabel("⬇️ Y:")
        y_label.setFont(QFont("Microsoft YaHei UI", 9))
        coord_layout.addWidget(y_label)
        coord_layout.addWidget(self.y_spin)
        
        position_layout.addRow("坐标:", coord_layout)
        
        # 位置捕获与定位预览按钮（并排布局）
        action_btn_layout = QHBoxLayout()
        action_btn_layout.setSpacing(8)
        self.capture_btn = QPushButton("捕获位置")
        apply_button_style(self.capture_btn, 'capture', 'normal')
        self.capture_btn.setToolTip("全屏拾取鼠标点击处的屏幕坐标（右键或 Esc 取消）")
        self.capture_btn.clicked.connect(self.start_position_capture)

        self.preview_pos_btn = QPushButton("🎯 测试定位")
        apply_button_style(self.preview_pos_btn, 'save', 'normal')
        self.preview_pos_btn.setToolTip("将鼠标移动到当前设定的位置并高亮显示（仅移动鼠标，绝不点击；若被本窗口遮挡会自动短暂避让）")
        self.preview_pos_btn.clicked.connect(self.preview_target_position)

        action_btn_layout.addWidget(self.capture_btn)
        action_btn_layout.addWidget(self.preview_pos_btn)
        position_layout.addRow(action_btn_layout)
        
        # 当前鼠标位置显示
        self.current_pos_label = QLabel("当前鼠标: (0, 0)")
        self.current_pos_label.setStyleSheet("color: blue; font-family: monospace;")
        position_layout.addRow(self.current_pos_label)
        
        layout.addWidget(self.position_group)
        
        # 相对位置设置组
        self.relative_group = QGroupBox("相对位置设置")
        self.relative_group.setFont(QFont("Microsoft YaHei UI", 10, QFont.Bold))
        # 样式将根据主题动态设置
        relative_layout = QFormLayout(self.relative_group)
        relative_layout.setSpacing(10)
        
        # 添加相对位置说明
        relative_help_label = QLabel("""
相对位置设置说明：
• 绝对坐标：直接使用指定的X、Y坐标
• 相对屏幕中心：以屏幕中心为基准点，加上偏移量
• 相对当前位置：以鼠标当前位置为基准，加上偏移量
• 相对窗口：以活动窗口为基准，加上偏移量

偏移量可以为正数或负数，正数向右/向下，负数向左/向上。
        """.strip())
        relative_help_label.setWordWrap(True)
        # 样式将根据主题动态设置
        self.relative_help_label = relative_help_label
        relative_layout.addRow(relative_help_label)
        
        # 相对位置模式
        self.relative_mode_combo = QComboBox()
        self.relative_mode_combo.addItems([
            "绝对坐标", "相对屏幕中心", "相对当前位置", "相对窗口"
        ])
        relative_layout.addRow("位置模式:", self.relative_mode_combo)
        
        # 偏移量
        offset_layout = QHBoxLayout()
        
        self.offset_x_spin = QSpinBox()
        self.offset_x_spin.setRange(-9999, 9999)
        self.offset_x_spin.setValue(0)
        
        self.offset_y_spin = QSpinBox()
        self.offset_y_spin.setRange(-9999, 9999)
        self.offset_y_spin.setValue(0)
        
        offset_layout.addWidget(QLabel("X偏移:"))
        offset_layout.addWidget(self.offset_x_spin)
        offset_layout.addWidget(QLabel("Y偏移:"))
        offset_layout.addWidget(self.offset_y_spin)
        
        relative_layout.addRow("偏移量:", offset_layout)
        
        layout.addWidget(self.relative_group)
        
        # 鼠标位置更新定时器（绑定 parent，不可见时自动暂停节省 CPU）
        self.mouse_timer = QTimer(self)
        self.mouse_timer.timeout.connect(self.update_current_mouse_position)
        if self.isVisible():
            self.mouse_timer.start(100)  # 10 FPS

        # 位置捕获超时恢复定时器（可取消，防止提前完成后 30 秒误弹前台）
        self._capture_timeout_timer = QTimer(self)
        self._capture_timeout_timer.setSingleShot(True)
        self._capture_timeout_timer.timeout.connect(self._on_capture_timeout)

        # 测试定位准星自动收起与窗口恢复定时器
        self._preview_timer = QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.timeout.connect(self._finish_position_preview)
        
        # 初始化屏幕信息
        self.update_screen_info()

    def showEvent(self, event):
        super().showEvent(event)
        if hasattr(self, 'mouse_timer') and not self.mouse_timer.isActive():
            self.mouse_timer.start(100)

    def hideEvent(self, event):
        if hasattr(self, 'mouse_timer') and self.mouse_timer.isActive():
            self.mouse_timer.stop()
        super().hideEvent(event)
        
    def on_position_changed(self):
        """位置改变事件"""
        self.current_x = self.x_spin.value()
        self.current_y = self.y_spin.value()
        
    def create_screen_info_section(self, layout):
        """创建屏幕信息显示部分"""
        self.screen_info_group = QGroupBox("🖥️ 多屏幕信息")
        self.screen_info_group.setFont(QFont("Microsoft YaHei UI", 10, QFont.Bold))
        # 样式将根据主题动态设置
        screen_info_layout = QVBoxLayout(self.screen_info_group)
        
        # 屏幕信息显示
        self.screen_info_label = QLabel("检测中...")
        self.screen_info_label.setWordWrap(True)
        # 样式将根据主题动态设置
        screen_info_layout.addWidget(self.screen_info_label)
        
        # 屏幕选择
        screen_select_layout = QHBoxLayout()
        screen_select_layout.addWidget(QLabel("目标屏幕:"))
        
        self.screen_combo = QComboBox()
        self.screen_combo.currentIndexChanged.connect(self.on_screen_selection_changed)
        screen_select_layout.addWidget(self.screen_combo)
        
        # 在指定屏幕上显示快速位置按钮
        self.screen_center_btn = QPushButton("屏幕中心")
        apply_button_style(self.screen_center_btn, 'default', 'small')
        self.screen_center_btn.clicked.connect(self.set_selected_screen_center)
        screen_select_layout.addWidget(self.screen_center_btn)
        
        screen_info_layout.addLayout(screen_select_layout)
        layout.addWidget(self.screen_info_group)
        
    def update_screen_info(self):
        """更新屏幕信息显示"""
        desktop = QApplication.desktop()
        screen_count = desktop.screenCount()
        
        info_text = f"检测到 {screen_count} 个显示器:\n"
        
        # 更新屏幕选择下拉框
        self.screen_combo.clear()
        self.screen_combo.addItem("自动选择", -1)
        
        for i in range(screen_count):
            screen_rect = desktop.screenGeometry(i)
            is_primary = (i == desktop.primaryScreen())
            primary_text = " (主屏幕)" if is_primary else ""
            
            info_text += f"  屏幕 {i+1}{primary_text}: {screen_rect.width()}×{screen_rect.height()}"
            info_text += f" 位置:({screen_rect.x()}, {screen_rect.y()})\n"
            
            combo_text = f"屏幕 {i+1}{primary_text} ({screen_rect.width()}×{screen_rect.height()})"
            self.screen_combo.addItem(combo_text, i)
        
        # 计算虚拟桌面总尺寸
        virtual_rect = desktop.screenGeometry(0)
        for i in range(1, screen_count):
            virtual_rect = virtual_rect.united(desktop.screenGeometry(i))
        
        info_text += f"\n虚拟桌面总尺寸: {virtual_rect.width()}×{virtual_rect.height()}"
        info_text += f" 范围:({virtual_rect.x()}, {virtual_rect.y()}) 到 "
        info_text += f"({virtual_rect.x() + virtual_rect.width()}, {virtual_rect.y() + virtual_rect.height()})"
        
        self.screen_info_label.setText(info_text)
        
    def on_screen_selection_changed(self, index):
        """屏幕选择改变事件"""
        screen_index = self.screen_combo.itemData(index)
        self.screen_center_btn.setEnabled(screen_index >= 0)
        
    def set_selected_screen_center(self):
        """设置选中屏幕的中心位置"""
        screen_index = self.screen_combo.itemData(self.screen_combo.currentIndex())
        if screen_index >= 0:
            desktop = QApplication.desktop()
            screen_rect = desktop.screenGeometry(screen_index)
            center_x = screen_rect.x() + screen_rect.width() // 2
            center_y = screen_rect.y() + screen_rect.height() // 2
            
            self.x_spin.setValue(center_x)
            self.y_spin.setValue(center_y)
        
    def _collect_host_windows(self):
        """收集当前所属顶层窗口（若处于模态 QDialog 中，同时收集背后遮挡屏幕的父主窗口）。"""
        top_win = self.window()
        if top_win is None or top_win is self:
            return []
        windows = [top_win]
        if isinstance(top_win, QDialog) and top_win.parentWidget() is not None:
            parent_win = top_win.parentWidget().window()
            if parent_win is not None and parent_win not in windows:
                windows.append(parent_win)
        return windows

    def _evade_host_windows(self):
        """安全避让宿主窗口：普通主窗口直接 hide；模态 QDialog 改用透明度置 0 避免终止 exec_() 事件循环。"""
        if self._evaded_window_states:
            return True
        host_windows = [w for w in self._collect_host_windows() if w.isVisible()]
        if not host_windows:
            return False
        top_win = host_windows[0]
        if isinstance(top_win, QDialog):
            for w in host_windows:
                self._evaded_window_states.append((w, "opacity", float(w.windowOpacity())))
                w.setWindowOpacity(0.0)
        else:
            self._evaded_window_states.append((top_win, "hide", None))
            top_win.hide()
        QApplication.processEvents()
        return True

    def start_position_capture(self):
        """开始位置捕获"""
        if self.capture_widget:
            return
            
        self.capture_widget = PositionCaptureWidget()
        self.capture_widget.position_captured.connect(self.on_position_captured)
        self.capture_widget.cancelled.connect(self.on_capture_cancelled)
        self.capture_widget.show()
        
        # 临时避让宿主窗口（兼容主窗口与模态编辑弹窗）
        self._evade_host_windows()
        
        # 设置可取消的超时恢复定时器（防止意外情况）
        self._capture_timeout_timer.start(30000)  # 30秒超时
        
    def _cleanup_capture_widget(self):
        """安全停止并销毁位置捕获覆盖窗口，杜绝 20FPS 僵尸定时器与分层表面残留。"""
        if self.capture_widget is not None:
            widget, self.capture_widget = self.capture_widget, None
            try:
                if hasattr(widget, "_stop_capture_timer"):
                    widget._stop_capture_timer()
                if hasattr(widget, "_release_darwin_backing_surface"):
                    widget._release_darwin_backing_surface()
                widget.close()
                widget.deleteLater()
            except RuntimeError:
                pass

    def _on_capture_timeout(self):
        """位置捕获超时：先关闭覆盖窗口，再恢复主窗口。"""
        self._cleanup_capture_widget()
        self.restore_main_window()

    def on_position_captured(self, x, y):
        """位置捕获完成"""
        self._capture_timeout_timer.stop()
        self.x_spin.setValue(x)
        self.y_spin.setValue(y)
        self.current_x = x
        self.current_y = y
        
        self._cleanup_capture_widget()
        self.restore_main_window()
        
    def on_capture_cancelled(self):
        """位置捕获被取消"""
        self._capture_timeout_timer.stop()
        self._cleanup_capture_widget()
        self.restore_main_window()
        
    def restore_main_window(self):
        """恢复主窗口或模态弹窗显示状态"""
        if self._evaded_window_states:
            states, self._evaded_window_states = list(self._evaded_window_states), []
            for win_obj, mode, prev_val in reversed(states):
                try:
                    if mode == "opacity":
                        win_obj.setWindowOpacity(1.0 if prev_val is None else prev_val)
                    else:
                        win_obj.show()
                except RuntimeError:
                    pass
            top_win = states[0][0]
            try:
                top_win.raise_()
                top_win.activateWindow()
            except RuntimeError:
                pass
            return

        main_window = self.window()
        if main_window is not None:
            main_window.show()
            main_window.raise_()
            main_window.activateWindow()

    _query_foreground_window_origin = staticmethod(query_foreground_window_origin)

    def resolve_preview_coordinates(self, cursor_pos=None, window_origin_getter=None):
        """根据当前坐标/相对模式计算实际屏幕目标坐标 (x, y)。"""
        mode = self.relative_mode_combo.currentText()
        x = int(self.x_spin.value())
        y = int(self.y_spin.value())
        offset_x = int(self.offset_x_spin.value())
        offset_y = int(self.offset_y_spin.value())

        if mode in ("", "绝对坐标", None):
            return x, y
        if mode == "相对屏幕中心":
            desktop = QApplication.desktop()
            selected_screen = self.screen_combo.itemData(self.screen_combo.currentIndex())
            idx = selected_screen if (selected_screen is not None and selected_screen >= 0) else desktop.primaryScreen()
            srect = desktop.screenGeometry(idx)
            cx = srect.x() + srect.width() // 2
            cy = srect.y() + srect.height() // 2
            return cx + offset_x, cy + offset_y
        if mode == "相对当前位置":
            pos = cursor_pos if cursor_pos is not None else QCursor.pos()
            return int(pos.x()) + offset_x, int(pos.y()) + offset_y
        if mode == "相对窗口":
            getter = window_origin_getter or self._query_foreground_window_origin
            wx, wy = getter()
            return int(wx) + offset_x, int(wy) + offset_y
        return x, y

    _move_cursor_safely = staticmethod(move_cursor_safely)

    def _close_preview_overlay_only(self):
        if self._preview_overlay is not None:
            overlay, self._preview_overlay = self._preview_overlay, None
            try:
                if hasattr(overlay, "_release_darwin_backing_surface"):
                    overlay._release_darwin_backing_surface()
                overlay.close()
                overlay.deleteLater()
            except RuntimeError:
                pass

    def _finish_position_preview(self):
        """结束测试定位：关闭准星提示框，并在曾避让隐藏宿主窗口时自动恢复。"""
        self._preview_timer.stop()
        self._close_preview_overlay_only()
        if self._preview_hid_window or self._evaded_window_states:
            self._preview_hid_window = False
            self.restore_main_window()

    def preview_target_position(self, checked=False, duration_ms=1250):
        """移动鼠标到目标位置并显示醒目红圈准星；若被当前窗口遮挡则智能短暂避让。"""
        del checked  # 兼容 QPushButton.clicked(bool) 默认信号参数
        self._preview_timer.stop()
        self._close_preview_overlay_only()

        host_windows = [w for w in self._collect_host_windows() if w.isVisible()]
        initial_cursor = QCursor.pos()
        mode = self.relative_mode_combo.currentText()

        def _show_at(tx, ty):
            self._move_cursor_safely(tx, ty)
            self._preview_overlay = PositionPreviewOverlay(tx, ty)
            self._preview_overlay.show()
            self.current_pos_label.setText(f"🎯 测试定位: ({tx}, {ty})")
            self._preview_timer.start(max(200, int(duration_ms)))

        if mode == "相对窗口":
            if host_windows and not self._preview_hid_window:
                self._preview_hid_window = self._evade_host_windows()

            def _delayed_window_resolve():
                try:
                    tx, ty = self.resolve_preview_coordinates(cursor_pos=initial_cursor)
                except Exception as exc:
                    self._finish_position_preview()
                    QMessageBox.warning(self, "定位预览提示", f"无法计算相对窗口坐标：\n{exc}")
                    return
                _show_at(tx, ty)

            QTimer.singleShot(120 if self._preview_hid_window else 0, _delayed_window_resolve)
            return

        tx, ty = self.resolve_preview_coordinates(cursor_pos=initial_cursor)
        occluded = any(
            w.frameGeometry().adjusted(-32, -32, 32, 32).contains(QPoint(tx, ty))
            for w in host_windows
        )
        if occluded and not self._preview_hid_window:
            self._preview_hid_window = self._evade_host_windows()

        _show_at(tx, ty)
        
    def set_relative_position(self, x_factor, y_factor):
        """设置相对位置 - 支持多屏幕"""
        desktop = QApplication.desktop()
        
        # 检查是否选择了特定屏幕
        selected_screen = self.screen_combo.itemData(self.screen_combo.currentIndex())
        
        if selected_screen >= 0:
            # 使用选中的屏幕
            screen_rect = desktop.screenGeometry(selected_screen)
            print(f"🖥️  使用屏幕 {selected_screen + 1} 计算相对位置")
        else:
            # 使用主屏幕
            screen_rect = desktop.screenGeometry(desktop.primaryScreen())
            print(f"🖥️  使用主屏幕计算相对位置")
        
        # 计算绝对坐标（考虑屏幕偏移）
        if x_factor == -1:  # 右边
            x = screen_rect.x() + screen_rect.width()
        elif x_factor == 0.5:  # 中心
            x = screen_rect.x() + screen_rect.width() // 2
        else:  # 左边或0
            x = screen_rect.x() + int(screen_rect.width() * x_factor)
            
        if y_factor == -1:  # 底部
            y = screen_rect.y() + screen_rect.height()
        elif y_factor == 0.5:  # 中心
            y = screen_rect.y() + screen_rect.height() // 2
        else:  # 顶部或0
            y = screen_rect.y() + int(screen_rect.height() * y_factor)
            
        self.x_spin.setValue(x)
        self.y_spin.setValue(y)
        
    def update_current_mouse_position(self):
        """更新当前鼠标位置显示 - 支持多屏幕"""
        pos = QCursor.pos()
        
        # 确定鼠标在哪个屏幕上
        desktop = QApplication.desktop()
        screen_count = desktop.screenCount()
        current_screen = -1
        
        for i in range(screen_count):
            screen_rect = desktop.screenGeometry(i)
            if screen_rect.contains(pos):
                current_screen = i
                break
        
        if current_screen >= 0:
            screen_text = f" [屏幕 {current_screen + 1}]"
        else:
            screen_text = " [屏幕外]"
            
        self.current_pos_label.setText(f"当前鼠标: ({pos.x()}, {pos.y()}){screen_text}")
        
    def get_position_data(self):
        """获取位置数据"""
        # 确保current_x和current_y与输入框同步
        self.current_x = self.x_spin.value()
        self.current_y = self.y_spin.value()
        
        return {
            "x": self.current_x,
            "y": self.current_y,
            "relative_mode": self.relative_mode_combo.currentText(),
            "offset_x": self.offset_x_spin.value(),
            "offset_y": self.offset_y_spin.value()
        }
        
    def set_position_data(self, position_data):
        """设置位置数据"""
        self.x_spin.setValue(position_data.get("x", 0))
        self.y_spin.setValue(position_data.get("y", 0))
        
        mode = position_data.get("relative_mode", "绝对坐标")
        index = self.relative_mode_combo.findText(mode)
        if index >= 0:
            self.relative_mode_combo.setCurrentIndex(index)
            
        self.offset_x_spin.setValue(position_data.get("offset_x", 0))
        self.offset_y_spin.setValue(position_data.get("offset_y", 0))
        
        self.current_x = self.x_spin.value()
        self.current_y = self.y_spin.value()
        
    def connect_theme_signals(self):
        """连接主题变化信号"""
        try:
            from gui.theme_manager import safe_connect_theme
            safe_connect_theme(self, self.on_theme_changed, apply_immediately=True)
        except (ImportError, RuntimeError):
            pass
            
    def on_theme_changed(self, theme_name):
        """主题改变事件处理"""
        self.update_groups_style()
        
    def update_groups_style(self):
        """更新所有组的样式"""
        try:
            from gui.theme_manager import theme_manager
            is_dark = theme_manager.is_dark_theme()
            
            # 屏幕信息组样式
            if hasattr(self, 'screen_info_group'):
                if is_dark:
                    self.screen_info_group.setStyleSheet("""
                        QGroupBox {
                            font-weight: bold;
                            border: 2px solid #42A5F5;
                            border-radius: 8px;
                            margin-top: 1ex;
                            padding-top: 12px;
                            background-color: #333333;
                            color: #f0f0f0;
                        }
                        QGroupBox::title {
                            subcontrol-origin: margin;
                            left: 12px;
                            padding: 0 8px 0 8px;
                            color: #64B5F6;
                            font-size: 10pt;
                            font-weight: bold;
                        }
                    """)
                    # 屏幕信息标签样式
                    self.screen_info_label.setStyleSheet("""
                        QLabel {
                            background-color: #404040;
                            padding: 8px;
                            border-radius: 4px;
                            font-family: monospace;
                            font-size: 9pt;
                            color: #f0f0f0;
                            border: 1px solid #666666;
                        }
                    """)
                else:
                    self.screen_info_group.setStyleSheet("""
                        QGroupBox {
                            font-weight: bold;
                            border: 2px solid #3498db;
                            border-radius: 8px;
                            margin-top: 1ex;
                            padding-top: 12px;
                            background-color: white;
                            color: #2c3e50;
                        }
                        QGroupBox::title {
                            subcontrol-origin: margin;
                            left: 12px;
                            padding: 0 8px 0 8px;
                            color: #2980b9;
                            font-size: 10pt;
                            font-weight: bold;
                        }
                    """)
                    # 屏幕信息标签样式
                    self.screen_info_label.setStyleSheet("""
                        QLabel {
                            background-color: #f8f9fa;
                            padding: 8px;
                            border-radius: 4px;
                            font-family: monospace;
                            font-size: 9pt;
                            color: #2c3e50;
                            border: 1px solid #dee2e6;
                        }
                    """)
            
            # 位置组样式
            if hasattr(self, 'position_group'):
                if is_dark:
                    self.position_group.setStyleSheet("""
                        QGroupBox {
                            font-weight: bold;
                            border: 2px solid #FFA726;
                            border-radius: 8px;
                            margin-top: 1ex;
                            padding-top: 12px;
                            background-color: #333333;
                            color: #f0f0f0;
                        }
                        QGroupBox::title {
                            subcontrol-origin: margin;
                            left: 12px;
                            padding: 0 8px 0 8px;
                            color: #FFB74D;
                            font-size: 10pt;
                            font-weight: bold;
                        }
                    """)
                else:
                    self.position_group.setStyleSheet("""
                        QGroupBox {
                            font-weight: bold;
                            border: 2px solid #f39c12;
                            border-radius: 8px;
                            margin-top: 1ex;
                            padding-top: 12px;
                            background-color: white;
                            color: #2c3e50;
                        }
                        QGroupBox::title {
                            subcontrol-origin: margin;
                            left: 12px;
                            padding: 0 8px 0 8px;
                            color: #e67e22;
                            font-size: 10pt;
                            font-weight: bold;
                        }
                    """)
            
            # 相对位置组样式
            if hasattr(self, 'relative_group'):
                if is_dark:
                    self.relative_group.setStyleSheet("""
                        QGroupBox {
                            font-weight: bold;
                            border: 2px solid #66BB6A;
                            border-radius: 8px;
                            margin-top: 1ex;
                            padding-top: 12px;
                            background-color: #333333;
                            color: #f0f0f0;
                        }
                        QGroupBox::title {
                            subcontrol-origin: margin;
                            left: 12px;
                            padding: 0 8px 0 8px;
                            color: #81C784;
                            font-size: 10pt;
                            font-weight: bold;
                        }
                    """)
                    # 帮助标签样式
                    if hasattr(self, 'relative_help_label'):
                        self.relative_help_label.setStyleSheet("""
                            QLabel {
                                background-color: #2d4a2d;
                                border: 1px solid #66BB6A;
                                border-radius: 4px;
                                padding: 8px;
                                font-size: 9pt;
                                color: #C8E6C9;
                            }
                        """)
                else:
                    self.relative_group.setStyleSheet("""
                        QGroupBox {
                            font-weight: bold;
                            border: 2px solid #27ae60;
                            border-radius: 8px;
                            margin-top: 1ex;
                            padding-top: 12px;
                            background-color: white;
                            color: #2c3e50;
                        }
                        QGroupBox::title {
                            subcontrol-origin: margin;
                            left: 12px;
                            padding: 0 8px 0 8px;
                            color: #229954;
                            font-size: 10pt;
                            font-weight: bold;
                        }
                    """)
                    # 帮助标签样式
                    if hasattr(self, 'relative_help_label'):
                        self.relative_help_label.setStyleSheet("""
                            QLabel {
                                background-color: #e8f5e8;
                                border: 1px solid #c3e6c3;
                                border-radius: 4px;
                                padding: 8px;
                                font-size: 9pt;
                                color: #2d5016;
                            }
                        """)
                        
        except ImportError:
            pass

