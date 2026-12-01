#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""鼠标控制 GUI 组件。"""

from PyQt5.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGroupBox,
    QComboBox,
    QSpinBox,
    QDoubleSpinBox,
    QLabel,
    QFormLayout,
    QCheckBox,
)
from PyQt5.QtGui import QFont


class MouseControlWidget(QWidget):
    """鼠标控制组件。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()
        self.connect_theme_signals()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(8, 8, 8, 8)

        self.mouse_group = QGroupBox("鼠标操作")
        self.mouse_group.setFont(QFont("Microsoft YaHei UI", 10, QFont.Bold))
        mouse_layout = QFormLayout(self.mouse_group)
        mouse_layout.setSpacing(10)
        mouse_layout.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)
        self.mouse_layout = mouse_layout

        self.action_combo = QComboBox()
        self.action_combo.setFont(QFont("Microsoft YaHei UI", 9))
        self.action_combo.addItems([
            "请选择操作", "左键单击", "左键双击", "左键按下", "左键释放", "左键长按",
            "右键单击", "右键双击", "右键按下", "右键释放", "右键长按",
            "中键单击", "中键双击", "中键按下", "中键释放", "中键长按",
            "滚轮向上", "滚轮向下", "滚轮向左", "滚轮向右",
            "移动鼠标", "拖拽操作"
        ])
        self.action_combo.setCurrentIndex(1)
        mouse_layout.addRow("操作类型:", self.action_combo)

        self.click_count_spin = QSpinBox()
        self.click_count_spin.setRange(1, 10)
        self.click_count_spin.setValue(1)
        self.click_count_spin.setFont(QFont("Microsoft YaHei UI", 9))
        click_label = QLabel("点击次数:")
        click_label.setFont(QFont("Microsoft YaHei UI", 9))
        self._click_count_row = mouse_layout.rowCount()
        mouse_layout.addRow(click_label, self.click_count_spin)

        self.hold_duration_spin = QDoubleSpinBox()
        self.hold_duration_spin.setRange(0.1, 10.0)
        self.hold_duration_spin.setValue(1.0)
        self.hold_duration_spin.setSingleStep(0.1)
        self.hold_duration_spin.setDecimals(2)
        self.hold_duration_spin.setSuffix(" 秒")
        self.hold_duration_spin.setFont(QFont("Microsoft YaHei UI", 9))
        self.hold_duration_spin.setToolTip("按住鼠标按键的时长；执行速度会等比缩短实际按住时间")
        self._hold_duration_row = mouse_layout.rowCount()
        mouse_layout.addRow("长按时间:", self.hold_duration_spin)

        self.scroll_distance_spin = QSpinBox()
        self.scroll_distance_spin.setRange(-999999, 999999)
        self.scroll_distance_spin.setValue(0)
        self._scroll_distance_row = mouse_layout.rowCount()
        mouse_layout.addRow("滚轮距离:", self.scroll_distance_spin)
        layout.addWidget(self.mouse_group)

        self.advanced_group = QGroupBox("高级选项")
        advanced_layout = QFormLayout(self.advanced_group)
        self.relative_move_check = QCheckBox("相对移动")
        self.relative_move_check.setToolTip("勾选后移动距离为相对当前位置的偏移")
        self._relative_move_row = advanced_layout.rowCount()
        advanced_layout.addRow(self.relative_move_check)

        self.smooth_move_check = QCheckBox("平滑移动")
        self.smooth_move_check.setToolTip("勾选后鼠标移动将更加平滑自然")
        self._smooth_move_row = advanced_layout.rowCount()
        advanced_layout.addRow(self.smooth_move_check)

        self.move_speed_spin = QDoubleSpinBox()
        self.move_speed_spin.setRange(0.0, 10.0)
        self.move_speed_spin.setValue(0.0)
        self.move_speed_spin.setSingleStep(0.1)
        self.move_speed_spin.setSuffix(" 秒")
        self.move_speed_spin.setToolTip("鼠标移动到目标位置所需时间")
        self._move_speed_row = advanced_layout.rowCount()
        advanced_layout.addRow("移动时间:", self.move_speed_spin)

        modifier_layout = QHBoxLayout()
        self.ctrl_check = QCheckBox("Ctrl")
        self.shift_check = QCheckBox("Shift")
        self.alt_check = QCheckBox("Alt")
        modifier_layout.addWidget(self.ctrl_check)
        modifier_layout.addWidget(self.shift_check)
        modifier_layout.addWidget(self.alt_check)
        modifier_layout.addStretch()
        advanced_layout.addRow("修饰键:", modifier_layout)
        layout.addWidget(self.advanced_group)

        self.delay_group = QGroupBox("延迟设置")
        delay_layout = QFormLayout(self.delay_group)
        self.pre_delay_spin = QDoubleSpinBox()
        self.pre_delay_spin.setRange(0.0, 99999999.0)
        self.pre_delay_spin.setValue(1.0)
        self.pre_delay_spin.setSuffix(" 秒")
        delay_layout.addRow("操作前延迟:", self.pre_delay_spin)

        self.post_delay_spin = QDoubleSpinBox()
        self.post_delay_spin.setRange(0.0, 99999999.0)
        self.post_delay_spin.setValue(1.0)
        self.post_delay_spin.setSuffix(" 秒")
        delay_layout.addRow("操作后延迟:", self.post_delay_spin)
        layout.addWidget(self.delay_group)

        self.action_combo.currentTextChanged.connect(self.on_action_changed)
        self.on_action_changed()

    def on_action_changed(self):
        action = self.action_combo.currentText()
        is_scroll = "滚轮" in action
        is_move = "移动" in action or "拖拽" in action
        is_single_click = action.endswith("单击")
        is_long_press = action.endswith("长按")
        self.scroll_distance_spin.setEnabled(is_scroll)
        self.relative_move_check.setEnabled(is_move)
        self.smooth_move_check.setEnabled(is_move)
        self.move_speed_spin.setEnabled(is_move)
        self.click_count_spin.setEnabled(is_single_click)
        self.hold_duration_spin.setEnabled(is_long_press)
        self._set_form_row_hidden(self.mouse_layout, self._click_count_row, not is_single_click)
        self._set_form_row_hidden(self.mouse_layout, self._hold_duration_row, not is_long_press)
        self._set_form_row_hidden(self.mouse_layout, self._scroll_distance_row, not is_scroll)
        advanced_layout = self.advanced_group.layout()
        self._set_form_row_hidden(advanced_layout, self._relative_move_row, not is_move)
        self._set_form_row_hidden(advanced_layout, self._smooth_move_row, not is_move)
        self._set_form_row_hidden(advanced_layout, self._move_speed_row, not is_move)

    @staticmethod
    def _set_form_row_hidden(layout, row, hidden):
        """隐藏/显示 QFormLayout 的一整行（PyQt5 未暴露 setRowVisible，故直接处理行内控件）。"""
        for role in (QFormLayout.LabelRole, QFormLayout.FieldRole):
            item = layout.itemAt(row, role)
            if item is not None and item.widget() is not None:
                item.widget().setHidden(hidden)

    def get_step_data(self):
        action = self.action_combo.currentText()
        modifiers = []
        if self.ctrl_check.isChecked():
            modifiers.append("ctrl")
        if self.shift_check.isChecked():
            modifiers.append("shift")
        if self.alt_check.isChecked():
            modifiers.append("alt")
        return {
            "type": "mouse",
            "action": action,
            "click_count": self.click_count_spin.value(),
            "hold_duration": self.hold_duration_spin.value() if action.endswith("长按") else 0.0,
            "scroll_distance": self.scroll_distance_spin.value(),
            "relative_move": self.relative_move_check.isChecked(),
            "smooth_move": self.smooth_move_check.isChecked(),
            "move_speed": self.move_speed_spin.value(),
            "modifiers": modifiers,
            "pre_delay": self.pre_delay_spin.value(),
            "post_delay": self.post_delay_spin.value(),
            "description": self.generate_description(),
            "enabled": True,
        }

    def generate_description(self):
        action = self.action_combo.currentText()
        description = f"鼠标{action}"
        modifiers = []
        if self.ctrl_check.isChecked():
            modifiers.append("Ctrl")
        if self.shift_check.isChecked():
            modifiers.append("Shift")
        if self.alt_check.isChecked():
            modifiers.append("Alt")
        if modifiers:
            description += f" ({'+'.join(modifiers)})"
        if action.endswith("长按"):
            description += f" 按住{self.hold_duration_spin.value():.2f}秒"
        if action.endswith("单击") and self.click_count_spin.value() > 1:
            description += f" x{self.click_count_spin.value()}"
        if "滚轮" in action:
            description += f" ({self.scroll_distance_spin.value()})"
        return description

    def set_step_data(self, step_data):
        if step_data.get("type") != "mouse":
            return
        action = step_data.get("action", "左键单击")
        index = self.action_combo.findText(action)
        if index >= 0:
            self.action_combo.setCurrentIndex(index)
        self.click_count_spin.setValue(step_data.get("click_count", 1))
        self.scroll_distance_spin.setValue(step_data.get("scroll_distance", 120))
        self.relative_move_check.setChecked(step_data.get("relative_move", False))
        self.smooth_move_check.setChecked(step_data.get("smooth_move", False))
        self.move_speed_spin.setValue(step_data.get("move_speed", 1.0))
        modifiers = step_data.get("modifiers", [])
        self.ctrl_check.setChecked("ctrl" in modifiers)
        self.shift_check.setChecked("shift" in modifiers)
        self.alt_check.setChecked("alt" in modifiers)
        self.pre_delay_spin.setValue(step_data.get("pre_delay", 1.0))
        self.post_delay_spin.setValue(step_data.get("post_delay", 1.0))
        try:
            hold_duration = float(step_data.get("hold_duration", 1.0) or 1.0)
        except (TypeError, ValueError):
            hold_duration = 1.0
        self.hold_duration_spin.setValue(max(0.1, hold_duration))
        self.on_action_changed()

    def connect_theme_signals(self):
        try:
            from gui.theme_manager import safe_connect_theme
            safe_connect_theme(self, self.on_theme_changed, apply_immediately=True)
        except (ImportError, RuntimeError):
            pass

    def on_theme_changed(self, theme_name):
        self.update_mouse_group_style()

    def update_mouse_group_style(self):
        try:
            for group in (self.mouse_group, self.advanced_group, self.delay_group):
                group.setStyleSheet("")
        except ImportError:
            pass

