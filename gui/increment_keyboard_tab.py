"""键盘递增配置 tab mixin"""
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGroupBox,
    QSpinBox, QLabel, QComboBox, QFormLayout, QScrollArea,
    QPushButton, QCheckBox)
from PyQt5.QtCore import Qt

from gui.letter_selector import LetterSelector


class KeyboardTabMixin:
    """键盘按键配置 tab 的 UI 构建和逻辑。"""

    def create_keyboard_config_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.keyboard_content = QWidget()
        self.keyboard_layout = QVBoxLayout(self.keyboard_content)
        self.keyboard_layout.setContentsMargins(8, 8, 8, 8)
        self.keyboard_layout.setSpacing(8)
        self.keyboard_info_label = QLabel("""
        <b>键盘步进说明：</b><br>
        • 数字步进：0→1→2... (区间限制为0-9，支持负步长)<br>
        • 字母步进：A→B→C... (区间限制为A-Z，支持负步长)<br>
        • 功能键步进：F1→F2→F3... (区间限制为F1-F12)<br>
        • 每个按键可以独立配置步进参数
        """)
        self.keyboard_info_label.setWordWrap(True)
        self.keyboard_layout.addWidget(self.keyboard_info_label)
        self.key_config_widgets = []
        scroll.setWidget(self.keyboard_content)
        layout.addWidget(scroll)
        return widget

    def update_keyboard_config_ui(self):
        for widget in self.key_config_widgets:
            widget.deleteLater()
        self.key_config_widgets.clear()
        for i in reversed(range(self.keyboard_layout.count())):
            item = self.keyboard_layout.itemAt(i)
            if item.spacerItem():
                self.keyboard_layout.removeItem(item)

        step_type = self.step_data.get("type", "")
        subtype = self.step_data.get("subtype", "")
        print(f"更新键盘配置界面: type={step_type}, subtype={subtype}")

        if step_type == "keyboard":
            if subtype == "sequence":
                keys = self.step_data.get("keys", [])
                keyboard_config = self.increment_config.get("keyboard", {})
                print(f"找到按键序列: {keys}")
                if keys:
                    for i, key in enumerate(keys):
                        key_config = keyboard_config.get(f"key_{i}", {})
                        key_widget = self.create_key_config_widget(i, key, key_config)
                        self.keyboard_layout.addWidget(key_widget)
                        self.key_config_widgets.append(key_widget)
                        print(f"添加按键配置组件: [{i}] {key}")
                else:
                    guide_widget = QWidget()
                    guide_layout = QVBoxLayout(guide_widget)
                    guide_layout.setContentsMargins(0, 0, 0, 0)
                    guide_layout.setSpacing(12)
                    no_keys_label = QLabel("""
                    <b>键盘步进配置指南：</b><br><br>
                    <b>方法1：手动添加</b><br>
                    • 在上方的"键盘控制面板"中点击"添加按键"<br>
                    • 添加您需要的按键，如：Ctrl、1、A、F1等<br>
                    • 点击"应用更改"按钮保存设置<br><br>
                    <b>方法2：快速添加示例</b><br>
                    • 点击下方的快速添加按钮，自动添加示例按键<br>
                    • 然后就可以直接配置步进参数了<br><br>
                    <b>示例效果：</b><br>
                    • Ctrl+1 → Ctrl+2 → Ctrl+3 (数字递增)<br>
                    • F1 → F2 → F3 (功能键递增)<br>
                    • Ctrl+A → Ctrl+B → Ctrl+C (字母递增)
                    """)
                    self.register_prompt_label(no_keys_label, "info")
                    no_keys_label.setWordWrap(True)
                    guide_layout.addWidget(no_keys_label)
                    button_widget = QWidget()
                    button_layout = QHBoxLayout(button_widget)
                    button_layout.setContentsMargins(16, 8, 16, 8)
                    add_ctrl_num_btn = QPushButton("添加 Ctrl+1（数字递增）")
                    add_ctrl_num_btn.setStyleSheet("background-color: #28a745; color: white; border: none; padding: 10px 16px; border-radius: 6px; font-weight: bold; font-size: 9pt;")
                    add_ctrl_num_btn.clicked.connect(lambda: self.add_example_keys("ctrl_number"))
                    button_layout.addWidget(add_ctrl_num_btn)
                    add_f_key_btn = QPushButton("添加 F1（功能键递增）")
                    add_f_key_btn.setStyleSheet("background-color: #007bff; color: white; border: none; padding: 10px 16px; border-radius: 6px; font-weight: bold; font-size: 9pt;")
                    add_f_key_btn.clicked.connect(lambda: self.add_example_keys("function_key"))
                    button_layout.addWidget(add_f_key_btn)
                    add_letter_btn = QPushButton("添加 Ctrl+A（字母递增）")
                    add_letter_btn.setStyleSheet("background-color: #6f42c1; color: white; border: none; padding: 10px 16px; border-radius: 6px; font-weight: bold; font-size: 9pt;")
                    add_letter_btn.clicked.connect(lambda: self.add_example_keys("ctrl_letter"))
                    button_layout.addWidget(add_letter_btn)
                    guide_layout.addWidget(button_widget)
                    self.keyboard_layout.addWidget(guide_widget)
                    self.key_config_widgets.append(guide_widget)
            else:
                not_sequence_label = QLabel("键盘步进功能仅支持按键序列操作（组合键、顺序按键等）。")
                not_sequence_label.setStyleSheet("background-color: #d1ecf1; border: 1px solid #bee5eb; border-radius: 6px; padding: 12px; color: #0c5460; font-size: 9pt;")
                not_sequence_label.setWordWrap(True)
                self.keyboard_layout.addWidget(not_sequence_label)
                self.key_config_widgets.append(not_sequence_label)

        self.keyboard_layout.addStretch()

    def create_key_config_widget(self, key_index, key_value, key_config):
        group = QGroupBox(f"按键 [{key_index + 1}]: {key_value}")
        self.apply_key_config_group_style(group)
        layout = QFormLayout(group)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)
        enable_cb = QCheckBox("启用此按键的步进")
        enable_cb.setChecked(key_config.get("enabled", False))
        enable_cb.toggled.connect(lambda: self.on_key_config_changed(key_index))
        layout.addRow(enable_cb)
        type_combo = QComboBox()
        type_combo.addItems(["数字步进", "字母步进(大写)", "字母步进(小写)", "功能键步进"])
        current_type = key_config.get("type", "number")
        current_case = key_config.get("case", "upper")
        if current_type == "number":
            type_combo.setCurrentText("数字步进")
        elif current_type == "letter":
            type_combo.setCurrentText("字母步进(小写)" if current_case == "lower" else "字母步进(大写)")
        elif current_type == "function_key":
            type_combo.setCurrentText("功能键步进")
        step_spin = QSpinBox()
        step_spin.setRange(-100, 100)
        step_spin.setValue(key_config.get("step", 1))
        step_spin.valueChanged.connect(lambda: self.on_key_config_changed(key_index))
        layout.addRow("步长:", step_spin)
        repeat_layout = QVBoxLayout()
        repeat_enable_cb = QCheckBox("启用重复功能")
        repeat_enable_cb.setChecked(key_config.get("repeat_enabled", False))
        repeat_enable_cb.toggled.connect(lambda: self.on_key_config_changed(key_index))
        repeat_layout.addWidget(repeat_enable_cb)
        repeat_step_layout = QHBoxLayout()
        repeat_step_label = QLabel("重复步长:")
        repeat_step_spin = QSpinBox()
        repeat_step_spin.setRange(1, 100)
        repeat_step_spin.setValue(key_config.get("repeat_step", 1))
        repeat_step_spin.valueChanged.connect(lambda: self.on_key_config_changed(key_index))
        repeat_step_layout.addWidget(repeat_step_label)
        repeat_step_layout.addWidget(repeat_step_spin)
        repeat_step_layout.addStretch()
        repeat_layout.addLayout(repeat_step_layout)
        repeat_info = QLabel("重复功能说明：\n• 重复步长=1时：第1次循环按1下，第2次循环按2下，第3次循环按3下...\n• 重复步长=2时：第1次循环按1下，第2次循环按3下，第3次循环按5下...")
        repeat_info.setStyleSheet("background-color: #f8f9fa; border: 1px solid #dee2e6; border-radius: 4px; padding: 8px; color: #495057; font-size: 8pt; margin-top: 4px;")
        repeat_info.setWordWrap(True)
        repeat_layout.addWidget(repeat_info)
        layout.addRow("重复配置:", repeat_layout)
        hold_layout = QVBoxLayout()
        hold_enable_cb = QCheckBox("长按此按键")
        hold_enable_cb.setChecked(key_config.get("hold_enabled", True))
        hold_enable_cb.toggled.connect(lambda: self.on_key_config_changed(key_index))
        hold_layout.addWidget(hold_enable_cb)
        hold_info = QLabel("长按功能说明：\n• 勾选：按键保持按住状态直到组合键执行完毕（默认行为）\n• 不勾选：按键按下后立即释放，然后执行下一个按键")
        hold_info.setStyleSheet("background-color: #e8f5e8; border: 1px solid #c3e6c3; border-radius: 4px; padding: 8px; color: #2d5a2d; font-size: 8pt; margin-top: 4px;")
        hold_info.setWordWrap(True)
        hold_layout.addWidget(hold_info)
        layout.addRow("长按配置:", hold_layout)
        if current_type == "letter":
            min_spin = LetterSelector()
            max_spin = LetterSelector()
            if current_case == "lower":
                min_spin.setValue(key_config.get("range_min", 97))
                max_spin.setValue(key_config.get("range_max", 122))
            else:
                min_spin.setValue(key_config.get("range_min", 65))
                max_spin.setValue(key_config.get("range_max", 90))
        else:
            min_spin = QSpinBox()
            max_spin = QSpinBox()
            min_spin.setRange(-9999, 9999)
            max_spin.setRange(-9999, 9999)
            if current_type == "function_key":
                min_spin.setRange(1, 12); max_spin.setRange(1, 12)
                min_spin.setValue(key_config.get("range_min", 1)); max_spin.setValue(key_config.get("range_max", 12))
            else:
                min_spin.setRange(0, 9); max_spin.setRange(0, 9)
                min_spin.setValue(key_config.get("range_min", 0)); max_spin.setValue(key_config.get("range_max", 9))
        if current_type == "letter":
            min_spin.currentTextChanged.connect(lambda: self.on_key_config_changed(key_index))
            max_spin.currentTextChanged.connect(lambda: self.on_key_config_changed(key_index))
        else:
            min_spin.valueChanged.connect(lambda: self.on_key_config_changed(key_index))
            max_spin.valueChanged.connect(lambda: self.on_key_config_changed(key_index))
        range_label = QLabel()
        self.update_range_label(current_type, range_label, min_spin, max_spin)
        range_layout = QHBoxLayout()
        range_layout.addWidget(range_label)
        range_layout.addWidget(min_spin)
        range_layout.addWidget(QLabel("到"))
        range_layout.addWidget(max_spin)
        range_layout.addStretch()
        layout.addRow("区间:", range_layout)
        type_combo.currentTextChanged.connect(lambda: self.on_type_changed(key_index, type_combo, min_spin, max_spin))
        layout.addRow("步进类型:", type_combo)
        setattr(group, 'enable_cb', enable_cb)
        setattr(group, 'type_combo', type_combo)
        setattr(group, 'step_spin', step_spin)
        setattr(group, 'min_spin', min_spin)
        setattr(group, 'max_spin', max_spin)
        setattr(group, 'repeat_enable_cb', repeat_enable_cb)
        setattr(group, 'repeat_step_spin', repeat_step_spin)
        setattr(group, 'hold_enable_cb', hold_enable_cb)
        setattr(group, 'key_index', key_index)
        return group

    def on_key_config_changed(self, key_index):
        self.on_config_changed()

    def on_type_changed(self, key_index, type_combo, min_spin, max_spin):
        step_type = type_combo.currentText()
        parent_widget = min_spin.parent()
        layout = None
        for i in range(parent_widget.layout().count()):
            item = parent_widget.layout().itemAt(i)
            if item and item.layout():
                for j in range(item.layout().count()):
                    widget_item = item.layout().itemAt(j)
                    if widget_item and widget_item.widget() == min_spin:
                        layout = item.layout()
                        break
                if layout:
                    break
        if layout:
            layout.removeWidget(min_spin); layout.removeWidget(max_spin)
            min_spin.deleteLater(); max_spin.deleteLater()
            if step_type == "字母步进(大写)":
                new_min_spin = LetterSelector("upper"); new_max_spin = LetterSelector("upper")
                new_min_spin.setValue(65); new_max_spin.setValue(90)
                new_min_spin.currentTextChanged.connect(lambda: self.on_key_config_changed(key_index))
                new_max_spin.currentTextChanged.connect(lambda: self.on_key_config_changed(key_index))
            elif step_type == "字母步进(小写)":
                new_min_spin = LetterSelector("lower"); new_max_spin = LetterSelector("lower")
                new_min_spin.setValue(97); new_max_spin.setValue(122)
                new_min_spin.currentTextChanged.connect(lambda: self.on_key_config_changed(key_index))
                new_max_spin.currentTextChanged.connect(lambda: self.on_key_config_changed(key_index))
            else:
                new_min_spin = QSpinBox(); new_max_spin = QSpinBox()
                new_min_spin.setRange(-9999, 9999); new_max_spin.setRange(-9999, 9999)
                if step_type == "功能键步进":
                    new_min_spin.setRange(1, 12); new_max_spin.setRange(1, 12)
                    new_min_spin.setValue(1); new_max_spin.setValue(12)
                elif step_type == "数字步进":
                    new_min_spin.setRange(0, 9); new_max_spin.setRange(0, 9)
                    new_min_spin.setValue(0); new_max_spin.setValue(9)
                new_min_spin.valueChanged.connect(lambda: self.on_key_config_changed(key_index))
                new_max_spin.valueChanged.connect(lambda: self.on_key_config_changed(key_index))
            to_label_index = -1
            for i in range(layout.count()):
                item = layout.itemAt(i)
                if item and item.widget() and isinstance(item.widget(), QLabel) and item.widget().text() == "到":
                    to_label_index = i; break
            if to_label_index > 0:
                layout.insertWidget(to_label_index, new_min_spin)
                layout.insertWidget(to_label_index + 2, new_max_spin)
            else:
                layout.addWidget(new_min_spin); layout.addWidget(new_max_spin)
            group = parent_widget
            setattr(group, 'min_spin', new_min_spin)
            setattr(group, 'max_spin', new_max_spin)
        self.on_key_config_changed(key_index)

    def update_range_label(self, step_type, range_label, min_spin, max_spin):
        if step_type == "letter":
            min_char = chr(min_spin.value()) if 65 <= min_spin.value() <= 90 else "A"
            max_char = chr(max_spin.value()) if 65 <= max_spin.value() <= 90 else "Z"
            range_label.setText(f"字母({min_char}-{max_char}):")
        elif step_type == "function_key":
            range_label.setText(f"功能键(F{min_spin.value()}-F{max_spin.value()}):")
        else:
            range_label.setText("数字:")

    def add_example_keys(self, example_type):
        print(f"用户请求添加示例按键: {example_type}")
        if example_type == "ctrl_number":
            keys = ["Ctrl", "1"]
            keyboard_config = {
                "key_0": {"enabled": False, "type": "letter", "step": 1, "range_min": 65, "range_max": 90, "repeat_enabled": False, "repeat_step": 1, "hold_enabled": True},
                "key_1": {"enabled": True, "type": "number", "step": 1, "range_min": 0, "range_max": 9, "repeat_enabled": False, "repeat_step": 1, "hold_enabled": True}
            }
        elif example_type == "function_key":
            keys = ["F1"]
            keyboard_config = {
                "key_0": {"enabled": True, "type": "function_key", "step": 1, "range_min": 1, "range_max": 12, "repeat_enabled": False, "repeat_step": 1, "hold_enabled": True}
            }
        elif example_type == "ctrl_letter":
            keys = ["Ctrl", "A"]
            keyboard_config = {
                "key_0": {"enabled": False, "type": "letter", "step": 1, "range_min": 65, "range_max": 90, "repeat_enabled": False, "repeat_step": 1, "hold_enabled": True},
                "key_1": {"enabled": True, "type": "letter", "step": 1, "range_min": 65, "range_max": 90, "repeat_enabled": False, "repeat_step": 1, "hold_enabled": True}
            }
        else:
            return
        self.step_data["keys"] = keys
        self.step_data["action_mode"] = "同时按下"
        self.increment_config["enabled"] = True
        self.increment_config["keyboard"] = keyboard_config
        self.enable_checkbox.setChecked(True)
        self.config_frame.setEnabled(True)
        self.update_keyboard_config_ui()
        self.config_changed.emit(self.get_increment_config())
        print(f"示例按键已添加: {keys}")
        print("步进配置界面应该已更新显示具体的按键配置选项")

