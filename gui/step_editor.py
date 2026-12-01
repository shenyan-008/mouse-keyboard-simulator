#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
步骤编辑对话框
"""

from copy import deepcopy
from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QGroupBox, 
                           QComboBox, QLabel, QFormLayout, QPushButton, 
                           QDialogButtonBox, QStackedWidget, QFrame, QWidget,
                           QDoubleSpinBox, QLineEdit)
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QFont

from gui.mouse_control import MouseControlWidget
from gui.keyboard_control import KeyboardControlWidget
from gui.text_control import TextControlWidget
from gui.screen_position import ScreenPositionWidget
from gui.button_styles import apply_button_style

class StepEditorDialog(QDialog):
    """步骤编辑对话框"""
    
    def __init__(self, step_data=None, parent=None):
        super().__init__(parent)
        self.step_data = step_data or {}
        self.init_ui()
        self.load_step_data()
        
    def init_ui(self):
        """初始化用户界面"""
        self.setWindowTitle("编辑步骤" if self.step_data else "新增步骤")
        self.setModal(True)
        self.resize(550, 650)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        
        # 操作类型选择组
        type_group = QGroupBox("🔧 操作类型")
        type_group.setStyleSheet("""
            QGroupBox {
                font-weight: 600;
                font-size: 11pt;
                border: 2px solid #E1E8ED;
                border-radius: 12px;
                margin-top: 16px;
                padding: 16px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top left;
                left: 16px;
                top: 8px;
                padding: 4px 12px;
                border-radius: 6px;
            }
        """)
        type_layout = QFormLayout(type_group)
        type_layout.setSpacing(12)
        type_layout.setContentsMargins(12, 20, 12, 12)
        
        self.operation_combo = QComboBox()
        self.operation_combo.addItems(["🖱️ 鼠标操作", "⌨️ 键盘操作", "📝 文本操作"])
        self.operation_combo.setMinimumHeight(42)
        self.operation_combo.currentTextChanged.connect(self.on_operation_type_changed)
        type_layout.addRow("选择操作类型:", self.operation_combo)
        
        # 新增步骤时默认选择鼠标操作
        if not self.step_data:
            self.operation_combo.setCurrentText("🖱️ 鼠标操作")
        
        layout.addWidget(type_group)
        
        # 创建分隔线
        separator = QFrame()
        separator.setFrameShape(QFrame.HLine)
        separator.setFrameShadow(QFrame.Sunken)
        separator.setStyleSheet("""
            QFrame {
                background-color: #E1E8ED;
                border: none;
                max-height: 2px;
            }
        """)
        layout.addWidget(separator)
        
        # 控制面板堆叠窗口
        self.control_stack = QStackedWidget()
        
        # 鼠标控制面板
        mouse_widget = QWidget()
        mouse_layout = QVBoxLayout(mouse_widget)
        self.mouse_control = MouseControlWidget()
        mouse_layout.addWidget(self.mouse_control)
        self.control_stack.addWidget(mouse_widget)
        
        # 键盘控制面板
        keyboard_widget = QWidget()
        keyboard_layout = QVBoxLayout(keyboard_widget)
        self.keyboard_control = KeyboardControlWidget()
        keyboard_layout.addWidget(self.keyboard_control)
        self.control_stack.addWidget(keyboard_widget)
        
        # 文本控制面板
        text_widget = QWidget()
        text_layout = QVBoxLayout(text_widget)
        self.text_control = TextControlWidget()
        text_layout.addWidget(self.text_control)
        self.control_stack.addWidget(text_widget)
        
        layout.addWidget(self.control_stack)
        
        # 屏幕位置选择（仅鼠标操作时显示）
        self.position_group = QGroupBox("🎯 屏幕位置")
        self.position_group.setStyleSheet("""
            QGroupBox {
                font-weight: 600;
                font-size: 11pt;
                border: 2px solid #FAAD14;
                border-radius: 12px;
                margin-top: 16px;
                padding: 16px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top left;
                left: 16px;
                top: 8px;
                padding: 4px 12px;
                color: #D48806;
                border-radius: 6px;
            }
        """)
        position_layout = QVBoxLayout(self.position_group)
        position_layout.setContentsMargins(12, 20, 12, 12)
        self.screen_position = ScreenPositionWidget()
        position_layout.addWidget(self.screen_position)
        layout.addWidget(self.position_group)
        
        # 对话框按钮
        button_box = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel,
            Qt.Horizontal, self)
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        
        # 为对话框按钮应用样式
        ok_button = button_box.button(QDialogButtonBox.Ok)
        cancel_button = button_box.button(QDialogButtonBox.Cancel)
        if ok_button:
            ok_button.setText("确定")
            apply_button_style(ok_button, 'ok', 'normal')
        if cancel_button:
            cancel_button.setText("取消")
            apply_button_style(cancel_button, 'cancel', 'normal')
            
        layout.addWidget(button_box)
        
        # 初始化显示
        self.on_operation_type_changed()
        

        
    def on_operation_type_changed(self):
        """操作类型改变事件"""
        operation_type = self.operation_combo.currentText()
        
        if "鼠标操作" in operation_type:
            self.control_stack.setCurrentIndex(0)
            self.position_group.setVisible(True)
        elif "键盘操作" in operation_type:
            self.control_stack.setCurrentIndex(1)
            self.position_group.setVisible(False)
        elif "文本操作" in operation_type:
            self.control_stack.setCurrentIndex(2)
            self.position_group.setVisible(False)
            
    def load_step_data(self):
        """加载步骤数据到界面"""
        if not self.step_data:
            return
            
        step_type = self.step_data.get("type", "mouse")
        
        if step_type == "mouse":
            self.operation_combo.setCurrentText("🖱️ 鼠标操作")
            self.mouse_control.set_step_data(self.step_data)
            # 加载位置数据
            if "x" in self.step_data and "y" in self.step_data:
                position_data = {
                    "x": self.step_data.get("x", 0),
                    "y": self.step_data.get("y", 0),
                    "relative_mode": self.step_data.get("relative_mode", "绝对坐标"),
                    "offset_x": self.step_data.get("offset_x", 0),
                    "offset_y": self.step_data.get("offset_y", 0)
                }
                self.screen_position.set_position_data(position_data)
        elif step_type == "keyboard":
            self.operation_combo.setCurrentText("⌨️ 键盘操作")
            self.keyboard_control.set_step_data(self.step_data)
        elif step_type == "text":
            self.operation_combo.setCurrentText("📝 文本操作")
            self.text_control.set_step_data(self.step_data)
            
    def get_step_data(self):
        """获取编辑后的步骤数据"""
        operation_type = self.operation_combo.currentText()
        
        if "鼠标操作" in operation_type:
            step_data = self.mouse_control.get_step_data()
            # 添加位置信息
            position_data = self.screen_position.get_position_data()
            step_data.update(position_data)
        elif "键盘操作" in operation_type:
            step_data = self.keyboard_control.get_step_data()
        elif "文本操作" in operation_type:
            step_data = self.text_control.get_step_data()
        else:
            step_data = {}
        
        # 保持原有的启用状态与循环步进配置（防止弹窗编辑静默丢弃 increment_config）
        if self.step_data and "enabled" in self.step_data:
            step_data["enabled"] = self.step_data["enabled"]
        else:
            step_data["enabled"] = True  # 默认启用
        if (
            self.step_data
            and "increment_config" in self.step_data
            and step_data.get("type") == self.step_data.get("type")
        ):
            step_data["increment_config"] = deepcopy(self.step_data["increment_config"])
            
        return step_data
