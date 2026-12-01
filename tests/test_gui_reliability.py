"""GUI 编辑器可靠性、保存状态一致、批量编辑、导入导出、关窗停线程与主题生命周期测试（离屏 + tmp_path）。"""

import json
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from unittest.mock import patch

import pytest
from PyQt5.QtWidgets import QApplication

from core.config_manager import ConfigManager
from core.global_hotkey_listener import GlobalHotkeyListener
from core.random_text_engine import RandomTextType
from gui.keyboard_control import KeyboardControlWidget
from gui.main_window import MainWindow
from gui.mouse_control import MouseControlWidget
from gui.step_detail_panel import StepDetailPanel
from gui.step_editor import StepEditorDialog
from gui.step_item import StepItem
from gui.text_control import TextControlWidget


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _make_window(tmp_path):
    cm = ConfigManager(str(tmp_path / "config.json"), str(tmp_path / "configs"))
    with patch.object(GlobalHotkeyListener, "start_listening", return_value=False):
        win = MainWindow(config_manager=cm)
    win.auto_save_action.setChecked(False)
    return win


def test_random_text_type_roundtrip_does_not_reset_to_number(app):
    widget = TextControlWidget()
    try:
        step = {
            "type": "text",
            "text": "",
            "use_random": True,
            "random_config": {"text_type": "english_name", "length": 3},
            "simulate_typing": True,
            "auto_enter": True,
            "text_interval": 0.1,
        }
        widget.set_step_data(step)
        assert widget.random_type_combo.currentData() == RandomTextType.ENGLISH_NAME
        out = widget.get_step_data()
        assert out["random_config"]["text_type"] == "english_name"
        assert out["random_config"]["length"] == 3
    finally:
        widget.deleteLater()


def test_step_editor_dialog_preserves_increment_config(app):
    original = {
        "type": "mouse",
        "action": "左键单击",
        "x": 100,
        "y": 200,
        "enabled": True,
        "increment_config": {"enabled": True, "mouse": {"x_offset": 15, "y_offset": -5}},
    }
    dialog = StepEditorDialog(original)
    try:
        edited = dialog.get_step_data()
        assert edited["increment_config"] == original["increment_config"]
        assert edited["increment_config"] is not original["increment_config"]
    finally:
        dialog.deleteLater()


def test_mouse_description_shows_click_count_and_relative_mode(app):
    mc = MouseControlWidget()
    panel = StepDetailPanel()
    try:
        mc.action_combo.setCurrentText("左键单击")
        mc.click_count_spin.setValue(3)
        assert "x3" in mc.generate_description()

        step = {
            "type": "mouse", "action": "左键单击", "x": 10, "y": 20,
            "relative_mode": "相对屏幕中心", "offset_x": 15, "offset_y": -10,
            "click_count": 1, "enabled": True,
        }
        panel.show_step_details(step)
        panel.screen_position.offset_x_spin.setValue(25)
        captured = []
        panel.step_data_changed.connect(captured.append)
        panel.apply_changes()
        assert "相对屏幕中心:(+25,-10)" in captured[-1]["description"]

        item = StepItem(captured[-1])
        assert "相对屏幕中心 +25,-10" in item.text()
    finally:
        mc.deleteLater()
        panel.deleteLater()


def test_keyboard_clear_and_move_emit_sequence_changed(app):
    kb = KeyboardControlWidget()
    try:
        kb.set_step_data({"type": "keyboard", "subtype": "sequence", "keys": ["a", "b", "c"], "action_mode": "顺序按下"})
        fired = []
        kb.key_sequence_list.sequence_changed.connect(lambda: fired.append("changed"))
        kb.key_sequence_list.setCurrentRow(1)
        kb.move_key_up()
        kb.move_key_down()
        kb.clear_key_sequence()
        assert len(fired) == 3
    finally:
        kb.deleteLater()


def test_save_project_checks_return_value_and_list_switch_blocks_on_failure(app, tmp_path):
    win = _make_window(tmp_path)
    try:
        assert win.config_manager.create_new_step_list("列表B") == "列表B"
        win.step_manager.refresh_step_list_selector(suspend_signals=True)
        win.step_manager.current_step_list_name = "我的步骤1"
        win.step_manager.step_list_selector.setCurrentText("我的步骤1")
        win.step_manager.add_step({"type": "delay", "duration": 1.0, "description": "步骤1"})

        with patch.object(win, "save_config", return_value=False):
            assert win.save_project() is False
            assert "已保存" not in win.statusBar().currentMessage()

        # 切换列表时若保存失败应拒绝切走并保持在旧列表
        win.step_manager._steps_have_been_modified = True
        with patch.object(win.config_manager, "save_step_list", return_value=False), \
                patch("gui.step_manager_lists.QMessageBox.warning") as warn:
            win.step_manager.on_step_list_changed("列表B")
        warn.assert_called_once()
        assert win.step_manager.current_step_list_name == "我的步骤1"
        assert win.step_manager.step_list_selector.currentText() == "我的步骤1"
    finally:
        win.close()
        win.deleteLater()


def test_batch_edit_import_export_and_close_stops_engine(app, tmp_path):
    win = _make_window(tmp_path)
    try:
        win.step_manager.load_steps([
            {"type": "delay", "duration": 1.0, "pre_delay": 0.1, "post_delay": 0.1, "enabled": True, "description": "A"},
            {"type": "delay", "duration": 2.0, "pre_delay": 0.2, "post_delay": 0.2, "enabled": True, "description": "B"},
        ])
        items = [win.step_manager.step_list.item(0), win.step_manager.step_list.item(1)]
        assert win.step_manager.apply_batch_patch(items, {"enabled": False, "pre_delay": 1.5}) is True
        all_steps = win.step_manager.get_all_steps()
        assert all(not s["enabled"] and s["pre_delay"] == 1.5 for s in all_steps)
        # 批量编辑支持单步撤销
        win.step_manager.undo()
        assert all(s["enabled"] for s in win.step_manager.get_all_steps())

        # 导出与导入项目
        exported = tmp_path / "exported_steps.json"
        assert win.export_steps_to_file(str(exported)) == 2
        win.step_manager.load_steps([])
        assert win.import_steps_from_file(str(exported)) == 2
        assert len(win.step_manager.get_all_steps()) == 2

        # 关闭窗口前停止正在运行的自动化引擎
        win.automation_engine.set_steps([{"type": "delay", "duration": 10.0, "description": "长等待"}])
        assert win.automation_engine.start_execution() is True
        win.close()
        assert win.automation_engine.is_running is False
    finally:
        win.deleteLater()


def test_mouse_click_then_add_step_clears_previous_selection(app, tmp_path):
    """回归：ExtendedSelection 下鼠标点击某一步后再新增/复制/移动步骤，不得残留旧选中导致误成多选。"""
    from PyQt5.QtCore import Qt
    from PyQt5.QtTest import QTest

    win = _make_window(tmp_path)
    win.show()
    try:
        sm = win.step_manager
        sm.load_steps([
            {"type": "delay", "duration": 1.0, "enabled": True, "description": "步骤0"},
            {"type": "delay", "duration": 1.0, "enabled": True, "description": "步骤1"},
        ])
        QTest.qWait(20)
        rect1 = sm.step_list.visualItemRect(sm.step_list.item(1))
        QTest.mouseClick(sm.step_list.viewport(), Qt.LeftButton, Qt.NoModifier, rect1.center())
        assert len(sm.step_list.selectedItems()) == 1

        sm.add_step({"type": "delay", "duration": 1.0, "enabled": True, "description": "步骤2"})
        assert len(sm.step_list.selectedItems()) == 1
        assert sm.step_list.currentRow() == 2
        assert sm.edit_btn.isEnabled() is True
        assert sm.duplicate_btn.isEnabled() is True
    finally:
        win.close()
        win.deleteLater()
