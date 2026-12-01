#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""步骤详情控制面板组件。"""

from PyQt5.QtWidgets import QApplication, QAbstractSpinBox, QWidget, QVBoxLayout, QHBoxLayout, QGroupBox, QComboBox, QLabel, QPushButton, QStackedWidget, QScrollArea, QFrame
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QFont

from gui.mouse_control import MouseControlWidget
from gui.keyboard_control import KeyboardControlWidget
from gui.text_control import TextControlWidget
from gui.screen_position import ScreenPositionWidget
from gui.increment_config import IncrementConfigWidget
from gui.button_styles import apply_button_style


class StepDetailPanel(QWidget):
    step_data_changed = pyqtSignal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_step_data = None
        self.init_ui()
        self.connect_theme_signals()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(10)

        self.header_card = QFrame()
        self.header_card.setObjectName("ToolbarCard")
        header_layout = QVBoxLayout(self.header_card)
        header_layout.setContentsMargins(14, 14, 14, 14)
        header_layout.setSpacing(10)
        title_row = QHBoxLayout()
        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        self.title_label = QLabel("步骤详情")
        self.title_label.setProperty("role", "sectionTitle")
        subtitle = QLabel("在右侧调整所选步骤的参数和高级选项")
        subtitle.setProperty("role", "sectionMeta")
        title_col.addWidget(self.title_label)
        title_col.addWidget(subtitle)
        title_row.addLayout(title_col)
        title_row.addStretch()
        self.apply_btn = QPushButton("应用更改")
        apply_button_style(self.apply_btn, 'apply', 'normal')
        self.apply_btn.setEnabled(False)
        self.apply_btn.clicked.connect(self.apply_changes)
        title_row.addWidget(self.apply_btn)
        header_layout.addLayout(title_row)

        type_row = QHBoxLayout()
        type_label = QLabel("操作类型")
        type_label.setProperty("role", "sectionMeta")
        self.operation_combo = QComboBox()
        self.operation_combo.addItems(["鼠标操作", "键盘操作", "文本操作"])
        self.operation_combo_widget = self.operation_combo
        self.operation_combo.currentTextChanged.connect(self.on_operation_type_changed)
        type_row.addWidget(type_label)
        type_row.addWidget(self.operation_combo)
        type_row.addStretch()
        header_layout.addLayout(type_row)
        layout.addWidget(self.header_card)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area_widget = self.scroll_area
        container = QWidget()
        container_layout = QVBoxLayout(container)
        container_layout.setContentsMargins(0, 0, 0, 0)
        container_layout.setSpacing(12)

        self.empty_label = QLabel("在左侧选择一个步骤后，这里会显示可编辑的详细设置。")
        self.empty_label.setAlignment(Qt.AlignCenter)
        self.empty_label.setWordWrap(True)
        self.empty_label_widget = self.empty_label
        container_layout.addWidget(self.empty_label)

        self.control_stack = QStackedWidget()
        self.control_stack.setVisible(False)

        mouse_widget = QWidget(); mouse_layout = QVBoxLayout(mouse_widget)
        mouse_layout.setContentsMargins(0, 0, 0, 0); mouse_layout.setSpacing(12)
        self.mouse_control = MouseControlWidget(); mouse_layout.addWidget(self.mouse_control)
        self.position_group = QGroupBox("位置")
        self.position_group_widget = self.position_group
        position_layout = QVBoxLayout(self.position_group)
        self.screen_position = ScreenPositionWidget(); position_layout.addWidget(self.screen_position)
        mouse_layout.addWidget(self.position_group)
        self.mouse_increment_config = IncrementConfigWidget(); mouse_layout.addWidget(self.mouse_increment_config)
        mouse_layout.addStretch(1)
        self.control_stack.addWidget(mouse_widget)

        keyboard_widget = QWidget(); keyboard_layout = QVBoxLayout(keyboard_widget)
        keyboard_layout.setContentsMargins(0, 0, 0, 0); keyboard_layout.setSpacing(12)
        self.keyboard_control = KeyboardControlWidget(); keyboard_layout.addWidget(self.keyboard_control)
        self.keyboard_increment_config = IncrementConfigWidget(); keyboard_layout.addWidget(self.keyboard_increment_config)
        keyboard_layout.addStretch(1)
        self.control_stack.addWidget(keyboard_widget)

        text_widget = QWidget(); text_layout = QVBoxLayout(text_widget)
        text_layout.setContentsMargins(0, 0, 0, 0); text_layout.setSpacing(12)
        self.text_control = TextControlWidget(); text_layout.addWidget(self.text_control)
        self.text_increment_config = IncrementConfigWidget(); text_layout.addWidget(self.text_increment_config)
        text_layout.addStretch(1)
        self.control_stack.addWidget(text_widget)

        container_layout.addWidget(self.control_stack)
        self.scroll_area.setWidget(container)
        layout.addWidget(self.scroll_area)
        self.connect_change_signals()
        self.show_empty_state()

    def connect_change_signals(self):
        if hasattr(self, 'mouse_control'):
            try:
                self.mouse_control.action_combo.currentTextChanged.connect(self.mouse_control.on_action_changed)
            except Exception:
                pass
            for control in [self.mouse_control.action_combo, self.mouse_control.click_count_spin, self.mouse_control.scroll_distance_spin, self.mouse_control.relative_move_check, self.mouse_control.smooth_move_check, self.mouse_control.move_speed_spin, self.mouse_control.hold_duration_spin, self.mouse_control.ctrl_check, self.mouse_control.shift_check, self.mouse_control.alt_check, self.mouse_control.pre_delay_spin, self.mouse_control.post_delay_spin]:
                control_changed = getattr(control, 'valueChanged', None) or getattr(control, 'toggled', None) or getattr(control, 'currentTextChanged', None)
                if control_changed:
                    control_changed.connect(self.on_control_changed)
        if hasattr(self, 'keyboard_control'):
            self.keyboard_control.key_interval_control.changed.connect(self.on_control_changed)
            if hasattr(self.keyboard_control, 'key_sequence_list'):
                self.keyboard_control.key_sequence_list.sequence_changed.connect(self.on_control_changed)
                self.keyboard_control.key_sequence_list.sequence_changed.connect(self.on_keyboard_sequence_changed)
            for attr in ['key_action_combo', 'text_edit', 'simulate_typing_check', 'auto_enter_check', 'text_interval_spin', 'key_interval_spin', 'hold_duration_spin', 'pre_delay_spin', 'post_delay_spin']:
                if hasattr(self.keyboard_control, attr):
                    control = getattr(self.keyboard_control, attr)
                    signal = getattr(control, 'valueChanged', None) or getattr(control, 'toggled', None) or getattr(control, 'currentTextChanged', None) or getattr(control, 'textChanged', None)
                    if signal:
                        signal.connect(self.on_control_changed)
        if hasattr(self, 'text_control'):
            self.text_control.data_changed.connect(self.on_control_changed)
            for attr in ['text_edit', 'simulate_typing_check', 'auto_enter_check', 'text_interval_spin', 'pre_delay_spin', 'post_delay_spin']:
                if hasattr(self.text_control, attr):
                    control = getattr(self.text_control, attr)
                    signal = getattr(control, 'valueChanged', None) or getattr(control, 'toggled', None) or getattr(control, 'textChanged', None)
                    if signal:
                        signal.connect(self.on_control_changed)
        for widget in [self.mouse_increment_config, self.keyboard_increment_config, self.text_increment_config]:
            widget.config_changed.connect(self.on_increment_config_changed)
        for control in [self.screen_position.x_spin, self.screen_position.y_spin]:
            control.valueChanged.connect(self.on_control_changed)
        if hasattr(self.screen_position, 'relative_mode_combo'):
            self.screen_position.relative_mode_combo.currentTextChanged.connect(self.on_control_changed)
        if hasattr(self.screen_position, 'offset_x_spin'):
            self.screen_position.offset_x_spin.valueChanged.connect(self.on_control_changed)
        if hasattr(self.screen_position, 'offset_y_spin'):
            self.screen_position.offset_y_spin.valueChanged.connect(self.on_control_changed)

    def on_control_changed(self):
        self.apply_btn.setEnabled(True)

    def has_unsaved_changes(self):
        """当前详情是否存在尚未通过“应用更改”写回步骤的修改。"""
        return self.current_step_data is not None and self.apply_btn.isEnabled()

    def apply_changes_from_shortcut(self):
        """Ctrl+S 入口：提交焦点中的数字编辑值，再复用现有应用流程。"""
        focused = QApplication.focusWidget()
        spin_box = focused
        while spin_box is not None and not isinstance(spin_box, QAbstractSpinBox):
            spin_box = spin_box.parentWidget()
        if isinstance(spin_box, QAbstractSpinBox):
            spin_box.interpretText()

        if not self.has_unsaved_changes():
            return False

        self.apply_changes()
        return True

    def on_increment_config_changed(self, config):
        if self.current_step_data is not None:
            self.current_step_data["increment_config"] = config
            self.apply_btn.setEnabled(True)

    def on_keyboard_sequence_changed(self):
        if self.current_step_data and self.current_step_data.get("type") == "keyboard":
            keyboard_data = self.keyboard_control.get_step_data()
            self.keyboard_increment_config.step_data = keyboard_data
            self.keyboard_increment_config.update_keyboard_config_ui()

    def _block_all_signals(self, block):
        groups = []
        if hasattr(self, 'mouse_control'):
            groups.extend([self.mouse_control.action_combo, self.mouse_control.click_count_spin, self.mouse_control.scroll_distance_spin, self.mouse_control.relative_move_check, self.mouse_control.smooth_move_check, self.mouse_control.move_speed_spin, self.mouse_control.hold_duration_spin, self.mouse_control.ctrl_check, self.mouse_control.shift_check, self.mouse_control.alt_check, self.mouse_control.pre_delay_spin, self.mouse_control.post_delay_spin])
        if hasattr(self, 'keyboard_control'):
            groups.append(self.keyboard_control.key_interval_control)
            for attr in ['key_sequence_list', 'key_action_combo', 'text_edit', 'simulate_typing_check', 'auto_enter_check', 'text_interval_spin', 'key_interval_spin', 'hold_duration_spin', 'pre_delay_spin', 'post_delay_spin']:
                if hasattr(self.keyboard_control, attr):
                    groups.append(getattr(self.keyboard_control, attr))
        if hasattr(self, 'text_control'):
            groups.append(self.text_control.text_interval_control)
            for attr in ['text_edit', 'simulate_typing_check', 'auto_enter_check', 'text_interval_spin', 'pre_delay_spin', 'post_delay_spin']:
                if hasattr(self.text_control, attr):
                    groups.append(getattr(self.text_control, attr))
        for attr in ['x_spin', 'y_spin', 'relative_mode_combo', 'offset_x_spin', 'offset_y_spin']:
            if hasattr(self.screen_position, attr):
                groups.append(getattr(self.screen_position, attr))
        for control in groups:
            if control:
                control.blockSignals(block)

    def show_empty_state(self):
        self.current_step_data = None
        self.operation_combo.setVisible(False)
        self.apply_btn.setVisible(False)
        self.control_stack.setVisible(False)
        self.empty_label.setVisible(True)

    def show_step_details(self, step_data):
        if not step_data:
            self.show_empty_state()
            return
        self.empty_label.setVisible(False)
        self.operation_combo.setVisible(True)
        self.apply_btn.setVisible(True)
        self.control_stack.setVisible(True)
        self.current_step_data = step_data.copy()
        self.operation_combo.blockSignals(True)
        if step_data.get("type", "mouse") == "mouse":
            self.operation_combo.setCurrentText("鼠标操作")
        elif step_data.get("type") == "keyboard":
            self.operation_combo.setCurrentText("键盘操作")
        else:
            self.operation_combo.setCurrentText("文本操作")
        self.operation_combo.blockSignals(False)
        self.on_operation_type_changed()
        self._block_all_signals(True)
        try:
            if step_data.get("type", "mouse") == "mouse":
                self.mouse_control.set_step_data(step_data)
                if "x" in step_data and "y" in step_data:
                    self.screen_position.set_position_data({"x": step_data.get("x", 0), "y": step_data.get("y", 0), "relative_mode": step_data.get("relative_mode", "绝对坐标"), "offset_x": step_data.get("offset_x", 0), "offset_y": step_data.get("offset_y", 0)})
                self.mouse_increment_config.set_step_data(step_data)
            elif step_data.get("type") == "keyboard":
                self.keyboard_control.set_step_data(step_data)
                self.keyboard_increment_config.set_step_data(step_data)
            else:
                self.text_control.set_step_data(step_data)
                self.text_increment_config.set_step_data(step_data)
        finally:
            self._block_all_signals(False)
            self.apply_btn.setEnabled(False)

    def on_operation_type_changed(self):
        if not self.current_step_data:
            return
        operation_type = self.operation_combo.currentText()
        if "鼠标" in operation_type:
            self.control_stack.setCurrentIndex(0)
            self.position_group.setVisible(True)
            self.current_step_data["type"] = "mouse"
            self.mouse_increment_config.set_step_data(self.current_step_data)
        elif "键盘" in operation_type:
            self.control_stack.setCurrentIndex(1)
            self.position_group.setVisible(False)
            self.current_step_data["type"] = "keyboard"
            self.current_step_data["subtype"] = "sequence"
            self.current_step_data["keys"] = []
            self.current_step_data["action_mode"] = "顺序按下"
            self.keyboard_control.clear_key_sequence()
            self.keyboard_increment_config.set_step_data(self.current_step_data)
        else:
            self.control_stack.setCurrentIndex(2)
            self.position_group.setVisible(False)
            self.current_step_data["type"] = "text"
            self.text_increment_config.set_step_data(self.current_step_data)
        self.apply_btn.setEnabled(True)

    def apply_changes(self):
        if not self.current_step_data:
            return
        operation_type = self.operation_combo.currentText()
        if "鼠标" in operation_type:
            new_step_data = self.mouse_control.get_step_data()
            new_step_data.update(self.screen_position.get_position_data())
            new_step_data["increment_config"] = self.mouse_increment_config.get_increment_config()
            action = new_step_data.get("action", "左键单击")
            hold_text = f" 按住{new_step_data.get('hold_duration', 0.0):.2f}秒" if action.endswith("长按") else ""
            relative_mode = new_step_data.get("relative_mode", "绝对坐标")
            if relative_mode and relative_mode != "绝对坐标":
                new_step_data["description"] = f"鼠标{action} {relative_mode}:({new_step_data.get('offset_x', 0):+d},{new_step_data.get('offset_y', 0):+d}){hold_text}"
            else:
                new_step_data["description"] = f"鼠标{action} 位置:({new_step_data.get('x', 0)},{new_step_data.get('y', 0)}){hold_text}"
        elif "键盘" in operation_type:
            new_step_data = self.keyboard_control.get_step_data()
            new_step_data["increment_config"] = self.keyboard_increment_config.get_increment_config()
        else:
            new_step_data = self.text_control.get_step_data()
            new_step_data["increment_config"] = self.text_increment_config.get_increment_config()
        new_step_data["enabled"] = self.current_step_data.get("enabled", True)
        self.current_step_data = new_step_data.copy()
        self.step_data_changed.emit(new_step_data)
        self.apply_btn.setEnabled(False)

    def get_current_step_data(self):
        return self.current_step_data

    def connect_theme_signals(self):
        try:
            from gui.theme_manager import safe_connect_theme
            safe_connect_theme(self, self.on_theme_changed, apply_immediately=True)
        except (ImportError, RuntimeError):
            pass

    def on_theme_changed(self, theme_name):
        try:
            from gui.theme_manager import theme_manager
            self.empty_label.setStyleSheet(f"padding: 48px 24px; border: 2px dashed {theme_manager.get_color('border')}; border-radius: 16px; color: {theme_manager.get_color('text_muted')}; background-color: {theme_manager.get_color('surface')};")
            self.operation_combo.setStyleSheet("")
            self.position_group.setStyleSheet("")
        except ImportError:
            pass
