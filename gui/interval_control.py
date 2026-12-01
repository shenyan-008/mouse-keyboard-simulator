"""键盘和文本共用的固定/随机间隔编辑控件。"""

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QComboBox, QDoubleSpinBox, QLabel


class IntervalControl(QWidget):
    changed = pyqtSignal()

    def __init__(self, fixed_spin, parent=None):
        super().__init__(parent)
        self.fixed_spin = fixed_spin
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        self.mode_combo = QComboBox()
        self.mode_combo.addItem("固定", "fixed")
        self.mode_combo.addItem("随机", "random")
        row.addWidget(self.mode_combo)
        row.addWidget(fixed_spin)
        layout.addLayout(row)

        self.range_widget = QWidget()
        range_layout = QHBoxLayout(self.range_widget)
        range_layout.setContentsMargins(0, 0, 0, 0)
        self.min_spin = QDoubleSpinBox()
        self.max_spin = QDoubleSpinBox()
        for spin, value in ((self.min_spin, 0.5), (self.max_spin, 2.0)):
            spin.setRange(0.0, 999999.0)
            spin.setDecimals(2)
            spin.setSingleStep(0.01)
            spin.setSuffix(" 秒")
            spin.setValue(value)
        range_layout.addWidget(QLabel("最小"))
        range_layout.addWidget(self.min_spin)
        range_layout.addWidget(QLabel("最大"))
        range_layout.addWidget(self.max_spin)
        layout.addWidget(self.range_widget)
        self.hint = QLabel("每次输入后重新随机，不受执行速度倍率影响。")
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)

        self.mode_combo.currentIndexChanged.connect(self._mode_changed)
        self.min_spin.valueChanged.connect(self._minimum_changed)
        self.max_spin.valueChanged.connect(self._maximum_changed)
        self._update_visibility()

    def _update_visibility(self):
        is_random = self.mode_combo.currentData() == "random"
        self.fixed_spin.setVisible(not is_random)
        self.range_widget.setVisible(is_random)
        self.hint.setVisible(is_random)

    def _mode_changed(self):
        self._update_visibility()
        self.changed.emit()

    def _minimum_changed(self, value):
        if value > self.max_spin.value():
            self.max_spin.setValue(value)
        self.changed.emit()

    def _maximum_changed(self, value):
        if value < self.min_spin.value():
            self.min_spin.setValue(value)
        self.changed.emit()

    def settings(self, field):
        return {
            f"{field}_mode": self.mode_combo.currentData(),
            f"{field}_min": self.min_spin.value(),
            f"{field}_max": self.max_spin.value(),
        }

    def load_settings(self, step, field):
        controls = (self.mode_combo, self.min_spin, self.max_spin)
        old_blocks = [control.blockSignals(True) for control in controls]
        try:
            mode = step.get(f"{field}_mode", "fixed")
            self.mode_combo.setCurrentIndex(1 if mode == "random" else 0)
            self.min_spin.setValue(step.get(f"{field}_min", 0.5))
            self.max_spin.setValue(step.get(f"{field}_max", 2.0))
            self.max_spin.setValue(max(self.min_spin.value(), self.max_spin.value()))
            self._update_visibility()
        finally:
            for control, old_block in zip(controls, old_blocks):
                control.blockSignals(old_block)
