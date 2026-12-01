"""鼠标左/右/中键长按专项：真实引擎分发 + 离屏控件，不产生任何真实鼠标事件。"""

import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import sys
import unittest
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

from core.backends.pyautogui_backend import PyAutoGUIBackendMixin
from core.backends.pynput_backend import PynputBackendMixin
from core.backends.win32_backend import Win32BackendMixin
from core.engine_core import AutomationEngine, _ExecutionCancelled
from gui.mouse_control import MouseControlWidget

BACKENDS = ("pyautogui", "pynput", "win32api")


def build_engine(library):
    with patch.object(AutomationEngine, "_detect_libraries", return_value=[library]):
        engine = AutomationEngine()
    engine.current_library = library
    return engine


class Recorder:
    """记录分发到后端的动作与等待时长，不调用真实系统接口。"""

    def __init__(self, engine):
        self.events = []
        self.sleeps = []
        engine._execute_pyautogui_mouse_action = (
            lambda pyautogui_module, action, x, y, step: self.events.append((action, x, y))
        )
        engine._execute_pynput_mouse_action = lambda action, x, y, step: self.events.append((action, x, y))
        engine._execute_win32_mouse_action = lambda action, x, y, step: self.events.append((action, x, y))
        engine._sleep_interruptible = lambda seconds: self.sleeps.append(seconds) or True

    @property
    def actions(self):
        return [item[0] for item in self.events]


def run_mouse_step(library, step, speed=1.0, sleep_error=None):
    engine = build_engine(library)
    engine.speed_factor = speed
    recorder = Recorder(engine)
    if sleep_error is not None:
        def fail_sleep(seconds):
            recorder.sleeps.append(seconds)
            raise sleep_error
        engine._sleep_interruptible = fail_sleep
    error = None
    with patch.dict(sys.modules, {"pyautogui": SimpleNamespace()}):
        try:
            engine._execute_mouse_action(step, 0)
        except BaseException as exc:  # 取消用 BaseException 子类传递
            error = exc
    return recorder, error


def mouse_step(action, hold_duration=None, x=100, y=200):
    step = {
        "type": "mouse", "action": action, "x": x, "y": y,
        "click_count": 1, "scroll_distance": 0, "pre_delay": 0.0, "post_delay": 0.0,
    }
    if hold_duration is not None:
        step["hold_duration"] = hold_duration
    return step


class MouseLongPressEngineTests(unittest.TestCase):
    def test_left_long_press_presses_holds_then_releases(self):
        for backend in BACKENDS:
            with self.subTest(backend=backend):
                recorder, error = run_mouse_step(backend, mouse_step("左键长按", 0.4))
                self.assertIsNone(error)
                self.assertEqual(recorder.actions, ["左键按下", "左键释放"])
                self.assertEqual(recorder.sleeps, [0.4])

    def test_right_long_press_uses_right_button_pair(self):
        for backend in BACKENDS:
            with self.subTest(backend=backend):
                recorder, error = run_mouse_step(backend, mouse_step("右键长按", 0.25))
                self.assertIsNone(error)
                self.assertEqual(recorder.actions, ["右键按下", "右键释放"])
                self.assertEqual(recorder.sleeps, [0.25])

    def test_middle_long_press_uses_middle_button_pair(self):
        for backend in BACKENDS:
            with self.subTest(backend=backend):
                recorder, error = run_mouse_step(backend, mouse_step("中键长按", 0.35))
                self.assertIsNone(error)
                self.assertEqual(recorder.actions, ["中键按下", "中键释放"])
                self.assertEqual(recorder.sleeps, [0.35])

    def test_cancel_during_middle_hold_still_releases_button(self):
        recorder, error = run_mouse_step(
            "win32api", mouse_step("中键长按", 5.0), sleep_error=_ExecutionCancelled()
        )
        self.assertIsInstance(error, _ExecutionCancelled)
        self.assertEqual(recorder.actions, ["中键按下", "中键释放"])

    def test_hold_duration_is_scaled_by_speed_factor(self):
        recorder, error = run_mouse_step("pyautogui", mouse_step("左键长按", 1.0), speed=2.0)
        self.assertIsNone(error)
        self.assertEqual(recorder.sleeps, [0.5])

    def test_cancel_during_hold_still_releases_button(self):
        recorder, error = run_mouse_step("pynput", mouse_step("左键长按", 5.0), sleep_error=_ExecutionCancelled())
        self.assertIsInstance(error, _ExecutionCancelled)
        self.assertEqual(recorder.actions, ["左键按下", "左键释放"])

    def test_missing_or_invalid_hold_duration_defaults_to_zero(self):
        for value in (None, "oops", -3):
            step = mouse_step("左键长按", value)
            recorder, error = run_mouse_step("win32api", step)
            self.assertIsNone(error)
            self.assertEqual(recorder.actions, ["左键按下", "左键释放"])
            self.assertEqual(recorder.sleeps, [])

    def test_normal_click_path_unchanged(self):
        recorder, error = run_mouse_step("pyautogui", mouse_step("左键单击"))
        self.assertIsNone(error)
        self.assertEqual(recorder.actions, ["左键单击"])
        self.assertEqual(recorder.sleeps, [])

    def test_middle_button_is_not_a_long_press_action(self):
        recorder, error = run_mouse_step("pyautogui", mouse_step("中键按下", 1.0))
        self.assertIsNone(error)
        self.assertEqual(recorder.actions, ["中键按下"])
        self.assertEqual(recorder.sleeps, [])


class MouseLongPressWidgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PyQt5.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_long_press_controls_and_roundtrip(self):
        widget = MouseControlWidget()
        widget.action_combo.setCurrentText("左键长按")
        self.assertTrue(widget.hold_duration_spin.isEnabled())
        self.assertFalse(widget.hold_duration_spin.isHidden())
        self.assertTrue(widget.click_count_spin.isHidden())
        self.assertTrue(widget.scroll_distance_spin.isHidden())
        widget.hold_duration_spin.setValue(2.5)
        data = widget.get_step_data()
        self.assertAlmostEqual(data["hold_duration"], 2.5)
        self.assertIn("按住2.50秒", data["description"])
        restored = MouseControlWidget()
        restored.set_step_data(data)
        self.assertAlmostEqual(restored.get_step_data()["hold_duration"], 2.5)

    def test_single_click_shows_only_click_count(self):
        widget = MouseControlWidget()
        widget.action_combo.setCurrentText("左键单击")
        self.assertTrue(widget.click_count_spin.isEnabled())
        self.assertFalse(widget.click_count_spin.isHidden())
        self.assertTrue(widget.hold_duration_spin.isHidden())
        self.assertTrue(widget.scroll_distance_spin.isHidden())
        self.assertEqual(widget.get_step_data()["hold_duration"], 0.0)

    def test_parameter_rows_follow_action(self):
        cases = {
            "左键单击": ("click",),
            "中键单击": ("click",),
            "左键长按": ("hold",),
            "右键长按": ("hold",),
            "中键长按": ("hold",),
            "滚轮向上": ("scroll",),
            "滚轮向下": ("scroll",),
            "移动鼠标": ("move",),
        }
        widget = MouseControlWidget()
        for action, expected in cases.items():
            widget.action_combo.setCurrentText(action)
            with self.subTest(action=action):
                self.assertEqual(not widget.click_count_spin.isHidden(), "click" in expected)
                self.assertEqual(not widget.hold_duration_spin.isHidden(), "hold" in expected)
                self.assertEqual(not widget.scroll_distance_spin.isHidden(), "scroll" in expected)
                self.assertEqual(not widget.relative_move_check.isHidden(), "move" in expected)
                self.assertEqual(not widget.smooth_move_check.isHidden(), "move" in expected)
                self.assertEqual(not widget.move_speed_spin.isHidden(), "move" in expected)

    def test_press_release_and_double_click_hide_all_parameter_rows(self):
        widget = MouseControlWidget()
        for action in ("左键按下", "左键释放", "右键按下", "右键释放", "左键双击", "右键双击"):
            widget.action_combo.setCurrentText(action)
            with self.subTest(action=action):
                self.assertTrue(widget.click_count_spin.isHidden())
                self.assertTrue(widget.hold_duration_spin.isHidden())
                self.assertTrue(widget.scroll_distance_spin.isHidden())
                self.assertTrue(widget.relative_move_check.isHidden())

    def test_old_step_without_hold_duration_still_loads(self):
        widget = MouseControlWidget()
        widget.set_step_data({"type": "mouse", "action": "左键单击", "click_count": 1})
        self.assertEqual(widget.get_step_data()["action"], "左键单击")
        self.assertEqual(widget.get_step_data()["hold_duration"], 0.0)

    def test_scope_includes_middle_long_press(self):
        widget = MouseControlWidget()
        items = [widget.action_combo.itemText(i) for i in range(widget.action_combo.count())]
        self.assertIn("左键长按", items)
        self.assertIn("右键长按", items)
        self.assertIn("中键长按", items)

    def test_middle_long_press_shows_only_hold_duration(self):
        widget = MouseControlWidget()
        widget.action_combo.setCurrentText("中键长按")
        self.assertTrue(widget.hold_duration_spin.isEnabled())
        self.assertFalse(widget.hold_duration_spin.isHidden())
        self.assertTrue(widget.click_count_spin.isHidden())
        self.assertTrue(widget.scroll_distance_spin.isHidden())
        widget.hold_duration_spin.setValue(2.75)
        data = widget.get_step_data()
        self.assertAlmostEqual(data["hold_duration"], 2.75)
        restored = MouseControlWidget()
        restored.set_step_data(data)
        self.assertEqual(restored.get_step_data()["action"], "中键长按")
        self.assertAlmostEqual(restored.get_step_data()["hold_duration"], 2.75)

    def test_detail_panel_applies_long_press_description(self):
        from gui.step_detail_panel import StepDetailPanel
        panel = StepDetailPanel()
        panel.show_step_details({
            "type": "mouse", "action": "左键长按", "hold_duration": 2.0,
            "x": 10, "y": 20, "click_count": 1, "pre_delay": 0.0, "post_delay": 0.0,
            "description": "旧描述", "enabled": True,
        })
        panel.mouse_control.hold_duration_spin.setValue(2.0)
        panel.apply_changes()
        data = panel.get_current_step_data()
        self.assertEqual(data["action"], "左键长按")
        self.assertAlmostEqual(data["hold_duration"], 2.0)
        self.assertIn("按住2.00秒", data["description"])


class MiddleButtonBackendTests(unittest.TestCase):
    def test_pyautogui_middle_press_and_release_branches(self):
        calls = []
        fake = SimpleNamespace(
            mouseDown=lambda *args, **kwargs: calls.append(("down", args, kwargs)),
            mouseUp=lambda *args, **kwargs: calls.append(("up", args, kwargs)),
        )
        runner = object.__new__(PyAutoGUIBackendMixin)
        step = {"click_count": 1, "scroll_distance": 0}
        runner._execute_pyautogui_mouse_action(fake, "中键按下", 10, 20, step)
        runner._execute_pyautogui_mouse_action(fake, "中键释放", 10, 20, step)
        self.assertEqual(calls, [
            ("down", (10, 20), {"button": "middle"}),
            ("up", (10, 20), {"button": "middle"}),
        ])

    def test_pynput_middle_press_and_release_branches(self):
        calls = []
        controller = SimpleNamespace(
            position=None,
            press=lambda button: calls.append(("press", button)),
            release=lambda button: calls.append(("release", button)),
        )
        buttons = SimpleNamespace(left="left", right="right", middle="middle")
        mouse_module = ModuleType("pynput.mouse")
        mouse_module.Button = buttons
        mouse_module.Listener = object
        pynput_module = ModuleType("pynput")
        pynput_module.mouse = SimpleNamespace(Controller=lambda: controller)
        with patch.dict(sys.modules, {"pynput": pynput_module, "pynput.mouse": mouse_module}):
            runner = object.__new__(PynputBackendMixin)
            step = {"click_count": 1, "scroll_distance": 0}
            runner._execute_pynput_mouse_action("中键按下", 10, 20, step)
            runner._execute_pynput_mouse_action("中键释放", 10, 20, step)
        self.assertEqual(calls, [("press", "middle"), ("release", "middle")])
        self.assertEqual(controller.position, (10, 20))

    def test_win32_middle_press_and_release_branches(self):
        calls = []
        fake_api = SimpleNamespace(
            SetCursorPos=lambda position: calls.append(("pos", position)),
            mouse_event=lambda *args: calls.append(("event", args)),
        )
        fake_con = SimpleNamespace(MOUSEEVENTF_MIDDLEDOWN=1, MOUSEEVENTF_MIDDLEUP=2)
        with patch.dict(sys.modules, {"win32api": fake_api, "win32con": fake_con}):
            runner = object.__new__(Win32BackendMixin)
            step = {"click_count": 1, "scroll_distance": 0}
            runner._execute_win32_mouse_action("中键按下", 10, 20, step)
            runner._execute_win32_mouse_action("中键释放", 10, 20, step)
        self.assertEqual(calls, [
            ("pos", (10, 20)),
            ("event", (1, 10, 20, 0, 0)),
            ("pos", (10, 20)),
            ("event", (2, 10, 20, 0, 0)),
        ])

if __name__ == "__main__":
    unittest.main()
