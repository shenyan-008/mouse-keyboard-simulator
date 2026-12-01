"""实际引擎连通实际鼠标后端；仅系统输入接口替换为记录器，不发真实输入。"""

from contextlib import contextmanager
import sys
import threading
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch

from core.engine_core import AutomationEngine, _ExecutionCancelled


BACKENDS = ("pyautogui", "pynput", "win32api")


@contextmanager
def mouse_api_trace(events, on_press=None, fail_press=False):
    def record(action, button, x, y):
        events.append((action, button, x, y))
        if action == "down":
            if on_press:
                on_press.set()
            if fail_press:
                raise RuntimeError("injected press failure")

    fake_pyauto = SimpleNamespace(
        mouseDown=lambda x, y, button: record("down", button, x, y),
        mouseUp=lambda x, y, button: record("up", button, x, y),
    )

    class MouseController:
        position = (0, 0)

        def press(self, button):
            record("down", button, *self.position)

        def release(self, button):
            record("up", button, *self.position)

    mouse_module = ModuleType("pynput.mouse")
    mouse_module.Button = SimpleNamespace(left="left", right="right", middle="middle")
    mouse_module.Listener = object
    mouse_module.Controller = MouseController
    pynput_module = ModuleType("pynput")
    pynput_module.mouse = mouse_module

    flags = {}
    constants = SimpleNamespace()
    for button in ("left", "right", "middle"):
        for action in ("down", "up"):
            flag = object()
            setattr(constants, f"MOUSEEVENTF_{button.upper()}{action.upper()}", flag)
            flags[flag] = (action, button)
    win32api = SimpleNamespace(
        SetCursorPos=lambda position: events.append(("position", position)),
        mouse_event=lambda flag, x, y, data, extra: record(*flags[flag], x, y),
    )
    with patch.dict(sys.modules, {
        "pyautogui": fake_pyauto, "pynput": pynput_module,
        "pynput.mouse": mouse_module, "win32api": win32api, "win32con": constants,
    }):
        yield


def make_engine(backend):
    with patch.object(AutomationEngine, "_detect_libraries", return_value=[backend]):
        engine = AutomationEngine()
    engine.current_library = backend
    return engine


def long_press_step(action="中键长按", duration=1.0):
    return dict(type="mouse", action=action, x=10, y=20, hold_duration=duration,
                pre_delay=0.0, post_delay=0.0)


class MouseLongPressIntegrationTests(unittest.TestCase):
    def test_three_buttons_reach_real_backends_in_order_and_scale_duration(self):
        for backend in BACKENDS:
            for label, button in (("左键", "left"), ("右键", "right"), ("中键", "middle")):
                with self.subTest(backend=backend, button=button):
                    events = []
                    with mouse_api_trace(events):
                        engine = make_engine(backend)
                        engine.speed_factor = 2.0
                        with patch.object(engine, "_sleep_interruptible",
                                          side_effect=lambda seconds: events.append(("wait", seconds))):
                            engine._execute_mouse_action(long_press_step(label + "长按"), 0)
                    self.assertEqual([e for e in events if e[0] != "position"], [
                        ("down", button, 10, 20), ("wait", 0.5), ("up", button, 10, 20),
                    ])

    def test_middle_release_reaches_real_backends_on_wait_failure_or_cancel(self):
        for backend in BACKENDS:
            for error_type in (RuntimeError, _ExecutionCancelled):
                with self.subTest(backend=backend, error_type=error_type):
                    events = []
                    with mouse_api_trace(events):
                        engine = make_engine(backend)
                        with patch.object(engine, "_sleep_interruptible", side_effect=error_type()):
                            with self.assertRaises(error_type):
                                engine._execute_mouse_action(long_press_step(), 0)
                    self.assertEqual([e for e in events if e[0] != "position"], [
                        ("down", "middle", 10, 20), ("up", "middle", 10, 20),
                    ])

    def test_middle_release_is_attempted_even_when_press_raises(self):
        for backend in BACKENDS:
            with self.subTest(backend=backend):
                events = []
                with mouse_api_trace(events, fail_press=True):
                    engine = make_engine(backend)
                    with patch.object(engine, "_sleep_interruptible") as wait:
                        with self.assertRaisesRegex(RuntimeError, "injected press failure"):
                            engine._execute_mouse_action(long_press_step(), 0)
                        wait.assert_not_called()
                self.assertEqual([e for e in events if e[0] != "position"], [
                    ("down", "middle", 10, 20), ("up", "middle", 10, 20),
                ])

    def test_stop_request_interrupts_real_wait_and_releases_middle_button(self):
        for backend in BACKENDS:
            with self.subTest(backend=backend):
                events, errors = [], []
                pressed = threading.Event()
                with mouse_api_trace(events, on_press=pressed):
                    engine = make_engine(backend)
                    engine.is_running = True

                    def execute():
                        try:
                            engine._execute_mouse_action(long_press_step(duration=10.0), 0)
                        except BaseException as exc:
                            errors.append(exc)
                        finally:
                            engine.is_running = False

                    worker = threading.Thread(target=execute, daemon=True)
                    engine.execution_thread = worker
                    worker.start()
                    try:
                        self.assertTrue(pressed.wait(2.0), "middle press was not reached")
                        self.assertTrue(engine.stop_execution())
                        worker.join(2.0)
                        self.assertFalse(worker.is_alive(), "stop did not finish the wait")
                    finally:
                        engine._cancel_event.set()
                        with engine._pause_condition:
                            engine._pause_condition.notify_all()
                        worker.join(2.0)
                    self.assertEqual(len(errors), 1)
                    self.assertIsInstance(errors[0], _ExecutionCancelled)
                self.assertEqual([e for e in events if e[0] != "position"], [
                    ("down", "middle", 10, 20), ("up", "middle", 10, 20),
                ])


if __name__ == "__main__":
    unittest.main()
