#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""步骤批量编辑对话框。"""

from PyQt5.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox,
    QFormLayout, QLabel, QVBoxLayout,
)


class BatchEditDialog(QDialog):
    """对选中或全部步骤批量修改启用状态与前后延迟。"""

    def __init__(self, target_count, scope_text="选中步骤", parent=None):
        super().__init__(parent)
        self.setWindowTitle("批量编辑步骤")
        self.setModal(True)
        self.resize(400, 240)

        layout = QVBoxLayout(self)
        summary = QLabel(f"即将对 {target_count} 个{scope_text}应用勾选的修改项（支持 Ctrl+Z 撤销）：")
        summary.setWordWrap(True)
        layout.addWidget(summary)

        form = QFormLayout()

        self.apply_enabled_check = QCheckBox("修改启用状态")
        self.enabled_combo = QComboBox()
        self.enabled_combo.addItem("全部启用", True)
        self.enabled_combo.addItem("全部禁用", False)
        self.enabled_combo.setEnabled(False)
        self.apply_enabled_check.toggled.connect(self.enabled_combo.setEnabled)
        form.addRow(self.apply_enabled_check, self.enabled_combo)

        self.apply_pre_delay_check = QCheckBox("统一操作前延迟")
        self.pre_delay_spin = QDoubleSpinBox()
        self.pre_delay_spin.setRange(0.0, 999999.0)
        self.pre_delay_spin.setDecimals(2)
        self.pre_delay_spin.setSingleStep(0.1)
        self.pre_delay_spin.setValue(0.5)
        self.pre_delay_spin.setSuffix(" 秒")
        self.pre_delay_spin.setEnabled(False)
        self.apply_pre_delay_check.toggled.connect(self.pre_delay_spin.setEnabled)
        form.addRow(self.apply_pre_delay_check, self.pre_delay_spin)

        self.apply_post_delay_check = QCheckBox("统一操作后延迟")
        self.post_delay_spin = QDoubleSpinBox()
        self.post_delay_spin.setRange(0.0, 999999.0)
        self.post_delay_spin.setDecimals(2)
        self.post_delay_spin.setSingleStep(0.1)
        self.post_delay_spin.setValue(0.5)
        self.post_delay_spin.setSuffix(" 秒")
        self.post_delay_spin.setEnabled(False)
        self.apply_post_delay_check.toggled.connect(self.post_delay_spin.setEnabled)
        form.addRow(self.apply_post_delay_check, self.post_delay_spin)

        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("应用批量修改")
        buttons.button(QDialogButtonBox.Cancel).setText("取消")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def get_patch(self):
        patch = {}
        if self.apply_enabled_check.isChecked():
            patch["enabled"] = bool(self.enabled_combo.currentData())
        if self.apply_pre_delay_check.isChecked():
            patch["pre_delay"] = float(self.pre_delay_spin.value())
        if self.apply_post_delay_check.isChecked():
            patch["post_delay"] = float(self.post_delay_spin.value())
        return patch
