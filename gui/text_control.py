#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文本控制GUI组件
专门用于文本输入操作
"""

from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGroupBox, 
                           QSpinBox, QDoubleSpinBox, QLabel, 
                           QFormLayout, QCheckBox, QTextEdit, QPushButton,
                           QComboBox, QLineEdit, QSlider)
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QFont
from core.text_increment_engine import text_increment_engine
from core.random_text_engine import random_text_engine, RandomTextType
from gui.interval_control import IntervalControl

class TextControlWidget(QWidget):
    """文本控制组件"""
    
    # 信号：当数据发生变化时发出
    data_changed = pyqtSignal()
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()
        
        # 连接主题变化信号
        self.connect_theme_signals()
    
    def init_ui(self):
        """初始化用户界面"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(12)
        
        # 文本输入区域
        self.create_text_input_group(layout)
        
        # 随机输入设置
        self.create_random_input_group(layout)
        
        # 输入设置
        self.create_input_settings_group(layout)
        
        # 延迟设置
        self.create_delay_settings_group(layout)
        
        layout.addStretch()
    
    def create_text_input_group(self, parent_layout):
        """创建文本输入组"""
        self.text_input_group = QGroupBox("文本内容")
        self.text_input_group.setFont(QFont("Microsoft YaHei UI", 10, QFont.Bold))
        # 样式将根据主题动态设置
        layout = QVBoxLayout(self.text_input_group)
        layout.setContentsMargins(12, 15, 12, 12)
        layout.setSpacing(8)
        
        # 文本输入框
        self.text_edit = QTextEdit()
        self.text_edit.setPlaceholderText("请输入要发送的文本内容...")
        self.text_edit.setFont(QFont("Microsoft YaHei UI", 10))
        self.text_edit.setMinimumHeight(120)
        self.text_edit.setMaximumHeight(200)
        
        # 样式将根据主题动态设置
        
        layout.addWidget(self.text_edit)
        
        # 文本统计和智能检测信息
        stats_layout = QVBoxLayout()
        
        self.text_stats_label = QLabel("字符数: 0")
        self.text_stats_label.setFont(QFont("Microsoft YaHei UI", 9))
        self.text_stats_label.setStyleSheet("color: #7f8c8d; padding: 4px;")
        stats_layout.addWidget(self.text_stats_label)
        
        # 智能检测结果显示
        self.detection_label = QLabel("文本类型: 未检测")
        self.detection_label.setFont(QFont("Microsoft YaHei UI", 9))
        self.detection_label.setStyleSheet("color: #27ae60; padding: 4px; font-weight: bold;")
        stats_layout.addWidget(self.detection_label)
        
        # 步进预览按钮
        preview_layout = QHBoxLayout()
        self.preview_button = QPushButton("预览步进效果")
        self.preview_button.setFont(QFont("Microsoft YaHei UI", 9))
        # 使用通用按钮样式
        from gui.button_styles import apply_button_style
        apply_button_style(self.preview_button, 'preview', 'normal')
        self.preview_button.clicked.connect(self.show_increment_preview)
        preview_layout.addWidget(self.preview_button)
        preview_layout.addStretch()
        
        stats_layout.addLayout(preview_layout)
        layout.addLayout(stats_layout)
        
        # 连接文本变化事件
        self.text_edit.textChanged.connect(self.update_text_stats)
        
        parent_layout.addWidget(self.text_input_group)
    
    def create_random_input_group(self, parent_layout):
        """创建随机输入组"""
        self.random_input_group = QGroupBox("随机输入设置")
        self.random_input_group.setFont(QFont("Microsoft YaHei UI", 10, QFont.Bold))
        layout = QVBoxLayout(self.random_input_group)
        layout.setContentsMargins(12, 15, 12, 12)
        layout.setSpacing(10)
        
        # 启用随机输入
        self.enable_random_check = QCheckBox("启用随机文本生成")
        self.enable_random_check.setToolTip("启用后将生成随机文本而不是使用固定文本")
        self.enable_random_check.setChecked(False)
        self.enable_random_check.toggled.connect(self.on_random_enabled_changed)
        layout.addWidget(self.enable_random_check)
        
        # 随机文本类型选择
        type_layout = QHBoxLayout()
        type_layout.addWidget(QLabel("文本类型:"))
        
        self.random_type_combo = QComboBox()
        self.random_type_combo.setFont(QFont("Microsoft YaHei UI", 9))
        self.populate_random_types()
        self.random_type_combo.currentTextChanged.connect(self.on_random_type_changed)
        type_layout.addWidget(self.random_type_combo)
        type_layout.addStretch()
        layout.addLayout(type_layout)
        
        # 文本长度设置
        length_layout = QHBoxLayout()
        self.length_label = QLabel("文本长度:")
        length_layout.addWidget(self.length_label)
        
        self.text_length_spin = QSpinBox()
        self.text_length_spin.setRange(1, 1000)
        self.text_length_spin.setValue(10)
        self.text_length_spin.setSuffix(" 字符")
        self.text_length_spin.setToolTip("生成文本的长度（对于人名类型表示人名个数）")
        self.text_length_spin.valueChanged.connect(self.on_text_length_changed)
        length_layout.addWidget(self.text_length_spin)
        length_layout.addStretch()
        layout.addLayout(length_layout)
        
        # 高级设置（默认隐藏）
        self.advanced_settings_group = QGroupBox("高级选项")
        self.advanced_settings_group.setFont(QFont("Microsoft YaHei UI", 9, QFont.Bold))
        self.advanced_settings_group.setVisible(False)
        advanced_layout = QVBoxLayout(self.advanced_settings_group)
        advanced_layout.setContentsMargins(8, 8, 8, 8)
        advanced_layout.setSpacing(8)
        
        # 数字范围设置
        self.number_range_widget = QWidget()
        self.number_range_layout = QHBoxLayout(self.number_range_widget)
        self.number_range_layout.addWidget(QLabel("数字范围:"))
        self.number_min_spin = QSpinBox()
        self.number_min_spin.setRange(0, 999)
        self.number_min_spin.setValue(0)
        self.number_range_layout.addWidget(self.number_min_spin)
        self.number_range_layout.addWidget(QLabel("到"))
        self.number_max_spin = QSpinBox()
        self.number_max_spin.setRange(0, 999)
        self.number_max_spin.setValue(9)
        self.number_range_layout.addWidget(self.number_max_spin)
        self.number_range_layout.addStretch()
        advanced_layout.addWidget(self.number_range_widget)
        
        # 字母设置
        self.letter_settings_widget = QWidget()
        self.letter_settings_layout = QHBoxLayout(self.letter_settings_widget)
        self.use_uppercase_check = QCheckBox("大写字母")
        self.use_uppercase_check.setChecked(True)
        self.use_lowercase_check = QCheckBox("小写字母")
        self.use_lowercase_check.setChecked(True)
        self.letter_settings_layout.addWidget(self.use_uppercase_check)
        self.letter_settings_layout.addWidget(self.use_lowercase_check)
        self.letter_settings_layout.addStretch()
        advanced_layout.addWidget(self.letter_settings_widget)
        
        # 混合字符设置
        self.mixed_settings_widget = QWidget()
        self.mixed_settings_layout = QHBoxLayout(self.mixed_settings_widget)
        self.mixed_settings_layout.addWidget(QLabel("字母占比:"))
        self.letter_ratio_slider = QSlider(Qt.Horizontal)
        self.letter_ratio_slider.setRange(0, 100)
        self.letter_ratio_slider.setValue(70)
        self.letter_ratio_slider.setToolTip("字母在混合字符中的占比")
        self.letter_ratio_label = QLabel("70%")
        self.letter_ratio_slider.valueChanged.connect(
            lambda v: self.letter_ratio_label.setText(f"{v}%")
        )
        self.mixed_settings_layout.addWidget(self.letter_ratio_slider)
        self.mixed_settings_layout.addWidget(self.letter_ratio_label)
        advanced_layout.addWidget(self.mixed_settings_widget)
        
        # 自定义字符集
        self.custom_charset_widget = QWidget()
        self.custom_charset_layout = QHBoxLayout(self.custom_charset_widget)
        self.custom_charset_layout.addWidget(QLabel("自定义字符:"))
        self.custom_charset_edit = QLineEdit()
        self.custom_charset_edit.setPlaceholderText("输入自定义字符集，如：abc123!@#")
        self.custom_charset_edit.setToolTip("自定义字符集，用于生成随机文本")
        self.custom_charset_layout.addWidget(self.custom_charset_edit)
        advanced_layout.addWidget(self.custom_charset_widget)
        
        layout.addWidget(self.advanced_settings_group)
        
        # 控制按钮
        button_layout = QHBoxLayout()
        
        self.advanced_toggle_btn = QPushButton("高级选项")
        self.advanced_toggle_btn.setFont(QFont("Microsoft YaHei UI", 9))
        from gui.button_styles import apply_button_style
        apply_button_style(self.advanced_toggle_btn, 'secondary', 'small')
        self.advanced_toggle_btn.clicked.connect(self.toggle_advanced_settings)
        button_layout.addWidget(self.advanced_toggle_btn)
        
        self.preview_random_btn = QPushButton("预览随机文本")
        self.preview_random_btn.setFont(QFont("Microsoft YaHei UI", 9))
        apply_button_style(self.preview_random_btn, 'preview', 'small')
        self.preview_random_btn.clicked.connect(self.preview_random_text)
        button_layout.addWidget(self.preview_random_btn)
        
        self.generate_random_btn = QPushButton("生成随机文本")
        self.generate_random_btn.setFont(QFont("Microsoft YaHei UI", 9))
        apply_button_style(self.generate_random_btn, 'add', 'small')
        self.generate_random_btn.clicked.connect(self.generate_random_text)
        button_layout.addWidget(self.generate_random_btn)
        
        layout.addLayout(button_layout)
        
        parent_layout.addWidget(self.random_input_group)
    
    def create_input_settings_group(self, parent_layout):
        """创建输入设置组"""
        self.input_settings_group = QGroupBox("输入设置")
        self.input_settings_group.setFont(QFont("Microsoft YaHei UI", 10, QFont.Bold))
        # 样式将根据主题动态设置
        layout = QFormLayout(self.input_settings_group)
        layout.setContentsMargins(12, 15, 12, 12)
        layout.setSpacing(10)
        
        # 模拟打字效果
        self.simulate_typing_check = QCheckBox("启用模拟打字效果")
        self.simulate_typing_check.setToolTip("逐字符输入，模拟真实打字")
        self.simulate_typing_check.setChecked(True)  # 默认启用
        layout.addRow(self.simulate_typing_check)
        
        # 字符间隔
        self.text_interval_spin = QDoubleSpinBox()
        self.text_interval_spin.setRange(0.0, 10.0)
        self.text_interval_spin.setSingleStep(0.01)
        self.text_interval_spin.setValue(0.1)  # 默认设置为0.1秒
        self.text_interval_spin.setSuffix(" 秒")
        self.text_interval_spin.setToolTip("每个字符之间的间隔时间")
        self.text_interval_control = IntervalControl(self.text_interval_spin)
        self.text_interval_control.setToolTip("启用模拟打字时，每个字符输入后等待一次。")
        self.text_interval_control.changed.connect(self.data_changed.emit)
        self.simulate_typing_check.toggled.connect(self.text_interval_control.setEnabled)
        layout.addRow("字符间隔:", self.text_interval_control)
        
        # 自动回车
        self.auto_enter_check = QCheckBox("输入完成后自动按回车")
        self.auto_enter_check.setToolTip("文本输入完成后自动按下回车键")
        self.auto_enter_check.setChecked(True)  # 默认启用
        layout.addRow(self.auto_enter_check)
        
        parent_layout.addWidget(self.input_settings_group)
    
    def create_delay_settings_group(self, parent_layout):
        """创建延迟设置组"""
        self.delay_settings_group = QGroupBox("延迟设置")
        self.delay_settings_group.setFont(QFont("Microsoft YaHei UI", 10, QFont.Bold))
        # 样式将根据主题动态设置
        layout = QFormLayout(self.delay_settings_group)
        layout.setContentsMargins(12, 15, 12, 12)
        layout.setSpacing(10)
        
        # 执行前延迟
        self.pre_delay_spin = QDoubleSpinBox()
        self.pre_delay_spin.setRange(0.0, 60.0)
        self.pre_delay_spin.setSingleStep(0.1)
        self.pre_delay_spin.setValue(1.0)  # 默认设置为1秒
        self.pre_delay_spin.setSuffix(" 秒")
        self.pre_delay_spin.setToolTip("执行文本输入前的等待时间")
        layout.addRow("执行前延迟:", self.pre_delay_spin)
        
        # 执行后延迟
        self.post_delay_spin = QDoubleSpinBox()
        self.post_delay_spin.setRange(0.0, 60.0)
        self.post_delay_spin.setSingleStep(0.1)
        self.post_delay_spin.setValue(1.0)  # 默认设置为1秒
        self.post_delay_spin.setSuffix(" 秒")
        self.post_delay_spin.setToolTip("执行文本输入后的等待时间")
        layout.addRow("执行后延迟:", self.post_delay_spin)
        
        parent_layout.addWidget(self.delay_settings_group)
    
    def update_text_stats(self):
        """更新文本统计信息和智能检测"""
        text = self.text_edit.toPlainText()
        char_count = len(text)
        line_count = text.count('\n') + 1 if text else 0
        
        # 更新统计信息
        if char_count == 0:
            stats_text = "字符数: 0"
        else:
            stats_text = f"字符数: {char_count}"
            if line_count > 1:
                stats_text += f" | 行数: {line_count}"
        
        self.text_stats_label.setText(stats_text)
        
        # 智能检测文本类型
        self.update_detection_info(text)
    
    def update_detection_info(self, text):
        """更新智能检测信息"""
        if not text.strip():
            self.detection_label.setText("文本类型: 未检测")
            return
            
        # 只检测第一行的第一个单词/项目
        first_line = text.split('\n')[0].strip()
        if not first_line:
            self.detection_label.setText("文本类型: 空文本")
            return
            
        # 检测第一个可能的步进项目
        detection_result = text_increment_engine.detect_text_type(first_line)
        text_type = detection_result.get("type", "unknown")
        
        if text_type == "number":
            width = detection_result.get("width", 1)
            value = detection_result.get("value", 0)
            self.detection_label.setText(f"文本类型: 数字 (值: {value}, 宽度: {width}位)")
            self.detection_label.setStyleSheet("color: #e74c3c; padding: 4px; font-weight: bold;")
        elif text_type == "letter_combo":
            length = detection_result.get("length", 1)
            self.detection_label.setText(f"文本类型: 字母组合 (长度: {length}位)")
            self.detection_label.setStyleSheet("color: #9b59b6; padding: 4px; font-weight: bold;")
        elif text_type == "single_letter":
            letter = detection_result.get("letter", "")
            case = "大写" if detection_result.get("is_upper", False) else "小写"
            self.detection_label.setText(f"文本类型: 单字母 ({letter}, {case})")
            self.detection_label.setStyleSheet("color: #f39c12; padding: 4px; font-weight: bold;")
        elif text_type == "mixed":
            letter_part = detection_result.get("letter_part", "")
            number_part = detection_result.get("number_part", "")
            self.detection_label.setText(f"文本类型: 混合 ({letter_part}+{number_part})")
            self.detection_label.setStyleSheet("color: #1abc9c; padding: 4px; font-weight: bold;")
        else:
            self.detection_label.setText("文本类型: 普通文本 (不支持步进)")
            self.detection_label.setStyleSheet("color: #7f8c8d; padding: 4px; font-weight: bold;")
    
    def show_increment_preview(self):
        """显示步进预览"""
        text = self.text_edit.toPlainText().strip()
        if not text:
            return
            
        # 获取第一行作为预览目标
        first_line = text.split('\n')[0].strip()
        if not first_line:
            return
            
        try:
            # 生成预览序列
            preview_sequence = text_increment_engine.preview_increment_sequence(
                first_line, step=1, count=10
            )
            
            # 创建预览对话框
            from PyQt5.QtWidgets import QDialog, QVBoxLayout, QTextEdit, QPushButton
            
            dialog = QDialog(self)
            dialog.setWindowTitle("文本步进预览")
            dialog.setModal(True)
            dialog.resize(400, 300)
            
            layout = QVBoxLayout(dialog)
            
            # 预览标题
            title_label = QLabel(f"基于文本 '{first_line}' 的步进预览:")
            title_label.setFont(QFont("Microsoft YaHei UI", 10, QFont.Bold))
            layout.addWidget(title_label)
            
            # 预览内容
            preview_text = QTextEdit()
            preview_text.setReadOnly(True)
            preview_text.setFont(QFont("Consolas", 10))
            
            preview_content = "循环次数 | 文本内容\n"
            preview_content += "-" * 30 + "\n"
            for i, text_result in enumerate(preview_sequence):
                preview_content += f"第 {i+1:2d} 次 | {text_result}\n"
                
            preview_text.setPlainText(preview_content)
            layout.addWidget(preview_text)
            
            # 关闭按钮
            close_button = QPushButton("关闭")
            close_button.clicked.connect(dialog.accept)
            layout.addWidget(close_button)
            
            try:
                dialog.exec_()
            finally:
                dialog.deleteLater()
            
        except Exception as e:
            print(f"预览生成错误: {e}")
    
    def get_step_data(self):
        """获取步骤数据"""
        text = self.text_edit.toPlainText()
        
        # 检查是否启用随机输入
        use_random = self.enable_random_check.isChecked()
        
        # 生成描述
        if use_random:
            random_type = self.random_type_combo.currentText()
            length = self.text_length_spin.value()
            description = f"随机文本: {random_type} (长度: {length})"
        elif text:
            display_text = text.replace('\n', ' ').replace('\r', ' ')
            description = f"输入文本: {display_text[:30]}{'...' if len(display_text) > 30 else ''}"
        else:
            description = "输入文本: (空)"
        
        step_data = {
            "type": "text",
            "text": text,
            "simulate_typing": self.simulate_typing_check.isChecked(),
            "auto_enter": self.auto_enter_check.isChecked(),
            "text_interval": self.text_interval_spin.value(),
            **self.text_interval_control.settings("text_interval"),
            "pre_delay": self.pre_delay_spin.value(),
            "post_delay": self.post_delay_spin.value(),
            "description": description,
            "enabled": True,  # 默认启用步骤
            "use_random": use_random,  # 是否使用随机文本
            "random_config": self.get_random_config() if use_random else {}  # 随机文本配置
        }
        
        return step_data
    
    def set_step_data(self, step_data):
        """设置步骤数据（用于编辑）"""
        if step_data.get("type") != "text":
            return
        
        # 设置文本内容
        self.text_edit.setPlainText(step_data.get("text", ""))
        
        # 设置随机输入配置（屏蔽信号避免回填过程触发虚假未保存状态）
        use_random = step_data.get("use_random", False)
        self.blockSignals(True)
        try:
            self.enable_random_check.setChecked(use_random)

            if use_random:
                random_config = step_data.get("random_config", {}) or {}
                # 根据已保存的 text_type 精确回显下拉项，避免强制重置回纯数字
                saved_type = random_config.get("text_type")
                matched_index = -1
                if saved_type is not None:
                    saved_val = saved_type.value if isinstance(saved_type, RandomTextType) else str(saved_type)
                    for idx in range(self.random_type_combo.count()):
                        item_type = self.random_type_combo.itemData(idx)
                        item_val = item_type.value if isinstance(item_type, RandomTextType) else str(item_type)
                        if item_val == saved_val:
                            matched_index = idx
                            break
                if matched_index >= 0:
                    self.random_type_combo.setCurrentIndex(matched_index)
                elif self.random_type_combo.count() > 0:
                    self.random_type_combo.setCurrentIndex(0)

                # 设置文本长度
                self.text_length_spin.setValue(random_config.get("length", 10))

                # 设置高级配置
                if "min_value" in random_config:
                    self.number_min_spin.setValue(random_config.get("min_value", 0))
                if "max_value" in random_config:
                    self.number_max_spin.setValue(random_config.get("max_value", 9))
                if "use_uppercase" in random_config:
                    self.use_uppercase_check.setChecked(random_config.get("use_uppercase", True))
                if "use_lowercase" in random_config:
                    self.use_lowercase_check.setChecked(random_config.get("use_lowercase", True))
                if "letter_ratio" in random_config:
                    ratio = int(random_config.get("letter_ratio", 0.7) * 100)
                    self.letter_ratio_slider.setValue(ratio)
                if "charset" in random_config:
                    self.custom_charset_edit.setText(random_config.get("charset", ""))
                self.on_random_type_changed(self.random_type_combo.currentText())
        finally:
            self.blockSignals(False)
        
        # 设置输入设置
        self.simulate_typing_check.setChecked(step_data.get("simulate_typing", True))
        self.auto_enter_check.setChecked(step_data.get("auto_enter", True))
        self.text_interval_spin.setValue(step_data.get("text_interval", 0.1))
        self.text_interval_control.load_settings(step_data, "text_interval")
        self.text_interval_control.setEnabled(self.simulate_typing_check.isChecked())
        
        # 设置延迟
        self.pre_delay_spin.setValue(step_data.get("pre_delay", 1.0))
        self.post_delay_spin.setValue(step_data.get("post_delay", 1.0))
        self.update_text_stats()
        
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
            
            # 文本内容组样式
            if hasattr(self, 'text_input_group'):
                if is_dark:
                    self.text_input_group.setStyleSheet("""
                        QGroupBox {
                            font-weight: bold;
                            border: 2px solid #4CAF50;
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
                    # 文本编辑框样式
                    self.text_edit.setStyleSheet("""
                        QTextEdit {
                            border: 2px solid #666666;
                            border-radius: 6px;
                            padding: 8px;
                            background-color: #404040;
                            font-size: 10pt;
                            line-height: 1.4;
                            color: #f0f0f0;
                            selection-background-color: #42a5f5;
                            selection-color: white;
                        }
                        QTextEdit:focus {
                            border: 2px solid #4CAF50;
                            background-color: #4a4a4a;
                        }
                    """)
                else:
                    self.text_input_group.setStyleSheet("""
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
                    # 文本编辑框样式
                    self.text_edit.setStyleSheet("""
                        QTextEdit {
                            border: 2px solid #bdc3c7;
                            border-radius: 6px;
                            padding: 8px;
                            background-color: white;
                            font-size: 10pt;
                            line-height: 1.4;
                            color: #2c3e50;
                            selection-background-color: #1976d2;
                            selection-color: white;
                        }
                        QTextEdit:focus {
                            border: 2px solid #3498db;
                            background-color: #f8f9fa;
                        }
                    """)
            
            # 输入设置组样式
            if hasattr(self, 'input_settings_group'):
                if is_dark:
                    self.input_settings_group.setStyleSheet("""
                        QGroupBox {
                            font-weight: bold;
                            border: 2px solid #FF9800;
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
                    self.input_settings_group.setStyleSheet("""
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
            
            # 延迟设置组样式
            if hasattr(self, 'delay_settings_group'):
                if is_dark:
                    self.delay_settings_group.setStyleSheet("""
                        QGroupBox {
                            font-weight: bold;
                            border: 2px solid #2196F3;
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
                else:
                    self.delay_settings_group.setStyleSheet("""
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
                    
        except ImportError:
            pass
    
    def populate_random_types(self):
        """填充随机文本类型选项"""
        types = random_text_engine.get_available_types()
        for type_info in types:
            self.random_type_combo.addItem(f"{type_info['name']} - {type_info['description']}", type_info['type'])
    
    def on_random_enabled_changed(self, enabled):
        """随机输入启用状态改变"""
        # 更新UI状态
        self.random_type_combo.setEnabled(enabled)
        self.text_length_spin.setEnabled(enabled)
        self.preview_random_btn.setEnabled(enabled)
        self.generate_random_btn.setEnabled(enabled)
        self.advanced_toggle_btn.setEnabled(enabled)
        
        # 如果启用随机输入，清空文本输入框
        if enabled:
            self.text_edit.setPlaceholderText("随机文本将在此处生成...")
        else:
            self.text_edit.setPlaceholderText("请输入要发送的文本内容...")
        
        # 发出数据变化信号
        self.data_changed.emit()
    
    def on_text_length_changed(self, value):
        """文本长度改变"""
        # 发出数据变化信号
        self.data_changed.emit()
    
    def on_random_type_changed(self, text):
        """随机文本类型改变"""
        # 根据类型显示/隐藏相关设置
        current_type = self.random_type_combo.currentData()
        if current_type == RandomTextType.NUMBER:
            self.number_range_widget.setVisible(True)
            self.letter_settings_widget.setVisible(False)
            self.mixed_settings_widget.setVisible(False)
            self.custom_charset_widget.setVisible(False)
            self.length_label.setText("文本长度:")
            self.text_length_spin.setSuffix(" 字符")
            self.text_length_spin.setToolTip("生成文本的长度")
        elif current_type == RandomTextType.LETTER:
            self.number_range_widget.setVisible(False)
            self.letter_settings_widget.setVisible(True)
            self.mixed_settings_widget.setVisible(False)
            self.custom_charset_widget.setVisible(False)
            self.length_label.setText("文本长度:")
            self.text_length_spin.setSuffix(" 字符")
            self.text_length_spin.setToolTip("生成文本的长度")
        elif current_type == RandomTextType.MIXED:
            self.number_range_widget.setVisible(False)
            self.letter_settings_widget.setVisible(True)
            self.mixed_settings_widget.setVisible(True)
            self.custom_charset_widget.setVisible(False)
            self.length_label.setText("文本长度:")
            self.text_length_spin.setSuffix(" 字符")
            self.text_length_spin.setToolTip("生成文本的长度")
        elif current_type == RandomTextType.CUSTOM:
            self.number_range_widget.setVisible(False)
            self.letter_settings_widget.setVisible(False)
            self.mixed_settings_widget.setVisible(False)
            self.custom_charset_widget.setVisible(True)
            self.length_label.setText("文本长度:")
            self.text_length_spin.setSuffix(" 字符")
            self.text_length_spin.setToolTip("生成文本的长度")
        elif current_type == RandomTextType.CHINESE_NAME:
            self.number_range_widget.setVisible(False)
            self.letter_settings_widget.setVisible(False)
            self.mixed_settings_widget.setVisible(False)
            self.custom_charset_widget.setVisible(False)
            self.length_label.setText("人名个数:")
            self.text_length_spin.setSuffix(" 个")
            self.text_length_spin.setToolTip("生成中文人名的个数")
        elif current_type == RandomTextType.ENGLISH_NAME:
            self.number_range_widget.setVisible(False)
            self.letter_settings_widget.setVisible(False)
            self.mixed_settings_widget.setVisible(False)
            self.custom_charset_widget.setVisible(False)
            self.length_label.setText("人名个数:")
            self.text_length_spin.setSuffix(" 个")
            self.text_length_spin.setToolTip("生成英文人名的个数")
        else:
            self.number_range_widget.setVisible(False)
            self.letter_settings_widget.setVisible(False)
            self.mixed_settings_widget.setVisible(False)
            self.custom_charset_widget.setVisible(False)
            self.length_label.setText("文本长度:")
            self.text_length_spin.setSuffix(" 字符")
            self.text_length_spin.setToolTip("生成文本的长度")
        
        # 发出数据变化信号
        self.data_changed.emit()
    
    def toggle_advanced_settings(self):
        """切换高级设置显示状态"""
        is_visible = self.advanced_settings_group.isVisible()
        self.advanced_settings_group.setVisible(not is_visible)
        self.advanced_toggle_btn.setText("高级选项" if is_visible else "收起选项")
    
    def preview_random_text(self):
        """预览随机文本"""
        if not self.enable_random_check.isChecked():
            return
        
        try:
            # 获取当前配置
            config = self.get_random_config()
            text_type = self.random_type_combo.currentData()
            length = self.text_length_spin.value()
            
            # 生成预览文本
            preview_text = random_text_engine.generate_random_text(text_type, length, config)
            
            # 显示预览对话框
            from PyQt5.QtWidgets import QDialog, QVBoxLayout, QTextEdit, QPushButton
            
            dialog = QDialog(self)
            dialog.setWindowTitle("随机文本预览")
            dialog.setModal(True)
            dialog.resize(500, 300)
            
            layout = QVBoxLayout(dialog)
            
            # 预览标题
            title_label = QLabel(f"随机文本预览 (类型: {self.random_type_combo.currentText()}, 长度: {length}):")
            title_label.setFont(QFont("Microsoft YaHei UI", 10, QFont.Bold))
            layout.addWidget(title_label)
            
            # 预览内容
            preview_text_edit = QTextEdit()
            preview_text_edit.setReadOnly(True)
            preview_text_edit.setFont(QFont("Consolas", 10))
            preview_text_edit.setPlainText(preview_text)
            layout.addWidget(preview_text_edit)
            
            # 关闭按钮
            close_button = QPushButton("关闭")
            close_button.clicked.connect(dialog.accept)
            layout.addWidget(close_button)
            
            try:
                dialog.exec_()
            finally:
                dialog.deleteLater()
            
        except Exception as e:
            print(f"预览随机文本错误: {e}")
    
    def generate_random_text(self):
        """生成随机文本并填入文本框"""
        if not self.enable_random_check.isChecked():
            return
        
        try:
            # 获取当前配置
            config = self.get_random_config()
            text_type = self.random_type_combo.currentData()
            length = self.text_length_spin.value()
            
            # 生成随机文本
            random_text = random_text_engine.generate_random_text(text_type, length, config)
            
            # 填入文本框
            self.text_edit.setPlainText(random_text)
            
        except Exception as e:
            print(f"生成随机文本错误: {e}")
    
    def get_random_config(self):
        """获取随机文本配置"""
        config = {}
        
        # 根据当前类型设置配置
        current_type = self.random_type_combo.currentData()
        
        # 添加基本配置
        config["text_type"] = current_type.value if current_type else "mixed"
        config["length"] = self.text_length_spin.value()
        
        if current_type == RandomTextType.NUMBER:
            config["min_value"] = self.number_min_spin.value()
            config["max_value"] = self.number_max_spin.value()
        elif current_type == RandomTextType.LETTER:
            config["use_uppercase"] = self.use_uppercase_check.isChecked()
            config["use_lowercase"] = self.use_lowercase_check.isChecked()
        elif current_type == RandomTextType.MIXED:
            config["letter_ratio"] = self.letter_ratio_slider.value() / 100.0
            config["use_uppercase"] = self.use_uppercase_check.isChecked()
            config["use_lowercase"] = self.use_lowercase_check.isChecked()
        elif current_type == RandomTextType.CUSTOM:
            custom_charset = self.custom_charset_edit.text().strip()
            if custom_charset:
                config["charset"] = custom_charset
        
        return config

