"""快捷键行为与真实 Qt 集成；文件仅写入调用方指定的测试沙盒。"""
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from uuid import uuid4

import pytest
from PyQt5.QtCore import Qt, QTimer, QEvent
from PyQt5.QtGui import QKeySequence
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QDialogButtonBox

from core.config_manager import ConfigManager
from core.global_hotkey_listener import GlobalHotkeyListener
from core.shortcut_manager import (
    DEFAULT_SHORTCUTS, display_shortcut, key_to_token,
    normalize_mapping, normalize_shortcut, validate_shortcuts,
)
from gui.main_window import MainWindow
from gui.shortcut_dialog import ShortcutConfigDialog
from gui.theme_manager import theme_manager

_APP = None


def mapping(**overrides):
    return {**DEFAULT_SHORTCUTS, **overrides}


def key(name):
    return SimpleNamespace(name=name)


@pytest.fixture(scope="session", autouse=True)
def app():
    global _APP
    _APP = QApplication.instance() or QApplication([])
    return _APP


@pytest.fixture
def window(app, tmp_path):
    # 兼容 scripts/check_shortcuts.py 专用沙盒，同时支持标准 pytest tmp_path 零污染隔离运行
    if Path.cwd().name.startswith("shortcuts-test-"):
        folder = Path.cwd() / uuid4().hex
        folder.mkdir()
    else:
        folder = tmp_path / uuid4().hex
        folder.mkdir()
    store = ConfigManager(str(folder / "settings.json"), folder / "lists")
    with patch.object(GlobalHotkeyListener, "start_listening", return_value=False):
        widget = MainWindow(config_manager=store)
    widget.auto_save_action.setChecked(False)
    yield widget
    widget.auto_save_action.setChecked(False)
    widget.close()
    widget.deleteLater()
    app.sendPostedEvents(None, QEvent.DeferredDelete)
    app.processEvents()


@pytest.mark.parametrize("raw,expected", [
    ("shift + f8", "SHIFT+F8"), ("Escape", "ESC"),
    ("Ctrl+Alt+F10", "CTRL+ALT+F10"), ("Ctrl+PgDown", "CTRL+PAGEDOWN"),
    ("Ctrl++", "CTRL++"), ("Ctrl+,", "CTRL+,"),
])
def test_normalization(raw, expected):
    assert normalize_shortcut(raw) == expected
    assert normalize_shortcut(display_shortcut(expected)) == expected


@pytest.mark.parametrize("raw", ["", "Ctrl", "F25", "Ctrl+Ctrl+A", "Ctrl+X, Ctrl+Y"])
def test_invalid_shortcuts(raw):
    with pytest.raises(ValueError):
        normalize_shortcut(raw)


def test_default_schema_has_all_actions():
    assert ConfigManager.__new__(ConfigManager)._get_default_config()["ui"]["shortcuts"] == DEFAULT_SHORTCUTS


def test_duplicate_and_menu_conflicts():
    _, conflicts = validate_shortcuts(mapping(start="F8", stop="F8", pause="Ctrl+S"))
    assert {x["kind"] for x in conflicts} == {"duplicate", "application"}


@pytest.mark.parametrize("mode,expected", [("同时按下", True), ("顺序按下", False), ("长按", False)])
def test_chord_conflict_distinguishes_sequential_keys(mode, expected):
    _, conflicts = validate_shortcuts(mapping(start="Ctrl+F8"), [{
        "type": "keyboard", "keys": ["Ctrl", "F8"], "action_mode": mode}])
    assert bool(conflicts) is expected


def test_disabled_and_loop_generated_keys():
    step = {"type": "keyboard", "keys": ["F1"], "action_mode": "顺序按下",
            "increment_config": {"enabled": True, "keyboard": {
                "key_0": {"enabled": True, "type": "function_key", "range_min": 1, "range_max": 12}}}}
    assert not validate_shortcuts(DEFAULT_SHORTCUTS, [step], 1)[1]
    assert validate_shortcuts(DEFAULT_SHORTCUTS, [step], 12)[1]
    step["enabled"] = False
    assert not validate_shortcuts(DEFAULT_SHORTCUTS, [step], 12)[1]


def test_text_and_auto_enter_conflicts():
    assert validate_shortcuts(mapping(start="A"), [{"type": "text", "text": "abc"}])[1]
    assert validate_shortcuts(mapping(start="Enter"), [
        {"type": "text", "text": "ok", "auto_enter": True}])[1]
    assert validate_shortcuts(mapping(start="A"), [
        {"type": "text", "use_random": True}])[1]


def test_listener_rebind_repeat_and_exact_modifiers():
    listener = GlobalHotkeyListener(mapping(start="F8", stop="Ctrl+F8"))
    events = []
    listener.shortcut_triggered.connect(events.append)
    listener.handle_key_press(key("ctrl_l"))
    listener.handle_key_press(key("f8"))
    listener.handle_key_press(key("f8"))
    assert events == ["stop"]  # F8 alone must not also fire.
    listener.handle_key_release(key("f8"))
    listener.handle_key_release(key("ctrl_l"))
    listener.set_shortcuts(mapping(start="F9"))
    listener.handle_key_press(key("f8"))
    listener.handle_key_release(key("f8"))
    listener.handle_key_press(key("f9"))
    assert events == ["stop", "start"]


def test_two_physical_ctrl_keys_and_rebind_while_held():
    listener = GlobalHotkeyListener(mapping(start="Ctrl+F8"))
    events = []
    listener.shortcut_triggered.connect(events.append)
    for name in ("ctrl_l", "ctrl_r"):
        listener.handle_key_press(key(name))
    listener.handle_key_release(key("ctrl_l"))
    listener.handle_key_press(key("f8"))
    listener.set_shortcuts(mapping(start="Ctrl+F8"))
    listener.handle_key_press(key("f8"))
    assert events == ["start"]
    listener.handle_key_release(key("f8"))
    listener.handle_key_press(key("f8"))
    assert events == ["start", "start"]


def test_real_pynput_modifier_and_ctrl_character_objects():
    from pynput.keyboard import Key, KeyCode
    for token in (Key.ctrl_l, Key.ctrl_r):
        assert key_to_token(token) == "CTRL"
    assert key_to_token(KeyCode(char="\x01", vk=65)) == "A"
    assert key_to_token(KeyCode.from_char(" ")) == "SPACE"


def test_capture_keeps_stop_while_ignoring_start():
    listener = GlobalHotkeyListener()
    events = []
    listener.shortcut_triggered.connect(events.append)
    listener.suspend_events({"stop", "emergency_stop"})
    for name in ("f5", "f6", "esc"):
        listener.handle_key_press(key(name))
        listener.handle_key_release(key(name))
    assert events == ["stop", "emergency_stop"]
    listener.resume_events()
    listener.handle_key_press(key("f5"))
    assert events[-1] == "start"


def test_ui_capture_single_chord_and_labels(window, app):
    dialog = ShortcutConfigDialog(DEFAULT_SHORTCUTS)
    dialog.show()
    edit = dialog.edits["start"]
    edit.setFocus()
    QTest.keyClick(edit, Qt.Key_F8, Qt.ControlModifier)
    assert dialog.get_shortcuts()["start"] == "Ctrl+F8"
    assert window.apply_shortcuts(dialog.get_shortcuts())
    assert window.control_panel.shortcut_key_labels["start"].text() == "Ctrl+F8"
    dialog.close()
    dialog.deleteLater()


def test_start_conflict_stops_before_engine(window):
    window.step_manager.load_steps([{"type": "keyboard", "keys": ["F5"]}])
    with patch.object(window.automation_engine, "start_execution") as start, \
            patch("gui.main_window.QMessageBox.warning") as warning:
        window.start_execution()
    start.assert_not_called()
    assert "步骤 1" in warning.call_args.args[2]


def test_running_task_blocks_rebind_even_when_editing_another_list(window):
    window.automation_engine.steps = [{"type": "keyboard", "keys": ["F8"]}]
    window.automation_engine.is_running = True
    with patch("gui.main_window.QMessageBox.warning"):
        assert not window.apply_shortcuts(mapping(stop="F8"))
    assert window.shortcut_mapping["stop"] == "F6"
    window.automation_engine.is_running = False


def test_loop_checks_wired_to_start(window):
    window.step_manager.load_steps([{
        "type": "keyboard", "keys": ["F1"], "increment_config": {"enabled": True,
        "keyboard": {"key_0": {"enabled": True, "type": "function_key", "range_min": 1, "range_max": 12}}}}])
    window.control_panel.loop_execution_check.setChecked(True)
    with patch.object(window.automation_engine, "start_execution") as start, \
            patch("gui.main_window.QMessageBox.warning"):
        window.start_execution()
    start.assert_not_called()


def test_save_restart_preserves_unrelated_fields_and_backup(window):
    path = Path(window.config_manager.config_file)
    original = {"sentinel": {"nested": [1, 2]}, "ui": {"theme": "dark"}, "steps": []}
    path.write_text(json.dumps(original), encoding="utf-8")
    old_bytes = path.read_bytes()
    assert window.apply_shortcuts(mapping(start="Ctrl+F8"), persist=True)
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["sentinel"] == original["sentinel"]
    backups = list(path.parent.glob(path.name + ".shortcuts-backup-*"))
    assert any(p.read_bytes() == old_bytes for p in backups)
    assert window.apply_shortcuts(mapping(start="F9"))
    window.load_config()
    assert window.shortcut_mapping["start"] == "CTRL+F8"
    assert window.global_hotkey_listener.get_shortcuts()["start"] == "CTRL+F8"
    assert window.start_shortcut.key().toString() == "Ctrl+F8"


def test_save_failure_restores_all_surfaces_and_original_bytes(window):
    path = Path(window.config_manager.config_file)
    before = path.read_bytes() if path.exists() else None
    with patch("core.shortcut_store.os.replace", side_effect=OSError("磁盘被锁")), \
            patch("gui.main_window.QMessageBox.warning"):
        assert not window.apply_shortcuts(mapping(start="F8"), persist=True)
    assert window.shortcut_mapping == DEFAULT_SHORTCUTS
    assert window.global_hotkey_listener.get_shortcuts() == DEFAULT_SHORTCUTS
    assert window.control_panel.shortcut_key_labels["start"].text() == "F5"
    assert (path.read_bytes() if path.exists() else None) == before


def test_invalid_saved_mapping_keeps_old_settings(window):
    path = Path(window.config_manager.config_file)
    path.write_text(json.dumps({"ui": {"shortcuts": mapping(start="Ctrl+S")}}), encoding="utf-8")
    with patch("gui.main_window.QMessageBox.warning"):
        window.load_config()
    assert window.shortcut_mapping == DEFAULT_SHORTCUTS


def test_other_list_is_warned_without_blocking_save(window):
    directory = Path(window.config_manager.config_dir)
    (directory / "other.json").write_text(json.dumps(
        {"list_name": "其他列表", "steps": [{"type": "keyboard", "keys": ["F8"]}]}), encoding="utf-8")
    with patch("gui.main_window.QMessageBox.information") as info:
        assert window.apply_shortcuts(mapping(start="F8"), persist=True)
    assert "其他列表" in info.call_args.args[2]


def test_editor_remains_open_on_bad_mapping_and_keeps_stop(window, app):
    window.automation_engine.is_running = True
    checked = []
    def inspect(attempts_left=30):
        dialog = window._shortcut_dialog
        if (dialog is None or not dialog.isVisible()) and attempts_left > 0:
            QTimer.singleShot(25, lambda: inspect(attempts_left - 1))
            return
        dialog.edits["stop"].setKeySequence(QKeySequence("F5"))
        dialog.save()
        checked.append(dialog.isVisible())
        events = []
        window.global_hotkey_listener.shortcut_triggered.connect(events.append)
        window.global_hotkey_listener.handle_key_press(key("f6"))
        window.global_hotkey_listener.handle_key_release(key("f6"))
        checked.append("stop" in events)
        dialog.reject()
    QTimer.singleShot(30, inspect)
    window.configure_shortcuts()
    assert checked == [True, True]
    assert window.global_hotkey_listener.events_enabled()
    window.automation_engine.is_running = False


def test_global_and_local_dont_dispatch_twice_and_fallback_works(window, app):
    with patch.object(window.global_hotkey_listener, "check_health", return_value=True):
        window._check_shortcut_health()
    assert not any(s.isEnabled() for s in window._local_shortcuts.values())
    with patch.object(window.global_hotkey_listener, "check_health", return_value=False):
        window._check_shortcut_health()
    assert all(s.isEnabled() for s in window._local_shortcuts.values())
    with patch.object(window, "on_shortcut_triggered") as dispatch:
        window.show()
        window.activateWindow()
        app.processEvents()
        QTest.keyClick(window, Qt.Key_F5)
        app.processEvents()
    dispatch.assert_called_once_with("start")


def test_queued_old_mapping_event_does_not_trigger(window):
    old_revision = window.global_hotkey_listener.revision
    assert window.apply_shortcuts(mapping(start="F8"))
    with patch.object(window, "on_shortcut_triggered") as dispatch:
        window.on_shortcut_requested("start", old_revision)
    dispatch.assert_not_called()


def test_engine_uses_independent_execution_snapshot(window):
    steps = [{"type": "keyboard", "keys": ["F8"]}]
    window.automation_engine.set_steps(steps)
    steps[0]["keys"][0] = "F5"
    assert window.automation_engine.steps[0]["keys"] == ["F8"]


def test_uppercase_increment_is_checked_for_shift_chord():
    step = {"type": "keyboard", "keys": ["a"], "action_mode": "顺序按下",
            "increment_config": {"enabled": True, "keyboard": {"key_0": {
                "enabled": True, "type": "letter", "case": "upper",
                "range_min": 65, "range_max": 90}}}}
    assert validate_shortcuts(mapping(start="Shift+B"), [step], 2)[1]



def test_ghost_stuck_modifier_pruned_and_esc_always_stops():
    """回归 ISSUE-029：丢失修饰键 KeyUp 后自动清理幽灵修饰键，且按住修饰键时单键 Esc 急停不失效。"""
    from core.global_hotkey_listener import GlobalHotkeyListener

    listener = GlobalHotkeyListener()
    fired = []
    listener.shortcut_triggered.connect(fired.append)

    # 1. 模拟锁屏/切窗丢失了 Ctrl 的 KeyUp（物理上 Ctrl 已松开）
    listener._pressed[("name", "ctrl_l")] = "CTRL"
    with patch.object(listener, "_is_modifier_physically_down", return_value=False):
        listener.handle_key_press(key("f6"))
        listener.handle_key_release(key("f6"))
    assert fired == ["stop"]
    assert "CTRL" not in listener.current_pressed_keys

    # 2. 模拟步骤执行中真实按住 Shift，用户拍下 Esc 紧急停止
    fired.clear()
    listener._pressed[("name", "shift")] = "SHIFT"
    with patch.object(listener, "_is_modifier_physically_down", return_value=True):
        listener.handle_key_press(key("esc"))
        listener.handle_key_release(key("esc"))
    assert fired == ["emergency_stop"]
