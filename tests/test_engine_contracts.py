"""引擎与三后端核心契约回归测试（纯内存替身，不触碰真实键鼠、剪贴板或磁盘配置）。"""

import sys
import threading
import time
import types
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from core.engine_core import AutomationEngine, _ExecutionCancelled
from core.input_interval import interval_seconds
from core.text_increment_engine import TextIncrementEngine


def _make_engine(library):
    with patch.object(AutomationEngine, "_detect_libraries", return_value=[library]):
        engine = AutomationEngine()
    engine.current_library = library
    engine.set_delay(0)
    return engine


def _fake_pyautogui(events):
    return SimpleNamespace(
        click=lambda x, y, clicks=1, button="left": events.append(("click", x, y, clicks, button)),
        doubleClick=lambda x, y, button="left": events.append(("doubleClick", x, y, button)),
        mouseDown=lambda x, y, button="left": events.append(("mouseDown", x, y, button)),
        mouseUp=lambda x, y, button="left": events.append(("mouseUp", x, y, button)),
        moveTo=lambda x, y, duration=0: events.append(("moveTo", x, y, duration)),
        dragTo=lambda x, y, duration=0: events.append(("dragTo", x, y, duration)),
        scroll=lambda amount, x, y: events.append(("scroll", amount, x, y)),
        hscroll=lambda amount, x, y: events.append(("hscroll", amount, x, y)),
        position=lambda: (100, 200),
        size=lambda: (1920, 1080),
        keyDown=lambda key: events.append(("keyDown", key)),
        keyUp=lambda key: events.append(("keyUp", key)),
    )


def _fake_pynput(events):
    class Button:
        left = "L"
        right = "R"
        middle = "M"

    class Key:
        ctrl = "CTRL"
        shift = "SHIFT"
        alt = "ALT"

    class MouseController:
        def __init__(self):
            self._pos = (100, 200)

        @property
        def position(self):
            return self._pos

        @position.setter
        def position(self, value):
            self._pos = value
            events.append(("move", value[0], value[1]))

        def click(self, btn, count):
            events.append(("click", btn, count))

        def press(self, btn):
            events.append(("press", btn))

        def release(self, btn):
            events.append(("release", btn))

        def scroll(self, dx, dy):
            events.append(("scroll", dx, dy))

    class KeyController:
        def press(self, k):
            events.append(("kdown", k))

        def release(self, k):
            events.append(("kup", k))

    mod = types.ModuleType("pynput")
    mod.mouse = SimpleNamespace(Button=Button, Controller=MouseController)
    mod.keyboard = SimpleNamespace(Key=Key, Controller=KeyController)
    return mod, mod.mouse


def _fake_win32(events):
    pos = [100, 200]

    def set_cursor(pt):
        pos[0], pos[1] = pt
        events.append(("SetCursorPos", pt[0], pt[1]))

    fake_api = types.ModuleType("win32api")
    fake_api.SetCursorPos = set_cursor
    fake_api.GetCursorPos = lambda: (pos[0], pos[1])
    fake_api.mouse_event = lambda flag, x, y, data, extra: events.append(("mouse_event", flag, x, y, data))
    fake_api.keybd_event = lambda vk, scan, flags, extra: events.append(("keybd_event", vk, flags))

    fake_con = types.ModuleType("win32con")
    fake_con.MOUSEEVENTF_LEFTDOWN = "LD"
    fake_con.MOUSEEVENTF_LEFTUP = "LU"
    fake_con.MOUSEEVENTF_RIGHTDOWN = "RD"
    fake_con.MOUSEEVENTF_RIGHTUP = "RU"
    fake_con.MOUSEEVENTF_MIDDLEDOWN = "MD"
    fake_con.MOUSEEVENTF_MIDDLEUP = "MU"
    fake_con.MOUSEEVENTF_WHEEL = "WHEEL"
    fake_con.MOUSEEVENTF_HWHEEL = "HWHEEL"
    fake_con.VK_CONTROL = 0x11
    fake_con.VK_SHIFT = 0x10
    fake_con.VK_MENU = 0x12
    fake_con.VK_RETURN = 0x0D
    fake_con.VK_TAB = 0x09
    fake_con.VK_DELETE = 0x2E
    fake_con.VK_INSERT = 0x2D
    fake_con.VK_LCONTROL = 0xA2
    fake_con.VK_RCONTROL = 0xA3
    fake_con.VK_LMENU = 0xA4
    fake_con.VK_RMENU = 0xA5
    fake_con.VK_LSHIFT = 0xA0
    fake_con.VK_RSHIFT = 0xA1
    fake_con.VK_LWIN = 0x5B
    fake_con.VK_RWIN = 0x5C
    fake_con.VK_SPACE = 0x20
    fake_con.VK_BACK = 0x08
    fake_con.VK_ESCAPE = 0x1B
    fake_con.VK_UP = 0x26
    fake_con.VK_DOWN = 0x28
    fake_con.VK_LEFT = 0x25
    fake_con.VK_RIGHT = 0x27
    fake_con.VK_HOME = 0x24
    fake_con.VK_END = 0x23
    fake_con.VK_PRIOR = 0x21
    fake_con.VK_NEXT = 0x22
    fake_con.VK_CAPITAL = 0x14
    fake_con.VK_NUMLOCK = 0x90
    fake_con.VK_SCROLL = 0x91
    fake_con.VK_SNAPSHOT = 0x2C
    fake_con.VK_PAUSE = 0x13
    for i in range(1, 13):
        setattr(fake_con, f"VK_F{i}", 0x6F + i)
    fake_con.KEYEVENTF_KEYUP = 0x02
    fake_con.CF_UNICODETEXT = 13
    return fake_api, fake_con


@pytest.mark.parametrize("backend", ("pyautogui", "pynput", "win32api"))
@pytest.mark.parametrize("action", ("移动鼠标", "拖拽操作", "右键双击", "中键双击", "滚轮向左", "滚轮向右"))
def test_all_gui_mouse_actions_dispatch_in_all_backends(backend, action):
    events = []
    engine = _make_engine(backend)
    step = {
        "type": "mouse", "action": action, "x": 320, "y": 240,
        "scroll_distance": -5, "relative_move": False, "smooth_move": False,
        "move_speed": 0.0, "pre_delay": 0.0, "post_delay": 0.0,
    }
    fake_pynput, fake_pynput_mouse = _fake_pynput(events)
    fake_api, fake_con = _fake_win32(events)
    modules = {
        "pyautogui": _fake_pyautogui(events),
        "pynput": fake_pynput,
        "pynput.mouse": fake_pynput_mouse,
        "win32api": fake_api,
        "win32con": fake_con,
    }
    with patch.dict(sys.modules, modules):
        engine._execute_mouse_action(step, 0)
    assert len(events) > 0
    if action == "滚轮向左" and backend == "win32api":
        assert ("mouse_event", "HWHEEL", 320, 240, -600) in events
    if action == "滚轮向右" and backend == "win32api":
        assert ("mouse_event", "HWHEEL", 320, 240, 600) in events


@pytest.mark.parametrize("bad_action", ("请选择操作", "不存在的动作"))
def test_unknown_mouse_action_raises_instead_of_silent_success(bad_action):
    engine = _make_engine("pyautogui")
    with pytest.raises(ValueError, match="不支持的鼠标操作"):
        engine._execute_mouse_action({"type": "mouse", "action": bad_action}, 0)


def test_relative_position_modes_and_loop_increment():
    engine = _make_engine("pyautogui")
    recorded = []
    engine._dispatch_mouse_action = lambda action, x, y, step: recorded.append((action, x, y))
    engine._get_screen_center = lambda: (960, 540)
    engine._get_cursor_position = lambda: (300, 400)
    engine._get_foreground_window_origin = lambda: (50, 80)

    for mode, expected in (
        ("绝对坐标", (10, 20)),
        ("相对屏幕中心", (970, 535)),
        ("相对当前位置", (310, 395)),
        ("相对窗口", (60, 75)),
    ):
        recorded.clear()
        step = {
            "type": "mouse", "action": "左键单击", "x": 10, "y": 20,
            "relative_mode": mode, "offset_x": 10, "offset_y": -5,
            "increment_config": {"enabled": True, "mouse": {"x_offset": 2, "y_offset": 3}},
        }
        engine._execute_mouse_action(step, loop_iteration=2)
        assert recorded == [("左键单击", expected[0] + 4, expected[1] + 6)]


@pytest.mark.parametrize("backend", ("pyautogui", "pynput", "win32api"))
def test_mouse_modifiers_pressed_and_released_even_on_cancel(backend):
    events = []
    engine = _make_engine(backend)
    fake_pynput, fake_pynput_mouse = _fake_pynput(events)
    fake_api, fake_con = _fake_win32(events)
    modules = {
        "pyautogui": _fake_pyautogui(events),
        "pynput": fake_pynput,
        "pynput.mouse": fake_pynput_mouse,
        "win32api": fake_api,
        "win32con": fake_con,
    }
    engine._dispatch_mouse_action = lambda *a: (_ for _ in ()).throw(_ExecutionCancelled())
    step = {"type": "mouse", "action": "左键单击", "modifiers": ["ctrl", "shift"], "x": 1, "y": 2}
    with patch.dict(sys.modules, modules):
        with pytest.raises(_ExecutionCancelled):
            engine._execute_mouse_action(step, 0)

    if backend == "pyautogui":
        assert events == [("keyDown", "ctrl"), ("keyDown", "shift"), ("keyUp", "shift"), ("keyUp", "ctrl")]
    elif backend == "pynput":
        assert events == [("kdown", "CTRL"), ("kdown", "SHIFT"), ("kup", "SHIFT"), ("kup", "CTRL")]
    else:
        assert events == [
            ("keybd_event", 0x11, 0), ("keybd_event", 0x10, 0),
            ("keybd_event", 0x10, 0x02), ("keybd_event", 0x11, 0x02),
        ]


def test_pause_freezes_remaining_wait_time():
    engine = _make_engine("pyautogui")
    engine.set_steps([{"type": "delay", "duration": 0.90, "description": "暂停冻结计时"}])
    t0 = time.monotonic()
    assert engine.start_execution() is True
    for _ in range(100):
        if engine.is_running and engine.execution_thread and engine.execution_thread.is_alive():
            break
        time.sleep(0.005)
    time.sleep(0.03)
    assert engine.pause_execution() is True
    time.sleep(0.45)  # 暂停期间等待冻结，恢复后仍须继续走完剩余时长
    assert engine.is_running is True
    resume_at = time.monotonic()
    assert engine.resume_execution() is True
    engine.execution_thread.join(5.0)
    finished_at = time.monotonic()
    assert engine.last_execution_status == "completed"
    # 恢复后仍需等待剩余时长（给足云端共享 VM 调度裕度）
    assert finished_at - resume_at >= 0.15
    assert finished_at - t0 >= 0.95


def test_win32_text_typing_preserves_all_ascii_symbols_and_interruptible_retry():
    events = []
    copied = []
    fake_api, fake_con = _fake_win32(events)
    fake_clip = SimpleNamespace(
        OpenClipboard=lambda: None,
        EmptyClipboard=lambda: None,
        SetClipboardText=lambda text, fmt: copied.append(text),
        CloseClipboard=lambda: None,
    )
    engine = _make_engine("win32api")
    engine._sleep_interruptible = lambda s: None
    sample = "中文a@b-c_d/e(1)+[2]=3!"
    with patch.dict(sys.modules, {"win32api": fake_api, "win32con": fake_con, "win32clipboard": fake_clip}):
        engine._execute_win32_text_action(sample, simulate_typing=True, auto_enter=False, text_interval=0.01)
    assert "".join(copied) == sample

    # 剪贴板重试时可被 _ExecutionCancelled 立即中断
    def always_busy():
        raise OSError("OpenClipboard busy")

    fake_clip_busy = SimpleNamespace(
        OpenClipboard=always_busy, EmptyClipboard=lambda: None,
        SetClipboardText=lambda *a: None, CloseClipboard=lambda: None,
    )
    engine._sleep_interruptible = lambda s: (_ for _ in ()).throw(_ExecutionCancelled())
    with patch.dict(sys.modules, {"win32api": fake_api, "win32con": fake_con, "win32clipboard": fake_clip_busy}):
        with pytest.raises(_ExecutionCancelled):
            engine._execute_win32_text_action("中", simulate_typing=False, auto_enter=False, text_interval=0.0)


def test_win32_punctuation_vk_does_not_hit_delete_or_insert():
    events = []
    fake_api, fake_con = _fake_win32(events)
    engine = _make_engine("win32api")
    with patch.dict(sys.modules, {"win32api": fake_api, "win32con": fake_con}):
        engine._execute_win32_keyboard_action([".", "-", "/"], "顺序按下", 0.0, 0.0)
    sent_vks = [e[1] for e in events if e[0] == "keybd_event"]
    assert 0x2E not in sent_vks  # 绝不是 VK_DELETE
    assert 0x2D not in sent_vks  # 绝不是 VK_INSERT
    assert sent_vks == [0xBE, 0xBE, 0xBD, 0xBD, 0xBF, 0xBF]


def test_text_increment_single_letter_and_mixed_range():
    inc = TextIncrementEngine()
    assert inc.detect_text_type("A")["type"] == "single_letter"
    assert inc.detect_text_type("Aa")["type"] == "letter_combo"
    # 单字母范围（A..C 即 0..2）循环，且超出 25 的默认 max=999 不会越出字母表
    assert inc.increment_text("A", step=1, loop_iteration=3, range_config={"min": 0, "max": 2}) == "A"
    assert inc.increment_text("Z", step=1, loop_iteration=1, range_config={"min": 0, "max": 999}) == "A"
    # 混合模式兼容通用 min/max 键名
    assert inc.increment_text("A08", step=1, loop_iteration=3, range_config={"min": 0, "max": 9}) == "A01"


def test_non_positive_speed_factor_does_not_divide_by_zero():
    assert interval_seconds(0.5, 0) == 0.5
    assert interval_seconds(0.5, -2) == 0.5
    engine = _make_engine("pyautogui")
    engine.set_execution_settings({"speed_factor": 0, "loop_interval": -1})
    assert engine.speed_factor == 1.0
    assert engine.loop_interval == 0.0
