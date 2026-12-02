"""文本递增配置 tab mixin"""
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGroupBox,
    QLabel, QFormLayout, QLineEdit, QTextEdit, QPushButton, QSpinBox, QDialog, QMessageBox)
from PyQt5.QtGui import QFont
from core.text_increment_engine import text_increment_engine


class TextTabMixin:
    """文本检测和递增预览 tab 的 UI 构建和逻辑。"""

    def create_text_config_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        self.text_detection_group = QGroupBox("智能文本检测")
        self.text_detection_group.setFont(QFont("Microsoft YaHei UI", 10, QFont.Bold))
        detection_layout = QVBoxLayout(self.text_detection_group)
        detection_layout.setContentsMargins(12, 15, 12, 12)
        detection_layout.setSpacing(8)

        sample_layout = QHBoxLayout()
        sample_layout.addWidget(QLabel("文本样本:"))
        self.text_sample_input = QLineEdit()
        self.text_sample_input.setPlaceholderText("输入文本样本，如: 001, Aa, A1等")
        self.text_sample_input.textChanged.connect(self.on_text_sample_changed)
        sample_layout.addWidget(self.text_sample_input)

        detect_button = QPushButton("检测")
        from gui.button_styles import apply_button_style
        apply_button_style(detect_button, 'secondary', 'small')
        detect_button.clicked.connect(self.detect_text_type)
        sample_layout.addWidget(detect_button)
        detection_layout.addLayout(sample_layout)

        self.detection_result_label = QLabel("检测结果: 请输入文本样本")
        self.detection_result_label.setWordWrap(True)
        detection_layout.addWidget(self.detection_result_label)

        preview_layout = QHBoxLayout()
        self.preview_text_button = QPushButton("预览步进效果")
        apply_button_style(self.preview_text_button, 'preview', 'normal')
        self.preview_text_button.clicked.connect(self.preview_text_increment)
        preview_layout.addWidget(self.preview_text_button)
        preview_layout.addStretch()
        detection_layout.addLayout(preview_layout)
        layout.addWidget(self.text_detection_group)

        self.text_config_group = QGroupBox("步进配置")
        self.text_config_group.setFont(QFont("Microsoft YaHei UI", 10, QFont.Bold))
        config_layout = QFormLayout(self.text_config_group)
        config_layout.setContentsMargins(12, 15, 12, 12)
        config_layout.setSpacing(10)

        self.text_step_spin = QSpinBox()
        self.text_step_spin.setRange(-100, 100)
        self.text_step_spin.setValue(1)
        self.text_step_spin.valueChanged.connect(self.on_config_changed)
        config_layout.addRow("步长:", self.text_step_spin)

        range_layout = QHBoxLayout()
        self.text_min_spin = QSpinBox()
        self.text_min_spin.setRange(0, 9999)
        self.text_min_spin.setValue(0)
        self.text_min_spin.valueChanged.connect(self.on_config_changed)
        self.text_max_spin = QSpinBox()
        self.text_max_spin.setRange(0, 9999)
        self.text_max_spin.setValue(999)
        self.text_max_spin.valueChanged.connect(self.on_config_changed)
        range_layout.addWidget(QLabel("最小值:"))
        range_layout.addWidget(self.text_min_spin)
        range_layout.addWidget(QLabel("最大值:"))
        range_layout.addWidget(self.text_max_spin)
        range_layout.addStretch()
        config_layout.addRow("范围:", range_layout)
        layout.addWidget(self.text_config_group)

        self.text_info_label = QLabel("""
        <b>智能文本步进说明：</b><br>
        • <b>数字步进</b>：支持普通数字(1,2,3)和带前导零的数字(001,002,003)<br>
        • <b>字母步进</b>：支持单字母(A,B,C)和字母组合(Aa,Ab,Ac...Az,Ba,Bb)<br>
        • <b>混合步进</b>：支持字母+数字组合(A1,A2,A3...)<br>
        • <b>智能识别</b>：自动检测文本类型并应用相应的增量规则<br>
        • <b>范围循环</b>：超出设定范围时自动回到起始值<br><br>
        <b>示例效果：</b><br>
        • 001 → 002 → 003 → 004 (保持3位格式)<br>
        • Aa → Ab → Ac → ... → Az → Ba → Bb (字母组合进位)<br>
        • A1 → A2 → A3 → ... (混合类型数字递增)
        """)
        self.text_info_label.setWordWrap(True)
        self.register_prompt_label(self.text_info_label, 'info')
        layout.addWidget(self.text_info_label)
        layout.addStretch()
        return widget

    def on_text_sample_changed(self, text):
        if text.strip():
            self.detect_text_type()

    def detect_text_type(self):
        text_sample = self.text_sample_input.text().strip()
        if not text_sample:
            self.detection_result_label.setText("检测结果: 请输入文本样本")
            return
        try:
            detection_result = text_increment_engine.detect_text_type(text_sample)
            text_type = detection_result.get("type", "unknown")
            if text_type == "number":
                width = detection_result.get("width", 1)
                value = detection_result.get("value", 0)
                result_text = f"检测结果: 数字类型 (值: {value}, 宽度: {width}位)"
                max_value = 10 ** width - 1
                self.text_min_spin.setValue(0)
                self.text_max_spin.setValue(max_value)
            elif text_type == "letter_combo":
                length = detection_result.get("length", 1)
                result_text = f"检测结果: 字母组合 ('{text_sample}', 长度: {length}位)"
                self.text_min_spin.setValue(0)
                self.text_max_spin.setValue(999)
            elif text_type == "single_letter":
                letter = detection_result.get("letter", "")
                case = "大写" if detection_result.get("is_upper", False) else "小写"
                result_text = f"检测结果: 单字母 ('{letter}', {case})"
                self.text_min_spin.setValue(0)
                self.text_max_spin.setValue(25)
            elif text_type == "mixed":
                letter_part = detection_result.get("letter_part", "")
                number_part = detection_result.get("number_part", "")
                number_width = detection_result.get("number_width", 1)
                result_text = f"检测结果: 混合类型 ('{letter_part}' + '{number_part}')"
                max_value = 10 ** number_width - 1
                self.text_min_spin.setValue(0)
                self.text_max_spin.setValue(max_value)
            else:
                result_text = f"检测结果: 未知类型 ('{text_sample}') - 不支持步进"
            self.detection_result_label.setText(result_text)
            suggested_range = text_increment_engine.get_suggested_range(text_sample)
            if suggested_range.get("description"):
                result_text += f"\n建议: {suggested_range['description']}"
                self.detection_result_label.setText(result_text)
        except Exception as e:
            self.detection_result_label.setText(f"检测失败: {str(e)}")

    def preview_text_increment(self):
        text_sample = self.text_sample_input.text().strip()
        if not text_sample:
            QMessageBox.warning(self, "预览失败", "请先输入文本样本！")
            return
        try:
            step = self.text_step_spin.value()
            range_config = {"min": self.text_min_spin.value(), "max": self.text_max_spin.value()}
            preview_sequence = text_increment_engine.preview_increment_sequence(text_sample, step=step, count=15, range_config=range_config)
            dialog = QDialog(self)
            dialog.setWindowTitle("文本步进预览")
            dialog.setModal(True)
            dialog.resize(500, 400)
            layout = QVBoxLayout(dialog)
            title_label = QLabel(f"文本样本 '{text_sample}' 的步进预览 (步长: {step}):")
            title_label.setFont(QFont("Microsoft YaHei UI", 10, QFont.Bold))
            layout.addWidget(title_label)
            preview_text = QTextEdit()
            preview_text.setReadOnly(True)
            preview_text.setFont(QFont("Consolas", 11))
            preview_content = "循环次数 | 文本内容 | 说明\n" + "-" * 50 + "\n"
            detection_result = text_increment_engine.detect_text_type(text_sample)
            text_type = detection_result.get("type", "unknown")
            for i, text_result in enumerate(preview_sequence):
                if i == 0:
                    note = "(原始文本)"
                elif i == 1:
                    note = "(第一次增量)"
                elif text_result == text_sample:
                    note = "(循环回到起始)"
                else:
                    note = ""
                preview_content += f"第 {i+1:2d} 次 | {text_result:>10} | {note}\n"
            preview_content += "\n" + "=" * 50 + "\n" + f"检测类型: {text_type}\n步长: {step}\n范围: {range_config['min']} - {range_config['max']}\n"
            preview_text.setPlainText(preview_content)
            layout.addWidget(preview_text)
            close_button = QPushButton("关闭")
            close_button.clicked.connect(dialog.accept)
            layout.addWidget(close_button)
            try:
                dialog.exec_()
            finally:
                dialog.deleteLater()
        except Exception as e:
            QMessageBox.warning(self, "预览失败", f"生成预览时出错：{e}")

    def on_text_type_changed(self, text_type):
        self.on_config_changed()

