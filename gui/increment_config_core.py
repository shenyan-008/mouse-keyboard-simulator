"""循环步进配置对话框核心"""
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QFrame, QCheckBox, QTabWidget)
from PyQt5.QtCore import pyqtSignal
from PyQt5.QtGui import QFont
from core.text_increment_engine import text_increment_engine

from gui.letter_selector import LetterSelector
from gui.increment_mouse_tab import MouseTabMixin
from gui.increment_keyboard_tab import KeyboardTabMixin
from gui.increment_text_tab import TextTabMixin


class IncrementConfigWidget(MouseTabMixin, KeyboardTabMixin, TextTabMixin, QWidget):
    """步进增量配置组件"""

    config_changed = pyqtSignal(dict)
    add_example_keys_requested = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.step_data = {}
        self.increment_config = {}
        self.init_ui()
        self.connect_theme_signals()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)
        self.enable_checkbox = QCheckBox("启用循环步进增量功能")
        self.enable_checkbox.setFont(QFont("Microsoft YaHei UI", 10, QFont.Bold))
        self.enable_checkbox_widget = self.enable_checkbox
        self.enable_checkbox.toggled.connect(self.on_enable_toggled)
        layout.addWidget(self.enable_checkbox)
        self.config_frame = QFrame()
        self.config_frame.setFrameStyle(QFrame.Box)
        self.config_frame.setLineWidth(1)
        self.config_frame_widget = self.config_frame
        self.config_frame.setObjectName("SubtleCard")
        config_layout = QVBoxLayout(self.config_frame)
        config_layout.setContentsMargins(12, 12, 12, 12)
        config_layout.setSpacing(12)
        self.tab_widget = QTabWidget()
        self.tab_widget_widget = self.tab_widget
        self.prompt_labels = []
        self.mouse_tab = self.create_mouse_config_tab(); self.tab_widget.addTab(self.mouse_tab, "鼠标步进")
        self.keyboard_tab = self.create_keyboard_config_tab(); self.tab_widget.addTab(self.keyboard_tab, "键盘步进")
        self.text_tab = self.create_text_config_tab(); self.tab_widget.addTab(self.text_tab, "文本步进")
        config_layout.addWidget(self.tab_widget)
        layout.addWidget(self.config_frame)
        self.config_frame.setEnabled(False)

    def on_enable_toggled(self, enabled):
        self.config_frame.setEnabled(enabled)
        self.on_config_changed()

    def on_config_changed(self):
        config = self.get_increment_config()
        self.config_changed.emit(config)

    def set_step_data(self, step_data):
        self.step_data = step_data.copy()
        self.increment_config = step_data.get("increment_config", {})
        self.update_ui_from_config()
        if step_data.get("type") == "keyboard":
            self.update_keyboard_config_ui()

    def update_ui_from_config(self):
        controls = [self.enable_checkbox, self.x_offset_spin, self.y_offset_spin]
        for attr in ('text_step_spin', 'text_min_spin', 'text_max_spin', 'text_sample_input'):
            if hasattr(self, attr):
                controls.append(getattr(self, attr))
        old_blocks = [ctrl.blockSignals(True) for ctrl in controls]
        try:
            enabled = self.increment_config.get("enabled", False)
            self.enable_checkbox.setChecked(enabled)
            self.config_frame.setEnabled(enabled)
            mouse_config = self.increment_config.get("mouse", {})
            self.x_offset_spin.setValue(mouse_config.get("x_offset", 0))
            self.y_offset_spin.setValue(mouse_config.get("y_offset", 0))
            text_config = self.increment_config.get("text", {})
            if hasattr(self, 'text_step_spin'):
                self.text_step_spin.setValue(text_config.get("step", 1))
            if hasattr(self, 'text_min_spin'):
                self.text_min_spin.setValue(text_config.get("range_min", 0))
            if hasattr(self, 'text_max_spin'):
                self.text_max_spin.setValue(text_config.get("range_max", 999))
            sample_text = text_config.get("sample_text", "")
            if hasattr(self, 'text_sample_input'):
                self.text_sample_input.setText(sample_text)
                if sample_text:
                    self.detect_text_type()
                elif hasattr(self, 'detection_result_label'):
                    self.detection_result_label.setText("检测结果: 请输入文本样本")
        finally:
            for ctrl, prev in zip(controls, old_blocks):
                ctrl.blockSignals(prev)

    def get_increment_config(self):
        if not self.enable_checkbox.isChecked():
            return {"enabled": False}
        config = {"enabled": True}
        config["mouse"] = {"x_offset": self.x_offset_spin.value(), "y_offset": self.y_offset_spin.value()}
        text_config = {"enabled": True, "step": self.text_step_spin.value(), "range_min": self.text_min_spin.value(), "range_max": self.text_max_spin.value()}
        if hasattr(self, 'text_sample_input'):
            sample_text = self.text_sample_input.text().strip()
            if sample_text:
                text_config["sample_text"] = sample_text
                try:
                    detection_result = text_increment_engine.detect_text_type(sample_text)
                    text_config["detected_type"] = detection_result.get("type", "unknown")
                    text_config["detection_info"] = detection_result
                except:
                    text_config["detected_type"] = "unknown"
        config["text"] = text_config
        keyboard_config = {}
        for widget in self.key_config_widgets:
            if hasattr(widget, 'key_index'):
                key_index = widget.key_index
                enable_cb = getattr(widget, 'enable_cb')
                type_combo = getattr(widget, 'type_combo')
                step_spin = getattr(widget, 'step_spin')
                min_spin = getattr(widget, 'min_spin')
                max_spin = getattr(widget, 'max_spin')
                type_map = {"数字步进": "number", "字母步进(大写)": "letter", "字母步进(小写)": "letter", "功能键步进": "function_key"}
                case_map = {"数字步进": "upper", "字母步进(大写)": "upper", "字母步进(小写)": "lower", "功能键步进": "upper"}
                if isinstance(min_spin, LetterSelector):
                    range_min = min_spin.value(); range_max = max_spin.value()
                else:
                    range_min = min_spin.value(); range_max = max_spin.value()
                repeat_enable_cb = getattr(widget, 'repeat_enable_cb')
                repeat_step_spin = getattr(widget, 'repeat_step_spin')
                hold_enable_cb = getattr(widget, 'hold_enable_cb')
                keyboard_config[f"key_{key_index}"] = {
                    "enabled": enable_cb.isChecked(),
                    "type": type_map.get(type_combo.currentText(), "number"),
                    "case": case_map.get(type_combo.currentText(), "upper"),
                    "step": step_spin.value(),
                    "range_min": range_min,
                    "range_max": range_max,
                    "repeat_enabled": repeat_enable_cb.isChecked(),
                    "repeat_step": repeat_step_spin.value(),
                    "hold_enabled": hold_enable_cb.isChecked()
                }
        config["keyboard"] = keyboard_config
        return config

    def register_prompt_label(self, label, kind):
        self.prompt_labels.append((label, kind))

    def is_enabled(self):
        return self.enable_checkbox.isChecked()

    def connect_theme_signals(self):
        try:
            from gui.theme_manager import safe_connect_theme
            safe_connect_theme(self, self.on_theme_changed, apply_immediately=True)
        except (ImportError, RuntimeError):
            pass

    def on_theme_changed(self, theme_name):
        self.update_enable_checkbox_style()
        self.update_config_frame_style()
        self.update_tab_widget_style()
        self.update_info_labels_style()

    def update_enable_checkbox_style(self):
        try:
            from gui.theme_manager import theme_manager
            self.enable_checkbox_widget.setStyleSheet(theme_manager.build_checkbox_panel_style())
        except ImportError:
            pass

    def update_config_frame_style(self):
        try:
            from gui.theme_manager import theme_manager
            self.config_frame_widget.setStyleSheet(theme_manager.build_frame_card_style())
        except ImportError:
            pass

    def update_tab_widget_style(self):
        try:
            from gui.theme_manager import theme_manager
            self.tab_widget_widget.setStyleSheet("")
        except ImportError:
            pass

    def update_info_labels_style(self):
        try:
            from gui.theme_manager import theme_manager
            if hasattr(self, 'mouse_info_label'):
                self.mouse_info_label.setStyleSheet(theme_manager.build_prompt_style('info'))
            if hasattr(self, 'keyboard_info_label'):
                self.keyboard_info_label.setStyleSheet(theme_manager.build_prompt_style('warning'))
            if hasattr(self, 'text_info_label'):
                self.text_info_label.setStyleSheet(theme_manager.build_prompt_style('info'))
            if hasattr(self, 'detection_result_label'):
                self.detection_result_label.setStyleSheet(theme_manager.build_prompt_style('result', compact=True))
            for label, kind in getattr(self, 'prompt_labels', []):
                if label is not None:
                    label.setStyleSheet(theme_manager.build_prompt_style(kind, compact=True))
        except ImportError:
            pass

    def apply_key_config_group_style(self, group):
        try:
            from gui.theme_manager import theme_manager
            group.setStyleSheet("")
        except ImportError:
            pass



