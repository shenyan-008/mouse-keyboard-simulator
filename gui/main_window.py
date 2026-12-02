#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""主窗口 GUI 界面。"""

import json
import os
import sys
from datetime import datetime
from PyQt5.QtWidgets import QMainWindow, QWidget, QVBoxLayout, QTabWidget, QMessageBox, QApplication, QSplitter, QShortcut, QFileDialog, QScrollArea, QFrame
from PyQt5.QtCore import QEvent, QItemSelectionModel, Qt, QTimer
from PyQt5.QtGui import QIcon, QKeySequence

from gui.step_manager import StepManagerWidget
from gui.simple_control_panel import SimpleControlPanel
from gui.save_scheduler import SaveScheduler
from core.automation_engine import AutomationEngine
from core.config_manager import ConfigManager
from core.global_hotkey_listener import GlobalHotkeyListener
from core.shortcut_manager import DEFAULT_SHORTCUTS, display_shortcut, normalize_mapping, qt_sequence_string, validate_shortcuts
from gui.theme_manager import theme_manager, safe_connect_theme, get_theme_manager
from gui.shortcut_dialog import ShortcutConfigDialog, _is_cocoa_platform
from core.version import APP_TITLE, APP_VERSION


def _resource_path(name):
    """资源文件路径：源码运行时在程序目录，打包后优先取 PyInstaller 解包目录。"""
    bundle_dir = getattr(sys, "_MEIPASS", None)
    if bundle_dir:
        return os.path.join(bundle_dir, name)
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), name)


class MainWindow(QMainWindow):
    def __init__(self, config_manager=None):
        super().__init__()
        self.config_manager = config_manager if config_manager is not None else ConfigManager()
        self.automation_engine = AutomationEngine()
        self.user_adjusted_splitter = False
        self.user_adjusted_step_splitter = False
        self._shortcut_dialog = None
        self._handling_unsaved_click = False
        self._loading_config = False
        self._save_scheduler = SaveScheduler(self)
        self.shortcut_mapping = normalize_mapping(DEFAULT_SHORTCUTS)
        self.global_hotkey_listener = GlobalHotkeyListener(self.shortcut_mapping)

        self.init_ui()
        self.connect_automation_signals()
        self.connect_theme_signals()
        self.connect_hotkey_signals()
        if hasattr(self.config_manager, "config_error"):
            self.config_manager.config_error.connect(self.on_config_error)
        self.apply_initial_theme()
        self.load_config()
        global_shortcuts_active = self.global_hotkey_listener.start_listening(self.shortcut_mapping)
        self._set_local_shortcuts_enabled(not global_shortcuts_active)
        self._handling_unsaved_click = False
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)

    def init_ui(self):
        self.setWindowTitle(f"{APP_TITLE} v{APP_VERSION}")
        width, height = 1440, 860
        pos_x, pos_y = 80, 60
        app = QApplication.instance()
        screen = app.primaryScreen() if app is not None else None
        if screen is not None:
            avail = screen.availableGeometry()
            dpi_scale = max(1.0, float(screen.logicalDotsPerInch() or 96.0) / 96.0)
            target_w = int(round(1440 * min(dpi_scale, 1.85)))
            target_h = int(round(860 * min(dpi_scale, 1.85)))
            if avail.width() > 0 and avail.height() > 0:
                width = min(target_w, max(960, avail.width() - 80))
                height = min(target_h, max(640, avail.height() - 100))
                pos_x = avail.x() + max(0, (avail.width() - width) // 2)
                pos_y = avail.y() + max(0, (avail.height() - height) // 2)
        self.setGeometry(pos_x, pos_y, width, height)
        icon_path = _resource_path('app_icon.ico')
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))

        central_widget = QWidget()
        central_widget.setObjectName("PanelCard")
        self.setCentralWidget(central_widget)

        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(14, 14, 14, 14)
        main_layout.setSpacing(10)

        self.main_splitter = QSplitter(Qt.Horizontal)
        self.main_splitter.setHandleWidth(8)
        main_layout.addWidget(self.main_splitter)

        self.create_control_panel(self.main_splitter)
        self.create_step_panel(self.main_splitter)
        self.main_splitter.setSizes([360, 1160])
        self.main_splitter.splitterMoved.connect(self.on_main_splitter_moved)

        self.statusBar().showMessage("就绪")
        self.create_menu_bar()
        self.setup_global_shortcuts()

    def create_control_panel(self, parent):
        self.control_panel = SimpleControlPanel()
        self.control_panel.start_execution.connect(self.start_execution)
        self.control_panel.stop_execution.connect(self.stop_execution)
        self.control_panel.pause_execution.connect(self.pause_execution)
        self.control_panel.configure_shortcuts.connect(self.configure_shortcuts)
        self.control_scroll = QScrollArea()
        self.control_scroll.setWidgetResizable(True)
        self.control_scroll.setFrameShape(QFrame.NoFrame)
        self.control_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.control_scroll.setWidget(self.control_panel)
        parent.addWidget(self.control_scroll)

    def create_step_panel(self, parent):
        step_widget = QWidget()
        step_widget.setObjectName("PanelCard")
        step_layout = QVBoxLayout(step_widget)
        step_layout.setContentsMargins(12, 12, 12, 12)
        step_layout.setSpacing(10)

        tab_widget = QTabWidget()
        if sys.platform != "darwin":
            tab_widget.setDocumentMode(True)
        self.step_manager = StepManagerWidget(self.config_manager)
        tab_widget.addTab(self.step_manager, "步骤管理")
        self.step_manager.step_modified.connect(self.on_steps_changed)
        self.step_manager.step_list_changed.connect(self.on_step_list_changed)

        step_layout.addWidget(tab_widget)
        parent.addWidget(step_widget)

    def connect_automation_signals(self):
        self.automation_engine.execution_started.connect(self.on_execution_started)
        self.automation_engine.execution_finished.connect(self.on_execution_finished)
        self.automation_engine.execution_paused.connect(self.on_execution_paused)
        self.automation_engine.execution_resumed.connect(self.on_execution_resumed)
        self.automation_engine.execution_error.connect(self.on_execution_error)
        self.automation_engine.step_started.connect(self.on_step_started)
        self.automation_engine.step_executed.connect(self.on_step_executed)
        self.automation_engine.progress_updated.connect(self.on_progress_updated)
        self.automation_engine.loop_progress_updated.connect(self.on_loop_progress_updated)
        self.automation_engine.countdown_started.connect(self.on_countdown_started)
        self.automation_engine.countdown_stopped.connect(self.on_countdown_stopped)
        self.automation_engine.next_operation_preview.connect(self.on_next_operation_preview)

    def connect_theme_signals(self):
        safe_connect_theme(self, self.on_theme_changed, apply_immediately=False)

    def connect_hotkey_signals(self):
        self.global_hotkey_listener.action_requested.connect(self.on_shortcut_requested)

    def apply_initial_theme(self):
        get_theme_manager().apply_theme()

    def on_config_error(self, message):
        self.statusBar().showMessage(f"配置提示: {message}", 5000)

    def on_theme_changed(self, theme_name):
        manager = get_theme_manager()
        self.statusBar().showMessage(f"已切换到{manager.get_current_theme_name()}", 2000)
        if theme_name == "dark":
            self.theme_action.setText('切换到亮色模式(&T)')
        else:
            self.theme_action.setText('切换到黑夜模式(&T)')

    def toggle_theme(self):
        get_theme_manager().switch_theme()

    @staticmethod
    def _is_widget_within(widget, ancestor):
        current = widget if isinstance(widget, QWidget) else None
        while current is not None:
            if current is ancestor:
                return True
            current = current.parentWidget()
        return False

    def eventFilter(self, watched, event):
        if (event.type() == QEvent.MouseButtonPress
                and not self._handling_unsaved_click
                and hasattr(self, 'step_manager')
                and isinstance(watched, QWidget)
                and self._is_widget_within(watched, self)):
            detail_panel = self.step_manager.step_detail_panel
            detail_position = detail_panel.mapFromGlobal(event.globalPos())
            inside_detail = detail_panel.rect().contains(detail_position)
            clicked_widget = QApplication.widgetAt(event.globalPos()) or watched
            popup_from_detail = (
                clicked_widget.window() is not self
                and bool(clicked_widget.window().windowFlags() & Qt.Popup)
                and self._is_widget_within(QApplication.focusWidget(), detail_panel)
            )
            if (not inside_detail
                    and not popup_from_detail
                    and detail_panel.has_unsaved_changes()):
                self._handling_unsaved_click = True
                try:
                    self.step_manager.resolve_unsaved_changes_before_leaving()
                finally:
                    self._handling_unsaved_click = False
        return super().eventFilter(watched, event)

    def create_menu_bar(self):
        menubar = self.menuBar()
        if sys.platform == "darwin":
            menubar.setNativeMenuBar(False)
        file_menu = menubar.addMenu('文件(&F)')
        new_action = file_menu.addAction('新建(&N)')
        new_action.setShortcut('Ctrl+N')
        new_action.triggered.connect(self.new_project)
        open_action = file_menu.addAction('导入项目(&O)...')
        open_action.setShortcut('Ctrl+O')
        open_action.triggered.connect(self.open_project)
        export_action = file_menu.addAction('导出当前步骤(&E)...')
        export_action.triggered.connect(self.export_project)
        self.save_action = file_menu.addAction('保存(&S)')
        self.save_action.setShortcut('Ctrl+S')
        self.save_action.triggered.connect(self.save_project)
        file_menu.addSeparator()
        exit_action = file_menu.addAction('退出(&X)')
        exit_action.setShortcut('Alt+F4')
        exit_action.triggered.connect(self.close)

        edit_menu = menubar.addMenu('编辑(&E)')
        self.undo_action = edit_menu.addAction('撤销(&U)')
        self.undo_action.setShortcut('Ctrl+Z')
        self.undo_action.triggered.connect(self.step_manager.undo)
        self.undo_action.setEnabled(False)
        self.redo_action = edit_menu.addAction('重做(&R)')
        self.redo_action.setShortcut('Ctrl+Y')
        self.redo_action.triggered.connect(self.step_manager.redo)
        self.redo_action.setEnabled(False)
        self.step_manager.undo_stack.canUndoChanged.connect(self.undo_action.setEnabled)
        self.step_manager.undo_stack.canRedoChanged.connect(self.redo_action.setEnabled)
        edit_menu.addSeparator()
        self.auto_save_action = edit_menu.addAction('自动保存配置(&A)')
        self.auto_save_action.setCheckable(True)
        self.auto_save_action.setChecked(True)
        self.auto_save_action.triggered.connect(self.toggle_auto_save)
        edit_menu.addSeparator()
        shortcuts_action = edit_menu.addAction('自定义快捷键...')
        shortcuts_action.triggered.connect(self.configure_shortcuts)

        config_menu = menubar.addMenu('配置(&C)')
        save_config_action = config_menu.addAction('保存配置(&S)')
        save_config_action.setShortcut('Ctrl+Shift+S')
        save_config_action.triggered.connect(self.save_config)
        load_config_action = config_menu.addAction('加载配置(&L)')
        load_config_action.setShortcut('Ctrl+Shift+L')
        load_config_action.triggered.connect(self.load_config)
        restore_config_action = config_menu.addAction('恢复上一版配置(&B)')
        restore_config_action.triggered.connect(self.restore_previous_config)
        config_menu.addSeparator()
        reset_layout_action = config_menu.addAction('重置窗口布局(&W)')
        reset_layout_action.setShortcut('Ctrl+Shift+W')
        reset_layout_action.triggered.connect(self.reset_window_layout)
        reset_config_action = config_menu.addAction('重置配置(&R)')
        reset_config_action.triggered.connect(self.reset_config)
        config_menu.addSeparator()
        self.theme_action = config_menu.addAction('切换到黑夜模式(&T)')
        self.theme_action.setShortcut('Ctrl+T')
        self.theme_action.triggered.connect(self.toggle_theme)

        help_menu = menubar.addMenu('帮助(&H)')
        help_menu.addAction('关于(&A)').triggered.connect(self.show_about)

    def setup_global_shortcuts(self):
        self._local_shortcuts = {}
        cocoa = _is_cocoa_platform()
        for action, attribute in (
                ("start", "start_shortcut"), ("stop", "stop_shortcut"),
                ("pause", "pause_shortcut"), ("emergency_stop", "escape_shortcut")):
            shortcut = QShortcut(
                QKeySequence(qt_sequence_string(self.shortcut_mapping[action], cocoa_platform=cocoa)),
                self,
            )
            shortcut.setContext(Qt.ApplicationShortcut)
            shortcut.setAutoRepeat(False)
            shortcut.activated.connect(lambda action=action: self.on_shortcut_triggered(action))
            self._local_shortcuts[action] = shortcut
            setattr(self, attribute, shortcut)
        self._shortcut_health_timer = QTimer(self)
        self._shortcut_health_timer.timeout.connect(self._check_shortcut_health)
        self._shortcut_health_timer.start(500)

    def _set_local_shortcuts_enabled(self, enabled):
        for action, shortcut in self._local_shortcuts.items():
            allow_capture = self._shortcut_dialog is None or (
                self._execution_active() and action in {"stop", "emergency_stop"})
            shortcut.setEnabled(bool(enabled and allow_capture))

    def _check_shortcut_health(self):
        self._set_local_shortcuts_enabled(not self.global_hotkey_listener.check_health())

    def _set_shortcut_keys(self, mapping):
        cocoa = _is_cocoa_platform()
        for action, shortcut in self._local_shortcuts.items():
            shortcut.setKey(QKeySequence(qt_sequence_string(mapping[action], cocoa_platform=cocoa)))

    def _execution_active(self):
        thread = getattr(self.automation_engine, "execution_thread", None)
        return self.automation_engine.is_running or bool(thread and thread.is_alive())

    def _planned_loop_count(self):
        settings = self.control_panel.get_execution_settings()
        if not settings.get("loop_execution"):
            return 1
        return None if settings.get("infinite_loop") else settings.get("loop_count", 1)

    @staticmethod
    def _format_shortcut_conflicts(conflicts):
        messages = []
        for conflict in conflicts:
            shortcut = display_shortcut(conflict["shortcut"])
            if conflict["kind"] == "duplicate":
                messages.append(f"{shortcut} 同时分配给多个控制动作")
            elif conflict["kind"] == "application":
                messages.append(f"{shortcut} 已被程序或系统快捷键占用")
            else:
                scope = conflict.get("list_name", "当前列表")
                messages.append(
                    f"{scope}：{shortcut} 与步骤 {conflict['step_index'] + 1}"
                    f"（{conflict['description']}）冲突")
        return "\n".join(messages)

    def _shortcut_conflicts(self, mapping, steps, loop_count):
        normalized, conflicts = validate_shortcuts(mapping, steps, loop_count)
        if self._execution_active():
            _, active = validate_shortcuts(
                normalized, self.automation_engine.steps, self.automation_engine.loop_count)
            for conflict in active:
                if conflict["kind"] == "step":
                    conflict["list_name"] = "正在执行的任务"
                    conflicts.append(conflict)
        return normalized, conflicts

    def apply_shortcuts(self, mapping, persist=False, check_steps=True):
        """整个候选表验证成功才重绑；任何失败保留旧映射和显示。"""
        previous = dict(self.shortcut_mapping)
        try:
            steps = self.step_manager.get_all_steps() if check_steps else []
            normalized, conflicts = self._shortcut_conflicts(
                mapping, steps, self._planned_loop_count())
            if conflicts:
                raise ValueError(self._format_shortcut_conflicts(conflicts))
            # 查询其他列表只提示，不修改/禁止其他尚未执行的工作流。
            other_conflicts = []
            if persist:
                for name, other_steps in self.config_manager.read_step_lists().items():
                    if name == self.step_manager.current_step_list_name:
                        continue
                    _, items = validate_shortcuts(normalized, other_steps, None)
                    for item in items:
                        if item["kind"] == "step":
                            item["list_name"] = name
                            other_conflicts.append(item)
            self.global_hotkey_listener.set_shortcuts(normalized)
            self._set_shortcut_keys(normalized)
            if persist and not self.config_manager.save_shortcuts(normalized):
                raise OSError("保存失败，原配置和快捷键均保留")
            self.shortcut_mapping = normalized
            self.control_panel.update_shortcuts(normalized)
            if other_conflicts:
                QMessageBox.information(self, "其他列表存在快捷键冲突",
                                        self._format_shortcut_conflicts(other_conflicts))
            self.statusBar().showMessage("快捷键已更新", 2000)
            return True
        except (ValueError, TypeError, OSError, RuntimeError) as exc:
            self.global_hotkey_listener.set_shortcuts(previous)
            self._set_shortcut_keys(previous)
            self.shortcut_mapping = previous
            self.control_panel.update_shortcuts(previous)
            if self._shortcut_dialog is not None:
                self._shortcut_dialog.hint.setText(str(exc))
            else:
                QMessageBox.warning(self, "快捷键未修改", str(exc))
            return False

    def configure_shortcuts(self):
        if self._shortcut_dialog is not None:
            self._shortcut_dialog.raise_()
            return
        dialog = ShortcutConfigDialog(
            self.shortcut_mapping, self,
            apply_callback=lambda values: self.apply_shortcuts(values, persist=True),
            stop_callback=self.stop_execution)
        self._shortcut_dialog = dialog
        active = self._execution_active()
        allowed = {"stop", "emergency_stop"} if active else set()
        if active:
            dialog.hint.setText(
                "运行中仍可使用旧停止/紧急停止键，或点击停止执行。保存后新键立即生效。")
        self.global_hotkey_listener.suspend_events(allowed)
        self._set_local_shortcuts_enabled(not self.global_hotkey_listener.is_running)
        try:
            dialog.exec_()
        finally:
            self._shortcut_dialog = None
            self.global_hotkey_listener.resume_events()
            self._check_shortcut_health()
            dialog.deleteLater()

    def on_shortcut_requested(self, action, revision):
        if revision == self.global_hotkey_listener.revision:
            self.on_shortcut_triggered(action)

    def on_shortcut_triggered(self, action):
        if self._shortcut_dialog is not None and action not in {"stop", "emergency_stop"}:
            return
        handlers = {
            "start": self.start_execution, "stop": self.stop_execution,
            "pause": self.pause_execution, "emergency_stop": self.emergency_stop,
        }
        if action in handlers:
            handlers[action]()

    def emergency_stop(self):
        self.stop_execution()
        self.statusBar().showMessage("紧急停止执行")

    def on_global_f5_pressed(self):
        self.start_execution()

    def on_global_f6_pressed(self):
        self.stop_execution()

    def on_global_f7_pressed(self):
        self.pause_execution()

    def on_global_escape_pressed(self):
        self.emergency_stop()

    def start_execution(self):
        if self._execution_active():
            self.statusBar().showMessage("程序已经在执行中", 2000)
            return
        if hasattr(self, 'step_manager') and self.step_manager.step_detail_panel.has_unsaved_changes():
            self.step_manager.apply_current_step_changes()
        steps = self.step_manager.get_all_steps()
        if not steps:
            QMessageBox.warning(self, "警告", "没有可执行的步骤！")
            return
        _, conflicts = validate_shortcuts(self.shortcut_mapping, steps, self._planned_loop_count())
        if conflicts:
            QMessageBox.warning(self, "快捷键冲突", self._format_shortcut_conflicts(conflicts))
            self.statusBar().showMessage("存在快捷键冲突，未开始执行", 4000)
            return
        settings = self.control_panel.get_execution_settings()
        if hasattr(self.automation_engine, 'set_execution_settings'):
            self.automation_engine.set_execution_settings(settings)
        self.automation_engine.set_steps(steps)
        success = self.automation_engine.start_execution()
        if success:
            self.control_panel.update_button_states(True, False)
            self.control_panel.update_execution_progress(0, len(steps))
            self.statusBar().showMessage("正在执行...")
        else:
            self.statusBar().showMessage("执行启动失败", 3000)

    def stop_execution(self):
        if not self._execution_active():
            self.statusBar().showMessage("程序未在执行中", 2000)
            return
        if self.automation_engine.stop_execution():
            self.statusBar().showMessage("正在停止执行...")

    def pause_execution(self):
        status = self.automation_engine.get_execution_status()
        if not self._execution_active() or status.get("stop_requested"):
            self.statusBar().showMessage("程序未在执行中", 2000)
            return
        was_paused = self.automation_engine.is_paused_state()
        self.automation_engine.toggle_pause()
        is_paused = self.automation_engine.is_paused_state()
        self.control_panel.update_button_states(True, is_paused)
        self.statusBar().showMessage("已暂停执行" if (not was_paused and is_paused) else "继续执行...")

    def on_execution_started(self):
        self.statusBar().showMessage("开始执行自动化操作...")

    def on_execution_finished(self):
        self.control_panel.update_button_states(False, False)
        self.control_panel.update_execution_progress(0, 0)
        self.control_panel.update_loop_progress(0, 0)
        self.control_panel.stop_countdown()
        self.control_panel.hide_next_operation()
        self.step_manager.clear_execution_highlight()
        status = self.automation_engine.last_execution_status
        messages = {
            "completed": "自动化操作执行完成",
            "cancelled": "已停止执行",
            "failed": "自动化操作执行失败",
        }
        self.statusBar().showMessage(messages.get(status, "自动化操作已结束"))
        try:
            QApplication.beep()
        except Exception:
            pass

    def on_execution_paused(self):
        self.control_panel.pause_countdown()
        self.statusBar().showMessage("执行已暂停")

    def on_execution_resumed(self):
        self.control_panel.resume_countdown()
        self.statusBar().showMessage("执行已恢复")

    def on_execution_error(self, error_message):
        self.control_panel.update_button_states(False, False)
        self.control_panel.update_execution_progress(0, 0)
        self.control_panel.update_loop_progress(0, 0)
        self.control_panel.stop_countdown()
        self.control_panel.hide_next_operation()
        self.step_manager.clear_execution_highlight()
        text = str(error_message or "")
        lines = text.splitlines()
        first_line = lines[0] if lines else "未知错误"
        self.statusBar().showMessage(f"执行错误: {first_line[:140]}")
        msg_box = QMessageBox(self)
        try:
            msg_box.setIcon(QMessageBox.Critical)
            msg_box.setWindowTitle("执行错误")
            if len(lines) > 10 or len(text) > 500:
                preview_lines = "\n".join(lines[:10])
                msg_box.setText(
                    f"执行过程中发生错误:\n{preview_lines}\n\n"
                    "（问题条目较多，可点击下方「显示详细信息」滚动查看完整汇总）"
                )
                msg_box.setDetailedText(text)
            else:
                msg_box.setText(f"执行过程中发生错误:\n{text}")
            msg_box.exec_()
        finally:
            msg_box.deleteLater()

    def on_step_started(self, step_index, step_data):
        step_number = step_index + 1
        description = step_data.get("description", f"步骤 {step_number}")
        self.statusBar().showMessage(f"正在执行 [{step_number:02d}]: {description}")
        self.step_manager.highlight_executing_step(step_index)

    def on_step_executed(self, step_index, step_data):
        step_number = step_index + 1
        description = step_data.get("description", f"步骤 {step_number}")
        self.statusBar().showMessage(f"已执行 [{step_number:02d}]: {description}")

    def on_progress_updated(self, current_step, total_steps):
        self.control_panel.update_execution_progress(current_step, total_steps)
        if total_steps > 0:
            progress_percent = int(((current_step + 1) / total_steps) * 100)
            self.statusBar().showMessage(f"执行进度: {current_step + 1}/{total_steps} ({progress_percent}%)")

    def on_loop_progress_updated(self, current_loop, total_loops):
        self.control_panel.update_loop_progress(current_loop, total_loops)

    def on_countdown_started(self, duration_seconds):
        self.control_panel.start_countdown(duration_seconds)
        self.statusBar().showMessage(f"循环间隔倒计时: {duration_seconds:.1f}秒")

    def on_countdown_stopped(self):
        self.control_panel.stop_countdown()

    def on_next_operation_preview(self, preview_text):
        self.control_panel.show_next_operation(preview_text)

    def save_config(self):
        if hasattr(self, 'step_manager'):
            if self.step_manager.step_detail_panel.has_unsaved_changes():
                self.step_manager.apply_current_step_changes()
            if not self.step_manager.save_current_steps():
                self.statusBar().showMessage("步骤列表保存失败，配置未完成保存", 3000)
                return False
        config = self.config_manager.load_config()
        config.setdefault('ui', {})['auto_save'] = self.auto_save_action.isChecked()
        config['auto_save'] = self.auto_save_action.isChecked()  # 旧格式兼容
        config['steps'] = self.step_manager.get_all_steps() if hasattr(self, 'step_manager') else []
        current_theme = get_theme_manager().current_theme
        config.setdefault('ui', {})['theme'] = current_theme
        config['theme'] = current_theme  # 旧格式兼容
        if hasattr(self, 'step_manager'):
            config['current_step_list'] = self.step_manager.current_step_list_name
        config.setdefault('ui', {})['shortcuts'] = dict(self.shortcut_mapping)
        if not self.config_manager.save_config(config):
            self.statusBar().showMessage("配置保存失败，原配置已保留", 3000)
            return False
        if hasattr(self, 'step_manager'):
            self.step_manager._steps_have_been_modified = False
        self.statusBar().showMessage("配置已保存")
        return True

    def load_config(self):
        self._loading_config = True
        try:
            config = self.config_manager.load_config()
            if config:
                ui_config = config.get('ui', {})
                self.auto_save_action.setChecked(
                    ui_config.get('auto_save', config.get('auto_save', True)))
                configured_shortcuts = config.get('ui', {}).get('shortcuts', DEFAULT_SHORTCUTS)
                self.apply_shortcuts(configured_shortcuts, persist=False, check_steps=False)
                if hasattr(self, 'step_manager'):
                    self.step_manager._suspend_config_writes = True
                    try:
                        last_step_list = self.config_manager.get_current_step_list_name()
                        self.step_manager.refresh_step_list_selector(suspend_signals=True)
                        if last_step_list:
                            step_lists = self.config_manager.get_step_lists()
                            if last_step_list in step_lists:
                                self.step_manager.step_list_selector.setCurrentText(last_step_list)
                                self.step_manager.current_step_list_name = last_step_list
                                self.step_manager.load_steps(self.config_manager.get_step_list(last_step_list))
                                self.statusBar().showMessage(f"已加载步骤列表: {last_step_list}")
                            elif step_lists:
                                first_list = list(step_lists.keys())[0]
                                self.step_manager.step_list_selector.setCurrentText(first_list)
                                self.step_manager.current_step_list_name = first_list
                                self.step_manager.load_steps(self.config_manager.get_step_list(first_list))
                                self.config_manager.set_current_step_list(first_list, persist=False)
                                self.statusBar().showMessage(f"已加载步骤列表: {first_list}")
                        step_lists = self.config_manager.get_step_lists()
                        if not step_lists and config.get('steps'):
                            self.step_manager.load_steps(config.get('steps', []))
                            self.statusBar().showMessage("已加载旧格式步骤配置")
                        self.step_manager.reset_undo_history()
                    finally:
                        self.step_manager._suspend_config_writes = False
                saved_theme = ui_config.get('theme', config.get('theme', 'light'))
                tm = get_theme_manager()
                if saved_theme != tm.current_theme:
                    tm.switch_theme(saved_theme)
                if not self.statusBar().currentMessage():
                    self.statusBar().showMessage("配置已加载")
        finally:
            self._loading_config = False

    def restore_previous_config(self):
        """用单份 .bak 恢复主配置；恢复前当前内容会写入 .bak。"""
        backups = self.config_manager.list_config_backups()
        if not backups:
            QMessageBox.information(self, "恢复上一版配置", "没有可用的上一版配置备份。")
            return
        latest = backups[0]
        try:
            stamp = datetime.fromtimestamp(os.path.getmtime(latest)).strftime('%Y-%m-%d %H:%M:%S')
        except OSError:
            stamp = "未知时间"
        reply = QMessageBox.question(
            self, "恢复上一版配置",
            f"确定要用上一版备份恢复主配置吗？\n\n备份文件: {os.path.basename(latest)}\n备份时间: {stamp}\n\n当前配置会先写入同名 .bak 保留。",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply != QMessageBox.Yes:
            return
        if self.config_manager.restore_config_backup(latest):
            self.load_config()
            self.statusBar().showMessage("已恢复上一版配置")
        else:
            QMessageBox.warning(self, "恢复失败", "上一版配置恢复失败，当前配置未改变。")

    def reset_window_layout(self):
        reply = QMessageBox.question(self, "确认", "确定要重置窗口布局到默认比例吗？", QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            self.user_adjusted_splitter = False
            if hasattr(self, 'step_manager'):
                self.step_manager.user_adjusted_splitter = False
            self.update_splitter_proportions()
            self.statusBar().showMessage("窗口布局已重置为默认比例")

    def reset_config(self):
        reply = QMessageBox.question(
            self, "确认",
            "确定要重置所有配置为默认值吗？\n\n当前主配置会自动保留到上一版 .bak 备份。",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            if self.config_manager.reset_config():
                self.load_config()
                self.statusBar().showMessage("配置已重置为默认值")
            else:
                QMessageBox.warning(self, "重置失败", "配置重置失败，原配置已保留。")

    def new_project(self):
        reply = QMessageBox.question(self, "确认", "确定要新建项目吗？当前未保存的更改将丢失。", QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            self.step_manager.clear_steps()
            self.statusBar().showMessage("新建项目")

    def import_steps_from_file(self, file_path):
        """从外部 JSON 文件导入步骤列表（支持步骤列表文件或含 steps 字段的项目文件）。"""
        with open(file_path, "r", encoding="utf-8-sig") as stream:
            data = json.load(stream)
        if isinstance(data, list):
            steps = data
        elif isinstance(data, dict) and isinstance(data.get("steps"), list):
            steps = data["steps"]
        else:
            raise ValueError("JSON 文件中缺少有效的 steps 列表")
        if not all(isinstance(step, dict) for step in steps):
            raise ValueError("步骤列表中包含非对象条目")
        before = self.step_manager.get_all_steps()
        self.step_manager.load_steps(steps)
        self.step_manager._steps_have_been_modified = True
        self.step_manager._record_step_change(before)
        if self.step_manager.step_list.count() > 0:
            self.step_manager.step_list.setCurrentRow(0, QItemSelectionModel.ClearAndSelect)
        return len(steps)

    def open_project(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "导入步骤项目", "", "JSON 配置文件 (*.json);;所有文件 (*.*)"
        )
        if not file_path:
            return
        try:
            count = self.import_steps_from_file(file_path)
            self.statusBar().showMessage(f"已从 {os.path.basename(file_path)} 导入 {count} 个步骤", 4000)
        except Exception as exc:
            QMessageBox.warning(self, "导入失败", f"无法导入文件：\n{exc}")

    def export_steps_to_file(self, file_path):
        """将当前步骤列表以事务安全方式导出为独立 JSON 文件。"""
        if hasattr(self, 'step_manager') and self.step_manager.step_detail_panel.has_unsaved_changes():
            self.step_manager.apply_current_step_changes()
        steps = self.step_manager.get_all_steps()
        payload = {
            "version": APP_VERSION,
            "list_name": self.step_manager.current_step_list_name,
            "exported_at": datetime.now().isoformat(),
            "steps": steps,
        }
        from core.config_transaction import save_json
        save_json(file_path, payload)
        return len(steps)

    def export_project(self):
        default_name = f"{self.step_manager.current_step_list_name or 'steps'}.json"
        file_path, _ = QFileDialog.getSaveFileName(
            self, "导出当前步骤列表", default_name, "JSON 配置文件 (*.json);;所有文件 (*.*)"
        )
        if not file_path:
            return
        try:
            count = self.export_steps_to_file(file_path)
            self.statusBar().showMessage(f"已导出 {count} 个步骤到 {os.path.basename(file_path)}", 4000)
        except Exception as exc:
            QMessageBox.warning(self, "导出失败", f"无法导出文件：\n{exc}")

    def save_project(self):
        current_step_applied = False
        if hasattr(self, 'step_manager'):
            current_step_applied = self.step_manager.apply_current_step_changes()
        saved = self.save_config()
        if saved and current_step_applied:
            self.statusBar().showMessage("当前步骤修改和配置已保存", 3000)
        return saved

    def show_about(self):
        QMessageBox.about(self, "关于", f"{APP_TITLE} v{APP_VERSION}\n\n一个功能强大的自动化工具，支持鼠标和键盘操作的录制与回放。\n\n功能特性：\n• 支持所有鼠标点击事件\n• 支持所有键盘按钮及组合键\n• 可视化步骤管理\n• 屏幕位置选择\n• 配置保存与加载")

    def toggle_auto_save(self):
        self.statusBar().showMessage(f"自动保存: {'开启' if self.auto_save_action.isChecked() else '关闭'}")

    def on_steps_changed(self):
        self.control_panel.update_execution_progress(0, len(self.step_manager.get_all_steps()))
        if self._loading_config:
            return
        if self.auto_save_action.isChecked():
            self._save_scheduler.schedule(self.auto_save_current_step_list)

    def on_step_list_changed(self, list_name):
        self.statusBar().showMessage(f"已切换到步骤列表: {list_name}")
        self.control_panel.update_execution_progress(0, len(self.step_manager.get_all_steps()))
        if self._loading_config:
            return
        if self.auto_save_action.isChecked():
            self._save_scheduler.schedule(self.save_config)

    def auto_save_current_step_list(self):
        if self._loading_config:
            return
        if hasattr(self, 'step_manager') and self.step_manager.current_step_list_name and hasattr(self.step_manager, '_steps_have_been_modified') and self.step_manager._steps_have_been_modified:
            current_steps = self.step_manager.get_all_steps()
            success = self.config_manager.save_step_list(self.step_manager.current_step_list_name, current_steps)
            if success:
                self.step_manager._steps_have_been_modified = False
            else:
                self.statusBar().showMessage("自动保存失败", 2000)

    def on_main_splitter_moved(self, pos, index):
        self.user_adjusted_splitter = True

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, 'main_splitter') and self.main_splitter.width() > 0:
            QTimer.singleShot(50, self.update_splitter_proportions)

    def update_splitter_proportions(self):
        if not hasattr(self, 'main_splitter'):
            return
        total_width = self.main_splitter.width()
        if total_width <= 0:
            return
        if not self.user_adjusted_splitter:
            hint_w = self.control_panel.sizeHint().width() + 24 if hasattr(self, "control_panel") else 390
            control_width = min(max(390, hint_w), max(320, total_width * 28 // 100))
            step_width = total_width - control_width
            self.main_splitter.setSizes([control_width, step_width])
        if hasattr(self, 'step_manager'):
            QTimer.singleShot(10, self.step_manager.update_splitter_proportions)

    def closeEvent(self, event):
        self._shortcut_health_timer.stop()
        # 退出前优先停止正在运行的自动化线程并等待收尾，避免长按中途关窗导致系统卡键
        if self._execution_active():
            self.automation_engine.stop_execution()
            thread = getattr(self.automation_engine, "execution_thread", None)
            if thread is not None and thread.is_alive():
                thread.join(timeout=2.0)
        app = QApplication.instance()
        if app is not None:
            app.removeEventFilter(self)
        if hasattr(self, 'global_hotkey_listener'):
            self.global_hotkey_listener.stop_listening()
        if self._save_scheduler is not None:
            self._save_scheduler.flush()
        if self.auto_save_action.isChecked():
            self.save_config()
        event.accept()
