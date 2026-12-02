#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""左侧执行控制面板。"""

import time

from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QGroupBox, QPushButton, QLabel, QFormLayout, QSpinBox, QDoubleSpinBox, QCheckBox, QProgressBar, QTextEdit, QSizePolicy, QGridLayout, QFrame
from PyQt5.QtCore import Qt, pyqtSignal, QTimer
from PyQt5.QtGui import QFont

from gui.button_styles import apply_button_style


class SimpleControlPanel(QWidget):
    start_execution = pyqtSignal()
    stop_execution = pyqtSignal()
    pause_execution = pyqtSignal()
    configure_shortcuts = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.countdown_timer = QTimer(self)
        self.countdown_timer.setTimerType(Qt.PreciseTimer)
        self.countdown_remaining = 0.0
        self.countdown_total = 0.0
        self._countdown_last_tick = None
        self._countdown_paused = False
        self.init_ui()
        self.countdown_timer.timeout.connect(self.update_countdown)

    def init_ui(self):
        self.setObjectName("PanelCard")
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(14, 14, 14, 14)

        self.header_card = self._create_header_card()
        layout.addWidget(self.header_card)

        self.stats_group = QGroupBox("运行概览")
        stats_layout = QGridLayout(self.stats_group)
        stats_layout.setHorizontalSpacing(12)
        stats_layout.setVerticalSpacing(10)
        self.total_steps_label = self._metric_value("0")
        self.current_step_label = self._metric_value("0")
        self.current_loop_label = self._metric_value("0")
        self.total_loops_label = self._metric_value("0")
        self.execution_status_label = QLabel("未开始")
        self.execution_status_label.setProperty("role", "statusPill")
        self._add_metric(stats_layout, 0, 0, "总步骤", self.total_steps_label)
        self._add_metric(stats_layout, 0, 1, "当前步骤", self.current_step_label)
        self._add_metric(stats_layout, 1, 0, "当前循环", self.current_loop_label)
        self._add_metric(stats_layout, 1, 1, "总循环", self.total_loops_label)
        status_wrap = QWidget()
        status_layout = QVBoxLayout(status_wrap)
        status_layout.setContentsMargins(0, 4, 0, 0)
        status_title = QLabel("执行状态")
        status_title.setProperty("role", "metricLabel")
        status_layout.addWidget(status_title)
        status_layout.addWidget(self.execution_status_label, 0, Qt.AlignLeft)
        stats_layout.addWidget(status_wrap, 2, 0, 1, 2)
        layout.addWidget(self.stats_group)

        self.countdown_group = QGroupBox("循环间隔")
        countdown_layout = QVBoxLayout(self.countdown_group)
        self.countdown_label = QLabel("--")
        self.countdown_label.setAlignment(Qt.AlignCenter)
        self.countdown_label.setFont(QFont("Microsoft YaHei UI", 16, QFont.Bold))
        self.countdown_progress = QProgressBar()
        self.countdown_progress.setTextVisible(False)
        countdown_layout.addWidget(self.countdown_label)
        countdown_layout.addWidget(self.countdown_progress)
        self.countdown_group.hide()
        layout.addWidget(self.countdown_group)

        self.next_operation_group = QGroupBox("下一步预览")
        self.next_operation_group.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        next_layout = QVBoxLayout(self.next_operation_group)
        self.next_operation_label = QTextEdit()
        self.next_operation_label.setMinimumHeight(86)
        self.next_operation_label.setMaximumHeight(150)
        self.next_operation_label.setReadOnly(True)
        self.next_operation_label.setPlainText("暂无预览")
        next_layout.addWidget(self.next_operation_label)
        self.next_operation_group.hide()
        layout.addWidget(self.next_operation_group)

        self.settings_group = QGroupBox("执行设置")
        settings_layout = QFormLayout(self.settings_group)
        settings_layout.setLabelAlignment(Qt.AlignLeft)
        self.loop_execution_check = QCheckBox("启用循环执行")
        settings_layout.addRow(self.loop_execution_check)
        loop_count_layout = QHBoxLayout()
        self.loop_count_spin = QSpinBox()
        self.loop_count_spin.setRange(1, 9999)
        self.loop_count_spin.setValue(10)
        self.loop_count_spin.setEnabled(False)
        self.infinite_loop_check = QCheckBox("无限循环")
        self.infinite_loop_check.setEnabled(False)
        self.infinite_loop_check.toggled.connect(self.on_infinite_loop_changed)
        loop_count_layout.addWidget(self.loop_count_spin)
        loop_count_layout.addWidget(self.infinite_loop_check)
        settings_layout.addRow("循环次数", loop_count_layout)
        self.loop_interval_spin = QDoubleSpinBox()
        self.loop_interval_spin.setRange(0.0, 999999.0)
        self.loop_interval_spin.setValue(1.0)
        self.loop_interval_spin.setSuffix(" 秒")
        self.loop_interval_spin.setEnabled(False)
        settings_layout.addRow("循环间隔", self.loop_interval_spin)
        self.speed_factor_spin = QDoubleSpinBox()
        self.speed_factor_spin.setRange(0.1, 10.0)
        self.speed_factor_spin.setValue(1.0)
        self.speed_factor_spin.setSingleStep(0.1)
        settings_layout.addRow("执行速度", self.speed_factor_spin)
        layout.addWidget(self.settings_group)

        self.control_group = QGroupBox("执行操作")
        control_layout = QVBoxLayout(self.control_group)
        self.start_btn = QPushButton("开始执行")
        apply_button_style(self.start_btn, 'start', 'large')
        self.stop_btn = QPushButton("停止执行")
        apply_button_style(self.stop_btn, 'stop', 'normal')
        self.pause_btn = QPushButton("暂停 / 继续")
        apply_button_style(self.pause_btn, 'pause', 'normal')
        sub_actions = QHBoxLayout()
        sub_actions.setSpacing(8)
        sub_actions.addWidget(self.stop_btn)
        sub_actions.addWidget(self.pause_btn)
        control_layout.addWidget(self.start_btn)
        control_layout.addLayout(sub_actions)
        layout.addWidget(self.control_group)

        self.shortcut_group = QGroupBox("快捷键")
        shortcut_layout = QGridLayout(self.shortcut_group)
        self.shortcut_key_labels = {}
        self._add_shortcut(shortcut_layout, 0, "start", "F5", "开始执行")
        self._add_shortcut(shortcut_layout, 1, "stop", "F6", "停止执行")
        self._add_shortcut(shortcut_layout, 2, "pause", "F7", "暂停 / 继续")
        self._add_shortcut(shortcut_layout, 3, "emergency_stop", "Esc", "紧急停止")
        self.configure_shortcuts_btn = QPushButton("自定义快捷键")
        apply_button_style(self.configure_shortcuts_btn, 'default', 'small')
        self.configure_shortcuts_btn.clicked.connect(self.configure_shortcuts.emit)
        shortcut_layout.addWidget(self.configure_shortcuts_btn, 4, 0, 1, 2)
        layout.addWidget(self.shortcut_group)
        layout.addStretch(1)

        self.start_btn.clicked.connect(self.on_start_clicked)
        self.stop_btn.clicked.connect(self.on_stop_clicked)
        self.pause_btn.clicked.connect(self.on_pause_clicked)
        self.loop_execution_check.toggled.connect(self.on_loop_mode_changed)
        self.connect_theme_signals()
        self.update_button_states(False)

    def _create_header_card(self):
        card = QFrame()
        card.setObjectName("ToolbarCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(14, 14, 14, 14)
        card_layout.setSpacing(4)
        title = QLabel("执行控制")
        title.setProperty("role", "sectionTitle")
        subtitle = QLabel("完整保留运行信息、设置与控制动作")
        subtitle.setProperty("role", "sectionMeta")
        card_layout.addWidget(title)
        card_layout.addWidget(subtitle)
        return card

    def _metric_value(self, text):
        label = QLabel(text)
        label.setProperty("role", "metricValue")
        return label

    def _add_metric(self, layout, row, column, title, value_label):
        wrapper = QFrame()
        wrapper.setObjectName("SubtleCard")
        inner = QVBoxLayout(wrapper)
        inner.setContentsMargins(12, 10, 12, 10)
        inner.setSpacing(2)
        title_label = QLabel(title)
        title_label.setProperty("role", "metricLabel")
        inner.addWidget(title_label)
        inner.addWidget(value_label)
        layout.addWidget(wrapper, row, column)

    def _add_shortcut(self, layout, row, action, key, desc):
        key_label = QLabel(key)
        key_label.setProperty("role", "statusPill")
        desc_label = QLabel(desc)
        desc_label.setProperty("role", "muted")
        layout.addWidget(key_label, row, 0)
        layout.addWidget(desc_label, row, 1)
        self.shortcut_key_labels[action] = key_label

    def update_shortcuts(self, shortcuts):
        from core.shortcut_manager import display_shortcut
        for action, label in self.shortcut_key_labels.items():
            if action in shortcuts:
                label.setText(display_shortcut(shortcuts[action]))

    def on_loop_mode_changed(self, checked):
        self.loop_count_spin.setEnabled(checked and not self.infinite_loop_check.isChecked())
        self.loop_interval_spin.setEnabled(checked)
        self.infinite_loop_check.setEnabled(checked)
        if not checked:
            self.infinite_loop_check.setChecked(False)

    def on_infinite_loop_changed(self, checked):
        self.loop_count_spin.setEnabled(not checked and self.loop_execution_check.isChecked())

    def on_start_clicked(self):
        self.start_execution.emit()

    def on_stop_clicked(self):
        self.stop_execution.emit()

    def on_pause_clicked(self):
        self.pause_execution.emit()

    def update_button_states(self, is_running, is_paused=False):
        self.start_btn.setEnabled(not is_running)
        self.stop_btn.setEnabled(is_running)
        self.pause_btn.setEnabled(is_running)
        if is_running and is_paused:
            self.execution_status_label.setText("已暂停")
        elif is_running:
            self.execution_status_label.setText("执行中")
        else:
            self.execution_status_label.setText("未开始")

    def update_execution_progress(self, current_step, total_steps):
        display_current = current_step + 1 if current_step >= 0 and total_steps > 0 else 0
        self.current_step_label.setText(str(display_current))
        self.total_steps_label.setText(str(total_steps))

    def update_loop_progress(self, current_loop, total_loops):
        is_inf = (total_loops < 0 or total_loops >= 999999)
        display_current = current_loop + 1 if current_loop >= 0 and (is_inf or total_loops > 0) else 0
        self.current_loop_label.setText(str(display_current))
        self.total_loops_label.setText("∞" if is_inf else str(total_loops))

    def get_execution_settings(self):
        return {
            "loop_execution": self.loop_execution_check.isChecked(),
            "loop_count": self.loop_count_spin.value(),
            "infinite_loop": self.infinite_loop_check.isChecked(),
            "loop_interval": self.loop_interval_spin.value(),
            "speed_factor": self.speed_factor_spin.value(),
        }

    def start_countdown(self, duration_seconds):
        if duration_seconds <= 0:
            return
        self._countdown_paused = False
        self.countdown_total = float(duration_seconds)
        self.countdown_remaining = float(duration_seconds)
        self._countdown_last_tick = time.monotonic()
        self.countdown_group.show()
        self.countdown_progress.setRange(0, 1000)
        self.countdown_progress.setValue(1000)
        self._refresh_countdown_widgets()
        self.countdown_timer.start(50)

    def pause_countdown(self):
        if self.countdown_timer.isActive():
            if self._countdown_last_tick is not None:
                now = time.monotonic()
                self.countdown_remaining = max(0.0, self.countdown_remaining - max(0.0, now - self._countdown_last_tick))
                self._countdown_last_tick = None
            self._countdown_paused = True
            self.countdown_timer.stop()
            self._refresh_countdown_widgets()

    def resume_countdown(self):
        if self._countdown_paused and self.countdown_remaining > 0:
            self._countdown_paused = False
            self._countdown_last_tick = time.monotonic()
            self.countdown_timer.start(50)

    def stop_countdown(self):
        self._countdown_paused = False
        self._countdown_last_tick = None
        self.countdown_timer.stop()
        self.countdown_group.hide()
        self.countdown_remaining = 0.0

    def _refresh_countdown_widgets(self):
        minutes = int(self.countdown_remaining // 60)
        seconds = self.countdown_remaining % 60
        self.countdown_label.setText(f"{minutes:02d}:{seconds:05.2f}" if minutes > 0 else f"{seconds:.1f}s")
        ratio = (self.countdown_remaining / self.countdown_total) if self.countdown_total > 0 else 0.0
        self.countdown_progress.setValue(max(0, min(1000, int(round(ratio * 1000)))))

    def update_countdown(self):
        if self._countdown_last_tick is not None:
            now = time.monotonic()
            self.countdown_remaining = max(0.0, self.countdown_remaining - max(0.0, now - self._countdown_last_tick))
            self._countdown_last_tick = now
        if self.countdown_remaining <= 0:
            self.stop_countdown()
            return
        self._refresh_countdown_widgets()

    def show_next_operation(self, operation_text):
        if operation_text:
            self.next_operation_group.show()
            self.next_operation_label.setPlainText(operation_text)
        else:
            self.next_operation_group.hide()

    def hide_next_operation(self):
        self.next_operation_group.hide()

    def connect_theme_signals(self):
        try:
            from gui.theme_manager import safe_connect_theme
            safe_connect_theme(self, self.on_theme_changed, apply_immediately=True)
        except (ImportError, RuntimeError):
            pass

    def on_theme_changed(self, theme_name):
        try:
            from gui.theme_manager import theme_manager
            accent = theme_manager.get_color("accent")
            danger = theme_manager.get_color("danger")
            self.countdown_label.setStyleSheet(f"color: {accent};")
            self.next_operation_label.setStyleSheet("")
            self.execution_status_label.setStyleSheet("")
            if self.execution_status_label.text() == "执行中":
                self.execution_status_label.setStyleSheet(f"background-color: {theme_manager.get_color('accent_soft')}; color: {accent}; padding: 4px 10px; border-radius: 10px;")
            elif self.execution_status_label.text() == "已暂停":
                self.execution_status_label.setStyleSheet(f"background-color: {theme_manager.get_color('surface_alt')}; color: {theme_manager.get_color('warning')}; padding: 4px 10px; border-radius: 10px;")
            else:
                self.execution_status_label.setStyleSheet(f"background-color: {theme_manager.get_color('surface_alt')}; color: {theme_manager.get_color('text_muted')}; padding: 4px 10px; border-radius: 10px;")
        except ImportError:
            pass
