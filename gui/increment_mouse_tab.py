"""鼠标递增配置 tab mixin"""
from PyQt5.QtWidgets import QWidget, QHBoxLayout, QSpinBox, QLabel, QFormLayout


class MouseTabMixin:
    """鼠标 X/Y 偏移配置 tab 的 UI 构建。"""

    def create_mouse_config_tab(self):
        """创建鼠标配置标签页"""
        widget = QWidget()
        layout = QFormLayout(widget)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        x_layout = QHBoxLayout()
        self.x_offset_spin = QSpinBox()
        self.x_offset_spin.setRange(-9999, 9999)
        self.x_offset_spin.setValue(0)
        self.x_offset_spin.setSuffix(" 像素")
        self.x_offset_spin.setToolTip("每次循环时X轴的偏移量（支持负值）")
        self.x_offset_spin.valueChanged.connect(self.on_config_changed)
        x_layout.addWidget(self.x_offset_spin)
        x_layout.addWidget(QLabel("每次循环偏移"))
        x_layout.addStretch()
        layout.addRow("X轴步进偏移:", x_layout)

        y_layout = QHBoxLayout()
        self.y_offset_spin = QSpinBox()
        self.y_offset_spin.setRange(-9999, 9999)
        self.y_offset_spin.setValue(0)
        self.y_offset_spin.setSuffix(" 像素")
        self.y_offset_spin.setToolTip("每次循环时Y轴的偏移量（支持负值）")
        self.y_offset_spin.valueChanged.connect(self.on_config_changed)
        y_layout.addWidget(self.y_offset_spin)
        y_layout.addWidget(QLabel("每次循环偏移"))
        y_layout.addStretch()
        layout.addRow("Y轴步进偏移:", y_layout)

        self.mouse_info_label = QLabel("""
        <b>鼠标步进说明：</b><br>
        • X轴偏移：每次循环时鼠标X坐标的偏移量<br>
        • Y轴偏移：每次循环时鼠标Y坐标的偏移量<br>
        • 支持正负值：正值向右/下偏移，负值向左/上偏移<br>
        • 示例：X偏移=10，第1次循环X=100，第2次循环X=110，第3次循环X=120
        """)
        self.mouse_info_label.setWordWrap(True)
        self.register_prompt_label(self.mouse_info_label, 'info')
        layout.addRow(self.mouse_info_label)
        return widget
