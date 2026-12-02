"""执行安全专项；不构造 MainWindow，不读写项目配置。"""

import sys
import threading
import time
import types
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from PyQt5.QtCore import Qt

from core.engine_core import AutomationEngine, _ExecutionCancelled


@pytest.fixture
def engine():
    with patch.object(AutomationEngine, "_detect_libraries", return_value=["pyautogui"]):
        value = AutomationEngine()
    value.set_delay(0)
    return value


def wait_until(predicate, timeout=1.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.005)
    return bool(predicate())


def join_engine(engine, timeout=1.5):
    thread = engine.execution_thread
    assert thread is not None
    thread.join(timeout)
    assert not thread.is_alive()


def test_stop_interrupts_delay_and_reports_cancelled(engine):
    engine.set_steps([{"type": "delay", "duration": 10, "description": "长等待"}])
    assert engine.start_execution() is True
    assert wait_until(lambda: engine.is_running)

    started = time.monotonic()
    assert engine.stop_execution() is True
    join_engine(engine)

    assert time.monotonic() - started < 1.0
    assert engine.is_running is False
    assert engine.last_execution_status == "cancelled"
    assert engine.execution_results[0]["status"] == "cancelled"


def test_pause_blocks_then_resume_completes(engine):
    engine.set_steps([{"type": "delay", "duration": 0.25, "description": "可暂停等待"}])
    assert engine.start_execution() is True
    assert wait_until(lambda: engine.is_running)
    assert engine.pause_execution() is True
    time.sleep(0.08)
    assert engine.is_paused_state() is True
    assert engine.is_running is True
    assert engine.resume_execution() is True
    join_engine(engine)
    assert engine.last_execution_status == "completed"
    assert engine.execution_results[0]["status"] == "success"


def test_start_rejected_while_previous_thread_is_alive(engine):
    teardown_gate = threading.Event()
    in_teardown = threading.Event()
    orig_release = engine._release_held_mouse_buttons

    def slow_release():
        in_teardown.set()
        teardown_gate.wait(timeout=1.0)
        orig_release()

    engine._release_held_mouse_buttons = slow_release
    engine.set_steps([{"type": "delay", "duration": 0.5}])
    assert engine.start_execution() is True
    assert wait_until(lambda: engine.is_running)
    assert engine.start_execution() is False
    assert engine.stop_execution() is True
    assert in_teardown.wait(timeout=1.0)
    assert engine.execution_thread.is_alive() is True
    assert engine.start_execution() is False
    teardown_gate.set()
    join_engine(engine)


def test_backend_exception_is_failed_and_not_success(engine):
    engine.set_steps([{"type": "mouse", "description": "会失败"}])
    with patch.object(engine, "_execute_mouse_action", side_effect=RuntimeError("输入失败")):
        assert engine.start_execution() is True
        join_engine(engine)

    assert engine.last_execution_status == "failed"
    assert engine.execution_results[0]["status"] == "failed"
    assert engine.execution_results[0]["error_type"] == "RuntimeError"


def test_unknown_step_is_failed(engine):
    engine.set_steps([{"type": "unknown", "description": "未知动作"}])
    assert engine.start_execution() is True
    join_engine(engine)
    assert engine.last_execution_status == "failed"
    assert engine.execution_results[0]["status"] == "failed"
    assert "未知的步骤类型" in engine.execution_results[0]["error_message"]


def test_pyautogui_releases_pressed_key_when_cancelled(engine):
    calls = []

    class FakePyAutoGUI:
        def keyDown(self, key):
            calls.append(("down", key))

        def keyUp(self, key):
            calls.append(("up", key))

    def cancel_wait(_seconds):
        raise _ExecutionCancelled()

    engine._sleep_interruptible = cancel_wait
    fake = FakePyAutoGUI()
    with patch.dict(sys.modules, {"pyautogui": fake}):
        with pytest.raises(_ExecutionCancelled):
            engine._execute_pyautogui_keyboard_action_with_hold_states(
                ["ctrl"], [True], "同时按下", 0.0, 0.0)

    assert calls == [("down", "ctrl"), ("up", "ctrl")]


def test_pyautogui_backend_error_propagates(engine):
    class FailingPyAutoGUI:
        def press(self, _key, **_kwargs):
            raise RuntimeError("press failed")

    fake = FailingPyAutoGUI()
    with patch.dict(sys.modules, {"pyautogui": fake}):
        with pytest.raises(RuntimeError, match="press failed"):
            engine._execute_pyautogui_keyboard_action(
                ["a"], "顺序按下", 0.0, 0.0)


def test_pynput_releases_pressed_key_when_cancelled(engine):
    calls = []

    class FakeKey:
        pass

    for name in (
        "ctrl", "control", "alt", "shift", "cmd", "tab", "enter", "return",
        "space", "backspace", "delete", "esc", "up", "down", "left", "right",
        "home", "end", "page_up", "page_down", "insert", "f1", "f2", "f3",
        "f4", "f5", "f6", "f7", "f8", "f9", "f10", "f11", "f12",
    ):
        setattr(FakeKey, name, name.upper())

    class FakeController:
        def press(self, key):
            calls.append(("down", key))

        def release(self, key):
            calls.append(("up", key))

    fake_keyboard = SimpleNamespace(Key=FakeKey, Controller=FakeController)
    fake_pynput = types.ModuleType("pynput")
    fake_pynput.keyboard = fake_keyboard

    def cancel_wait(_seconds):
        raise _ExecutionCancelled()

    engine._sleep_interruptible = cancel_wait
    with patch.dict(sys.modules, {"pynput": fake_pynput}):
        with pytest.raises(_ExecutionCancelled):
            engine._execute_pynput_keyboard_action_with_hold_states(
                ["ctrl"], [True], "同时按下", 0.0, 0.0)

    assert calls == [("down", "CTRL"), ("up", "CTRL")]


def test_win32_releases_pressed_key_when_cancelled(engine):
    calls = []
    fake_api = types.ModuleType("win32api")
    fake_api.keybd_event = lambda vk, *_args: calls.append(vk)
    fake_con = types.ModuleType("win32con")
    fake_con.__getattr__ = lambda name: 1

    def cancel_wait(_seconds):
        raise _ExecutionCancelled()

    engine._sleep_interruptible = cancel_wait
    with patch.dict(sys.modules, {"win32api": fake_api, "win32con": fake_con}):
        with pytest.raises(_ExecutionCancelled):
            engine._execute_win32_keyboard_action_with_hold_states(
                ["ctrl"], [True], "同时按下", 0.0, 0.0)

    assert calls == [17, 17]



def test_long_run_bounded_results_and_aggregated_loop_problems(engine):
    """回归 ISSUE-029：万步级循环下 execution_results 与 loop_problems 必须保持 O(1) 有界内存且精确汇总总次数。"""
    from PyQt5.QtCore import Qt

    errors_emitted = []
    summaries = []
    engine.execution_error.connect(errors_emitted.append, Qt.DirectConnection)
    engine.execution_summary.connect(summaries.append, Qt.DirectConnection)
    engine.set_delay(0.0)
    engine.set_execution_settings({
        "loop_execution": True,
        "infinite_loop": False,
        "loop_count": 1200,
        "loop_interval": 0.0,
        "speed_factor": 10.0,
    })
    engine.set_steps([
        {"type": "delay", "duration": 0.0, "enabled": True, "description": "快步"},
        {"type": "unknown_bad_type", "enabled": True, "description": "坏步骤"},
    ])
    with patch("builtins.print", lambda *a, **k: None):
        assert engine.start_execution() is True
        join_engine(engine, timeout=15.0)

    assert engine.total_executed_steps == 2400
    assert len(engine.execution_results) == engine.MAX_RETAINED_RESULTS
    assert len(engine.loop_problems) == 1
    assert engine.total_loop_problems == 1200
    assert summaries and summaries[0]["total_executed_steps"] == 2400
    assert errors_emitted and "共 1200 次问题" in errors_emitted[0]
    assert "第 1–1200 轮，失败 1200 次" in errors_emitted[0]


def test_true_infinite_loop_not_capped_at_999999(engine):
    """回归 ISSUE-029：勾选无限循环时启用真无限模式而非硬编码终止上限。"""
    engine.set_execution_settings({
        "loop_execution": True,
        "infinite_loop": True,
        "loop_count": 5,
        "loop_interval": 0.0,
        "speed_factor": 1.0,
    })
    assert engine.infinite_loop is True
