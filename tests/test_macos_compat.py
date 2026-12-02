#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""macOS 跨平台兼容层单元测试（在 Windows / macOS / Linux 均可纯沙盒运行）。"""

import json
from pathlib import Path
import plistlib
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from core import config_paths
from core.config_manager import ConfigManager
from core.platform_macos import (
    execute_macos_text_action,
    get_macos_foreground_window_origin,
    move_to_macos_trash,
    set_macos_clipboard_text,
)
from scripts.build_mac import generate_icns_from_ico, patch_app_info_plist


def test_move_to_macos_trash_preserves_file_and_handles_collision(tmp_path):
    trash = tmp_path / ".Trash"
    src1 = tmp_path / "work1" / "demo.json"
    src1.parent.mkdir(parents=True)
    src1.write_text('{"a": 1}', encoding="utf-8")

    src2 = tmp_path / "work2" / "demo.json"
    src2.parent.mkdir(parents=True)
    src2.write_text('{"a": 2}', encoding="utf-8")

    assert move_to_macos_trash(src1, trash_dir=trash) is True
    assert not src1.exists()
    assert (trash / "demo.json").read_text(encoding="utf-8") == '{"a": 1}'

    # 第二次移入同名文件时必须加时间戳保留两份，绝不覆盖已有废纸篓文件
    assert move_to_macos_trash(src2, trash_dir=trash) is True
    assert not src2.exists()
    trashed_files = sorted(trash.glob("demo*.json"))
    assert len(trashed_files) == 2
    contents = {f.read_text(encoding="utf-8") for f in trashed_files}
    assert contents == {'{"a": 1}', '{"a": 2}'}


def test_config_manager_recycle_delegates_on_darwin(tmp_path, monkeypatch):
    trash = tmp_path / "Trash"
    victim = tmp_path / "old_list.json"
    victim.write_text("{}", encoding="utf-8")

    monkeypatch.setattr("sys.platform", "darwin")
    with patch("core.platform_macos.move_to_macos_trash", side_effect=lambda p: move_to_macos_trash(p, trash_dir=trash)):
        assert ConfigManager._move_to_recycle_bin(str(victim)) is True
    assert not victim.exists()
    assert (trash / "old_list.json").is_file()


def test_macos_app_bundle_config_paths_portable_vs_applications(tmp_path, monkeypatch):
    monkeypatch.delenv(config_paths.CONFIG_DIR_ENV, raising=False)
    monkeypatch.setattr("sys.platform", "darwin")
    monkeypatch.setattr("sys.frozen", True, raising=False)

    # 1. 便携目录中的 .app -> 使用 .app 同级目录的 data/
    portable_dir = tmp_path / "MyPortableFolder"
    fake_exe = portable_dir / "自动模拟鼠标键盘程序.app" / "Contents" / "MacOS" / "自动模拟鼠标键盘程序"
    fake_exe.parent.mkdir(parents=True)
    fake_exe.write_bytes(b"")
    monkeypatch.setattr("sys.executable", str(fake_exe))

    assert config_paths.project_root() == portable_dir.resolve()
    assert config_paths.config_root() == portable_dir.resolve() / "data"

    # 2. Gatekeeper AppTranslocation 随机挂载目录 -> 自动回退到 ~/Library/Application Support/...
    fake_home = tmp_path / "FakeHome"
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: fake_home))
    translocated_exe = (
        tmp_path / "AppTranslocation" / "UUID-1234" / "d"
        / "自动模拟鼠标键盘程序.app" / "Contents" / "MacOS" / "自动模拟鼠标键盘程序"
    )
    translocated_exe.parent.mkdir(parents=True)
    translocated_exe.write_bytes(b"")
    monkeypatch.setattr("sys.executable", str(translocated_exe))
    assert "Library/Application Support/AutoSimulator" in config_paths.config_root().as_posix()

    # 3. 位于只读目录或无写权限时 -> 自动回退到 ~/Library/Application Support/...
    monkeypatch.setattr("sys.executable", str(fake_exe))
    with patch("os.access", return_value=False):
        fallback_root = config_paths.config_root()
    assert "Library/Application Support/AutoSimulator" in fallback_root.as_posix()


def test_set_macos_clipboard_and_text_actions():
    calls = []

    def fake_run(cmd, input=None, check=True, timeout=3):
        calls.append((cmd, input))
        return SimpleNamespace(returncode=0)

    set_macos_clipboard_text("你好 macOS @#$%", run_cmd=fake_run)
    assert calls == [(["pbcopy"], "你好 macOS @#$%".encode("utf-8"))]

    # 验证整段粘贴模式与逐字输入模式（Mock pynput Controller）
    fake_controller = MagicMock()
    fake_key = SimpleNamespace(cmd="CMD", ctrl="CTRL", enter="ENTER", tab="TAB")
    fake_keyboard_mod = SimpleNamespace(Controller=lambda: fake_controller, Key=fake_key)

    clipped = []
    sleeps = []
    with patch.dict("sys.modules", {"pynput": SimpleNamespace(keyboard=fake_keyboard_mod), "pynput.keyboard": fake_keyboard_mod}):
        execute_macos_text_action(
            "中文粘贴!",
            simulate_typing=False,
            auto_enter=True,
            clipboard_setter=clipped.append,
            sleep_func=sleeps.append,
        )
        assert clipped == ["中文粘贴!"]
        fake_controller.press.assert_any_call("CMD")
        fake_controller.press.assert_any_call("v")
        fake_controller.release.assert_any_call("CMD")
        fake_controller.press.assert_any_call("ENTER")

        fake_controller.reset_mock()
        execute_macos_text_action(
            "A中\n",
            simulate_typing=True,
            auto_enter=False,
            text_interval=0.05,
            sleep_func=sleeps.append,
        )
        fake_controller.type.assert_any_call("A")
        fake_controller.type.assert_any_call("中")
        fake_controller.press.assert_any_call("ENTER")


def test_get_macos_foreground_window_origin_parsing():
    ok_proc = SimpleNamespace(returncode=0, stdout="128, 256\n", stderr="")
    assert get_macos_foreground_window_origin(run_cmd=lambda *a, **kw: ok_proc) == (128, 256)

    denied_proc = SimpleNamespace(returncode=1, stdout="", stderr="Not authorized to send Apple events")
    with pytest.raises(RuntimeError, match="辅助功能"):
        get_macos_foreground_window_origin(run_cmd=lambda *a, **kw: denied_proc)


def test_pynput_key_mapping_handles_missing_insert_on_macos():
    from core.backends.pynput_backend import _build_pynput_key_mapping

    # 模拟 macOS pynput.keyboard.Key（不含 insert / menu / num_lock）
    darwin_key = SimpleNamespace(
        ctrl="ctrl", alt="alt", shift="shift", cmd="cmd",
        tab="tab", enter="enter", space="space", backspace="backspace",
        delete="delete", esc="esc", up="up", down="down", left="left", right="right",
        f1="f1", f5="f5",
    )
    mapping = _build_pynput_key_mapping(SimpleNamespace(Key=darwin_key))
    assert mapping["cmd"] == "cmd"
    assert mapping["command"] == "cmd"
    assert mapping["numenter"] == "enter"
    assert "insert" not in mapping


def test_build_mac_plist_patch_and_iconset_generation(tmp_path):
    plist_file = tmp_path / "Info.plist"
    with plist_file.open("wb") as fp:
        plistlib.dump({"CFBundleExecutable": "app"}, fp)

    patch_app_info_plist(plist_file, "1.0.5")
    with plist_file.open("rb") as fp:
        patched = plistlib.load(fp)
    assert patched["NSHighResolutionCapable"] is True
    assert patched["CFBundleShortVersionString"] == "1.0.5"
    assert "NSAppleEventsUsageDescription" in patched

    repo_ico = Path(__file__).resolve().parents[1] / "app_icon.ico"
    if repo_ico.is_file():
        out = generate_icns_from_ico(
            repo_ico,
            tmp_path,
            run_cmd=lambda *a, **kw: SimpleNamespace(returncode=1, stdout="", stderr="no iconutil on windows"),
        )
        assert out == repo_ico
        assert (tmp_path / "app_icon.iconset" / "icon_512x512@2x.png").is_file()


def test_engine_macos_unicode_vs_ascii_text_and_interrupt(monkeypatch):
    from core.engine_core import AutomationEngine, _ExecutionCancelled

    monkeypatch.setattr("sys.platform", "darwin")
    with patch.object(AutomationEngine, "_detect_libraries", return_value=["pyautogui"]):
        engine = AutomationEngine()

    # 1. 纯 ASCII 文本直接走当前后端，不污染 macOS 系统剪贴板
    pyauto_writes = []
    fake_pyauto = SimpleNamespace(
        write=lambda txt, **kw: pyauto_writes.append((txt, kw)),
        press=lambda key, **kw: pyauto_writes.append(("PRESS:" + key, kw)),
    )
    with patch.dict("sys.modules", {"pyautogui": fake_pyauto}), \
            patch("core.platform_macos.set_macos_clipboard_text") as clip_spy:
        engine._execute_text_action({"type": "text", "text": "Hello 123", "simulate_typing": False}, 0)
    clip_spy.assert_not_called()
    assert pyauto_writes == [("Hello 123", {})]

    # 2. 含中文/Unicode 文本走 macOS 原生辅助器，支持随机间隔且 auto_enter 不额外消耗随机数
    fake_controller = MagicMock()
    fake_key = SimpleNamespace(cmd="CMD", ctrl="CTRL", enter="ENTER", tab="TAB")
    fake_kb_mod = SimpleNamespace(Controller=lambda: fake_controller, Key=fake_key)
    sleeps = []
    engine._sleep_interruptible = sleeps.append

    with patch.dict("sys.modules", {"pynput": SimpleNamespace(keyboard=fake_kb_mod), "pynput.keyboard": fake_kb_mod}), \
            patch("core.input_interval.random.uniform", side_effect=[0.25, 0.45]) as draw:
        engine._execute_text_action(
            {
                "type": "text",
                "text": "中A",
                "simulate_typing": True,
                "auto_enter": True,
                "text_interval_mode": "random",
                "text_interval_min": 0.2,
                "text_interval_max": 0.5,
            },
            0,
        )
    assert draw.call_count == 2
    assert sleeps == [0.25, 0.45, 0.05]

    # 3. 急停信号可通过 _check_interrupt 立即中止 macOS 文本输入
    engine._cancel_event.set()
    with patch.dict("sys.modules", {"pynput": SimpleNamespace(keyboard=fake_kb_mod), "pynput.keyboard": fake_kb_mod}):
        with pytest.raises(_ExecutionCancelled):
            engine._execute_text_action({"type": "text", "text": "中文中止", "simulate_typing": True}, 0)


def test_macos_key_to_token_vk_and_cocoa_modifier_swap(monkeypatch):
    from core.shortcut_manager import (
        from_qt_portable_shortcut,
        key_to_token,
        qt_sequence_string,
        validate_shortcuts,
    )

    monkeypatch.setattr("sys.platform", "darwin")
    # 反引号在 macOS Carbon 下 vk=50，绝不可按 Windows ASCII 误判为 '2'
    assert key_to_token(SimpleNamespace(name=None, vk=0x32, char="`")) == "`"
    # Option+S 在 macOS 下产生 'ß'，应通过 Carbon vk=0x01 还原为 'S'
    assert key_to_token(SimpleNamespace(name=None, vk=0x01, char="ß")) == "S"
    # Ctrl+A 控制字符 '\x01' 仍正常还原为 'A'
    assert key_to_token(SimpleNamespace(name=None, vk=0x00, char="\x01")) == "A"

    # Cocoa 平台下物理 Control(⌃) 与 Command(⌘) 双向互转一致，离屏/Windows 下保持原样
    assert qt_sequence_string("CTRL+F8", cocoa_platform=True) == "Meta+F8"
    assert qt_sequence_string("META+F8", cocoa_platform=True) == "Ctrl+F8"
    assert from_qt_portable_shortcut("Meta+F8", cocoa_platform=True) == "Ctrl+F8"
    assert from_qt_portable_shortcut("Ctrl+F8", cocoa_platform=True) == "Meta+F8"
    assert qt_sequence_string("CTRL+F8", cocoa_platform=False) == "Ctrl+F8"
    assert from_qt_portable_shortcut("Ctrl+F8", cocoa_platform=False) == "Ctrl+F8"

    # Command+V (META+V) 作为 macOS 剪贴板粘贴键受系统保留保护
    _, conflicts = validate_shortcuts({"start": "Cmd+V", "stop": "F6", "pause": "F7", "emergency_stop": "ESC"})
    assert any(c["kind"] == "application" and c["shortcut"] == "META+V" for c in conflicts)


def test_macos_in_window_menubar_and_dark_theme_button_refresh(tmp_path, monkeypatch):
    from PyQt5.QtWidgets import QApplication
    from core.global_hotkey_listener import GlobalHotkeyListener
    from gui.main_window import MainWindow
    from gui.theme_manager import get_theme_manager

    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr("sys.platform", "darwin")
    cm = ConfigManager(str(tmp_path / "cfg.json"), str(tmp_path / "lists"))
    with patch.object(GlobalHotkeyListener, "start_listening", return_value=False):
        win = MainWindow(config_manager=cm)
    try:
        assert win.menuBar().isNativeMenuBar() is False
        tm = get_theme_manager()
        tm.switch_theme("light")
        assert tm.get_color("surface_alt") in win.control_panel.stop_btn.styleSheet()
        tm.switch_theme("dark")
        assert tm.get_color("surface_alt") in win.control_panel.stop_btn.styleSheet()
        tm.switch_theme("light")
    finally:
        win.close()
        win.deleteLater()
        app.processEvents()


def test_darwin_pyautogui_quartz_doubleclick_hscroll_drag_and_keys(monkeypatch):
    from core.engine_core import AutomationEngine, _ExecutionCancelled

    monkeypatch.setattr("sys.platform", "darwin")
    with patch.object(AutomationEngine, "_detect_libraries", return_value=["pyautogui"]):
        engine = AutomationEngine()
    engine.set_current_library("pyautogui")

    posted = []

    def make_mouse_ev(_src, ev_type, pos, btn):
        return {"kind": "mouse", "type": ev_type, "pos": pos, "btn": btn, "click_state": 0}

    def set_int_field(ev, field, val):
        if field == "CLICK_STATE":
            ev["click_state"] = val

    def make_scroll_ev(_src, _unit, wheel_count, dy, dx=0):
        return {"kind": "scroll", "wheels": wheel_count, "dy": dy, "dx": dx}

    fake_quartz = SimpleNamespace(
        kCGHIDEventTap="HID",
        kCGMouseButtonLeft="BTN_L",
        kCGMouseButtonRight="BTN_R",
        kCGMouseButtonCenter="BTN_M",
        kCGEventMouseMoved="MOVE",
        kCGEventLeftMouseDown="L_DOWN",
        kCGEventLeftMouseUp="L_UP",
        kCGEventLeftMouseDragged="L_DRAG",
        kCGEventRightMouseDown="R_DOWN",
        kCGEventRightMouseUp="R_UP",
        kCGEventOtherMouseDown="M_DOWN",
        kCGEventOtherMouseUp="M_UP",
        kCGMouseEventClickState="CLICK_STATE",
        kCGScrollEventUnitLine="LINE",
        CGEventCreateMouseEvent=make_mouse_ev,
        CGEventSetIntegerValueField=set_int_field,
        CGEventCreateScrollWheelEvent=make_scroll_ev,
        CGEventPost=lambda _tap, ev: posted.append(ev),
    )
    key_events = []
    fake_real_pyauto = SimpleNamespace(
        _pyautogui_osx=object(),
        position=lambda: (100, 120),
        keyDown=lambda k: key_events.append(("down", k)),
        keyUp=lambda k: key_events.append(("up", k)),
        press=lambda k, **kw: key_events.append(("press", k)),
    )

    with patch.dict("sys.modules", {"Quartz": fake_quartz, "pyautogui": fake_real_pyauto}):
        # 1. 双击必须设置 click_state 1 -> 2
        posted.clear()
        engine._execute_mouse_action({"type": "mouse", "action": "左键双击", "x": 300, "y": 200}, 0)
        states = [(e["type"], e["click_state"], e["pos"]) for e in posted if e["type"] != "MOVE"]
        assert states == [
            ("L_DOWN", 1, (300, 200)),
            ("L_UP", 1, (300, 200)),
            ("L_DOWN", 2, (300, 200)),
            ("L_UP", 2, (300, 200)),
        ]

        # 2. 横向滚轮向左必须产生负数 dx（不能因负数取模变成正数）
        posted.clear()
        engine._execute_mouse_action({"type": "mouse", "action": "滚轮向左", "x": 300, "y": 200, "scroll_distance": 15}, 0)
        dxs = [e["dx"] for e in posted if e["kind"] == "scroll"]
        assert dxs == [-10, -5]

        # 3. 平滑拖拽中途被急停取消时必须兜底发送 L_UP 释放左键
        posted.clear()
        engine._sleep_interruptible = lambda _s: (_ for _ in ()).throw(_ExecutionCancelled())
        with pytest.raises(_ExecutionCancelled):
            engine._execute_mouse_action(
                {"type": "mouse", "action": "拖拽操作", "x": 400, "y": 500, "smooth_move": True, "move_speed": 0.2},
                0,
            )
        assert posted[0]["type"] == "L_DOWN"
        assert posted[-1]["type"] == "L_UP"

        # 4. Windows 导入的 win / ralt 在 macOS PyAutoGUI 下映射为 command / optionright
        engine._sleep_interruptible = lambda _s: None
        engine._execute_keyboard_action(
            {"type": "keyboard", "keys": ["win", "ralt", "v"], "action_mode": "同时按下"},
            0,
        )
        assert ("down", "command") in key_events
        assert ("down", "optionright") in key_events


def test_macos_quartz_hotkey_tap_zero_hitoolbox_and_ghost_modifier_cleanup(monkeypatch):
    """验证 macOS 纯 Quartz 热键监听：修饰键切换、自动连发过滤、超时重连、幽灵修饰键清理及 offscreen 安全跳过。"""
    from core.global_hotkey_listener import GlobalHotkeyListener
    from core.macos_hotkey_tap import MacOSQuartzHotkeyListener

    monkeypatch.setattr("sys.platform", "darwin")

    # 1. offscreen 模式安全抛错以便 GlobalHotkeyListener 优雅降级为窗口内 QShortcut
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    gl = GlobalHotkeyListener({"start": "Ctrl+F8", "stop": "F6", "pause": "F7", "emergency_stop": "ESC"})
    assert gl.start_listening() is False

    # 2. 模拟 Quartz CGEventTap 事件流（完全不导入 HIToolbox / pynput）
    monkeypatch.setenv("QT_QPA_PLATFORM", "cocoa")
    reenabled = []
    hid_flags = {"val": 0x00040000}

    fake_q = SimpleNamespace(
        kCGEventKeyDown=10,
        kCGEventKeyUp=11,
        kCGEventFlagsChanged=12,
        kCGEventTapDisabledByTimeout=0xFFFFFFFE,
        kCGEventTapDisabledByUserInput=0xFFFFFFFF,
        kCGKeyboardEventKeycode="VK",
        kCGKeyboardEventAutorepeat="REPEAT",
        kCGEventSourceStateHIDSystemState=1,
        CGEventGetIntegerValueField=lambda ev, field: ev["vk"] if field == "VK" else ev.get("repeat", 0),
        CGEventGetFlags=lambda ev: ev.get("flags", 0),
        CGEventTapEnable=lambda tap, flag: reenabled.append((tap, flag)),
        CGEventSourceFlagsState=lambda _state: hid_flags["val"],
    )

    triggered = []
    gl.shortcut_triggered.connect(triggered.append)
    tap_listener = MacOSQuartzHotkeyListener(
        on_press=gl.handle_key_press,
        on_release=gl.handle_key_release,
        quartz_mod=fake_q,
    )
    tap_listener._tap = "FAKE_TAP"
    gl.listener = tap_listener
    gl.is_running = True

    # 按下左 Control (vk=0x3B, mask=0x00040000) + F8 (vk=0x64)，连发第 2 次忽略
    tap_listener._handle_event(None, 12, {"vk": 0x3B, "flags": 0x00040000}, None)
    tap_listener._handle_event(None, 10, {"vk": 0x64, "repeat": 0}, None)
    tap_listener._handle_event(None, 10, {"vk": 0x64, "repeat": 1}, None)
    tap_listener._handle_event(None, 11, {"vk": 0x64}, None)
    assert triggered == ["start"]

    # 模拟丢失 Control KeyUp（幽灵修饰键残留），但硬件 HID 标志已归零 -> 按单键 F6 (vk=0x61) 必须正常触发 stop！
    hid_flags["val"] = 0
    tap_listener._handle_event(None, 10, {"vk": 0x61, "repeat": 0}, None)
    tap_listener._handle_event(None, 11, {"vk": 0x61}, None)
    assert triggered == ["start", "stop"]

    # 模拟系统因超时禁用 EventTap -> 自动重新启用
    tap_listener._handle_event(None, 0xFFFFFFFE, {}, None)
    assert reenabled == [("FAKE_TAP", True)]


def test_macos_quartz_window_origin_zorder_and_exclude_self():
    fake_windows = [
        # 菜单栏/悬浮层 layer != 0 必须跳过
        {"kCGWindowLayer": 25, "kCGWindowOwnerPID": 999, "kCGWindowAlpha": 1.0, "kCGWindowBounds": {"X": 0, "Y": 0, "Width": 1600, "Height": 30}},
        # 本程序自身顶层窗口 (pid=100)
        {"kCGWindowLayer": 0, "kCGWindowOwnerPID": 100, "kCGWindowAlpha": 1.0, "kCGWindowBounds": {"X": 140, "Y": 90, "Width": 1200, "Height": 800}},
        # Z 序紧随其后的外部目标窗口 (如 TextEdit/Finder, pid=200)
        {"kCGWindowLayer": 0, "kCGWindowOwnerPID": 200, "kCGWindowAlpha": 1.0, "kCGWindowBounds": {"X": 320, "Y": 180, "Width": 900, "Height": 640}},
    ]
    fake_q = SimpleNamespace(
        kCGWindowListOptionOnScreenOnly=1,
        kCGWindowListExcludeDesktopElements=16,
        kCGNullWindowID=0,
        CGWindowListCopyWindowInfo=lambda _opts, _wid: fake_windows,
    )
    assert get_macos_foreground_window_origin(quartz_mod=fake_q) == (140, 90)
    assert get_macos_foreground_window_origin(exclude_pid=100, quartz_mod=fake_q) == (320, 180)
    # 若桌面仅有自身窗口，优雅回退至自身窗口而非崩溃
    only_self_q = SimpleNamespace(
        kCGWindowListOptionOnScreenOnly=1,
        kCGWindowListExcludeDesktopElements=16,
        kCGNullWindowID=0,
        CGWindowListCopyWindowInfo=lambda _opts, _wid: [fake_windows[1]],
    )
    assert get_macos_foreground_window_origin(exclude_pid=100, quartz_mod=only_self_q) == (140, 90)


def test_darwin_capture_and_preview_surface_shrink_on_close(monkeypatch):
    from PyQt5.QtWidgets import QApplication
    from gui.position_preview import PositionPreviewOverlay
    from gui.screen_position import PositionCaptureWidget

    _ = QApplication.instance() or QApplication([])
    monkeypatch.setattr(sys, "platform", "darwin")

    overlay = PositionPreviewOverlay(160, 120)
    overlay.show()
    overlay._release_darwin_backing_surface()
    assert overlay._surface_released is True
    assert (overlay.width(), overlay.height()) == (1, 1)
    overlay.close()

    cap = PositionCaptureWidget()
    cap.show()
    cap._release_darwin_backing_surface()
    assert cap._surface_released is True
    assert (cap.width(), cap.height()) == (1, 1)
    cap.close()


def test_soak_probe_attaches_samples_and_stops_cleanly(tmp_path, monkeypatch):
    from PyQt5.QtTest import QTest
    from PyQt5.QtWidgets import QApplication
    from core.config_manager import ConfigManager
    from core.global_hotkey_listener import GlobalHotkeyListener
    from core.soak_probe import attach_soak_probe
    from gui.main_window import MainWindow

    monkeypatch.setenv("MKS_CONFIG_DIR", str(tmp_path / "cfg"))
    app = QApplication.instance() or QApplication([])
    with patch.object(GlobalHotkeyListener, "start_listening", return_value=False):
        win = MainWindow(config_manager=ConfigManager())
    win.auto_save_action.setChecked(False)
    win.show()
    log_file = tmp_path / "soak.jsonl"
    state = attach_soak_probe(
        app,
        win,
        duration_seconds=2.0,
        interval_seconds=0.25,
        log_path=str(log_file),
        quit_app_on_finish=False,
    )
    for _ in range(100):
        if state.get("summary_written"):
            break
        QTest.qWait(80)
    win.close()
    win.deleteLater()
    app.processEvents()
    lines = [json.loads(ln) for ln in log_file.read_text(encoding="utf-8").splitlines() if ln.strip()]
    samples = [r for r in lines if r.get("kind") == "sample"]
    summaries = [r for r in lines if r.get("kind") == "summary"]
    assert len(samples) >= 3
    assert len(summaries) == 1
    assert summaries[0]["engine_stopped"] is True
    assert summaries[0]["final_loop"] >= 1

