"""真实引擎/后端代码的隔离验证：不会向操作系统发按键或改剪贴板。"""

from contextlib import ExitStack, redirect_stdout
import importlib
import io
import json
from pathlib import Path
import random
import subprocess
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch

from core.engine_core import AutomationEngine
from core.input_interval import RandomInterval, interval_from_step, interval_seconds


ROOT = Path(__file__).resolve().parents[1]
# 当前功能的回归基线：Ctrl+S 修改前，已包含既有大小写与随机间隔修复。
BASELINE = "d46087c"
BACKENDS = ("pyautogui", "pynput", "win32api")
MODULE_NAMES = (
    "core.backends.pyautogui_backend",
    "core.backends.pynput_backend",
    "core.backends.win32_backend",
    "core.engine_core",
)


class Constants:
    def __getattr__(self, name):
        return name


class InputTrace:
    def __init__(self, modules):
        self.modules = modules
        self.events = []
        self.stack = ExitStack()
        self.output = io.StringIO()

    def record(self, name):
        def record_call(*args, **kwargs):
            self.events.append((name, args, kwargs))
        return record_call

    def __enter__(self):
        fake_pyauto = SimpleNamespace(**{
            name: self.record("pyauto." + name)
            for name in ("press", "keyDown", "keyUp", "write")
        })
        controller = SimpleNamespace(**{
            name: self.record("pynput." + name)
            for name in ("press", "release", "type")
        })
        fake_pynput = SimpleNamespace(keyboard=SimpleNamespace(
            Key=Constants(), Controller=lambda: controller,
        ))
        fake_clipboard = SimpleNamespace(**{
            name: self.record("clipboard." + name)
            for name in ("OpenClipboard", "EmptyClipboard", "SetClipboardText", "CloseClipboard")
        })
        self.stack.enter_context(patch.dict(sys.modules, {
            "pyautogui": fake_pyauto,
            "pynput": fake_pynput,
            "win32api": SimpleNamespace(keybd_event=self.record("win32.keybd_event")),
            "win32con": Constants(),
            "win32clipboard": fake_clipboard,
        }))
        for module in self.modules:
            self.stack.enter_context(patch.object(
                module, "time", SimpleNamespace(sleep=self.record("sleep")),
            ))
        self.stack.enter_context(redirect_stdout(self.output))
        return self

    def __exit__(self, *exc):
        return self.stack.__exit__(*exc)

    @property
    def sleeps(self):
        return [args[0] for name, args, _ in self.events if name == "sleep"]


def load_baseline():
    """从本地 Git 读取原版源码到内存，不检出/覆盖任何文件；无历史基线时返回 None。"""
    modules = {}
    safe_dir = str(ROOT).replace("\\", "/")
    for name in MODULE_NAMES:
        path = name.replace(".", "/") + ".py"
        try:
            source = subprocess.check_output(
                ["git", "-c", f"safe.directory={safe_dir}", "show", f"{BASELINE}:{path}"],
                cwd=ROOT,
                stderr=subprocess.DEVNULL,
            )
        except (OSError, subprocess.CalledProcessError):
            return None
        module = ModuleType(name)
        with patch.dict(sys.modules, modules):
            exec(compile(source, f"{BASELINE}:{path}", "exec"), module.__dict__)
        modules[name] = module
    return modules


class InputIntervalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.modules = [importlib.import_module(name) for name in MODULE_NAMES]
        cls.old_modules = load_baseline()
        cls.old_engine = (
            cls.old_modules["core.engine_core"].AutomationEngine
            if cls.old_modules is not None else None
        )

    def _require_baseline(self):
        if self.old_engine is None:
            self.skipTest(f"当前仓库不含历史基线提交 {BASELINE}，跳过旧版对照")

    def run_step(self, step, backend, speed=1.0, loop=0, old=False):
        engine_type = self.old_engine if old else AutomationEngine
        modules = list(self.old_modules.values()) if old else self.modules
        with InputTrace(modules) as trace:
            with patch.object(engine_type, "_detect_libraries", return_value=[backend]):
                engine = engine_type()
            engine.current_library = backend
            engine.speed_factor = speed
            # 真实配置可能启用随机文本；旧/新代码使用同一随机源初态才可比较。
            with patch("core.random_text_engine.random", random.Random(20260920)):
                engine._execute_single_step(step, loop)
        self.assertNotIn("失败", trace.output.getvalue())
        self.assertNotIn("错误:", trace.output.getvalue())
        return trace

    def test_random_keyboard_draws_after_every_key_in_all_backends(self):
        for backend in BACKENDS:
            for mode in ("顺序按下", "切换按键"):
                for speed in (0.5, 1.0, 4.0):
                    with self.subTest(backend=backend, mode=mode, speed=speed):
                        step = dict(type="keyboard", keys=["a", "b", "c"], action_mode=mode,
                                    key_interval=0, key_interval_mode="random",
                                    key_interval_min=0.5, key_interval_max=2.0)
                        with patch("core.input_interval.random.uniform", side_effect=[0.5, 1.3, 2.0]) as draw:
                            trace = self.run_step(step, backend, speed)
                        self.assertEqual(trace.sleeps, [0.5, 1.3, 2.0])
                        self.assertEqual(draw.call_args_list, [((0.5, 2.0),)] * 3)
                        sleep_positions = [i for i, e in enumerate(trace.events) if e[0] == "sleep"]
                        self.assertTrue(all(i > 0 and trace.events[i - 1][0] != "sleep" for i in sleep_positions))
                        if backend == "pyautogui":
                            self.assertEqual([e[2] for e in trace.events if e[0] == "pyauto.press"],
                                             [{"_pause": False}] * 3)

    def test_uppercase_keyboard_keys_are_sent_with_shift(self):
        step = dict(type="keyboard", keys=["A", "b"], action_mode="顺序按下",
                    key_interval=0.0, key_interval_mode="fixed")
        trace = self.run_step(step, "pyautogui")
        names = [event[0] for event in trace.events]
        self.assertEqual(names[:4], ["pyauto.keyDown", "pyauto.press", "pyauto.keyUp", "pyauto.press"])
        self.assertEqual(trace.events[0][1], ("shift",))
        self.assertEqual(trace.events[1][1], ("a",))
        self.assertEqual(trace.events[3][1], ("b",))

    def test_random_text_draws_after_every_character_in_all_backends(self):
        for backend in BACKENDS:
            for speed in (0.5, 1.0, 4.0):
                with self.subTest(backend=backend, speed=speed):
                    step = dict(type="text", text="ab3", simulate_typing=True,
                                text_interval=0, text_interval_mode="random",
                                text_interval_min=0.5, text_interval_max=2.0)
                    with patch("core.input_interval.random.uniform", side_effect=[0.73, 1.86, 1.12]) as draw:
                        trace = self.run_step(step, backend, speed)
                    self.assertEqual(trace.sleeps, [0.73, 1.86, 1.12])
                    self.assertEqual(draw.call_count, 3)
                    if backend == "pyautogui":
                        writes = [e for e in trace.events if e[0] == "pyauto.write"]
                        self.assertEqual([e[1][0] for e in writes], list("ab3"))
                        self.assertEqual([e[2] for e in writes], [{"_pause": False}] * 3)

    def test_expanded_keyboard_repeats_also_redraw(self):
        for backend in BACKENDS:
            step = dict(type="keyboard", keys=["a"], action_mode="顺序按下",
                        key_interval_mode="random", key_interval_min=0.5, key_interval_max=2.0,
                        increment_config={"enabled": True, "keyboard": {
                            "key_0": {"repeat_enabled": True, "repeat_step": 1},
                        }})
            with patch("core.input_interval.random.uniform", side_effect=[0.6, 1.1, 1.9]) as draw:
                trace = self.run_step(step, backend, loop=2)
            self.assertEqual(trace.sleeps, [0.6, 1.1, 1.9])
            self.assertEqual(draw.call_count, 3)

    def test_non_typing_text_keeps_bulk_input(self):
        for backend in BACKENDS:
            step = dict(type="text", text="abc", simulate_typing=False,
                        text_interval_mode="random", text_interval_min=0.5, text_interval_max=2.0)
            with patch("core.input_interval.random.uniform") as draw:
                actual = self.run_step(step, backend)
            self.assertEqual(actual.sleeps, [])
            draw.assert_not_called()
            if self.old_engine is not None:
                baseline_step = {k: v for k, v in step.items() if not k.startswith("text_interval_")}
                self.assertEqual(actual.events, self.run_step(baseline_step, backend, old=True).events)

    def test_chinese_routes_to_win32_and_preserves_auto_enter(self):
        step = dict(type="text", text="中A文", simulate_typing=True, auto_enter=True,
                    text_interval_mode="random", text_interval_min=0.5, text_interval_max=2.0)
        with InputTrace(self.modules) as trace:
            with patch.object(AutomationEngine, "_detect_libraries", return_value=list(BACKENDS)):
                engine = AutomationEngine()
            with patch("core.input_interval.random.uniform", side_effect=[0.5, 1.0, 2.0]):
                engine._execute_text_action(step, 0)
        self.assertEqual(trace.sleeps, [0.5, 1.0, 2.0, 0.1])
        texts = [e[1][0] for e in trace.events if e[0] == "clipboard.SetClipboardText"]
        self.assertEqual(texts, list("中A文"))
        self.assertFalse(any(e[0].startswith("pyauto") for e in trace.events))
        self.assertEqual(trace.events[-1][1][0], "VK_RETURN")

    def test_equal_and_zero_intervals(self):
        for backend in BACKENDS:
            for value in (0.0, 0.5):
                for kind, field in (("keyboard", "key_interval"), ("text", "text_interval")):
                    step = dict(type=kind, keys=["a", "b"], action_mode="顺序按下",
                                text="ab", simulate_typing=True,
                                **{field + "_mode": "random", field + "_min": value, field + "_max": value})
                    with patch("core.input_interval.random.uniform", return_value=value) as draw:
                        trace = self.run_step(step, backend)
                    self.assertEqual(draw.call_count, 2)
                    self.assertTrue(all(t == value for t in trace.sleeps))
                    if kind == "text" and backend == "pyautogui":
                        self.assertEqual([e[1][0] for e in trace.events if e[0] == "pyauto.write"], list("ab"))

    def test_invalid_ranges_are_rejected_and_fixed_ignores_unused_range(self):
        for minimum, maximum in ((-1, 2), (2, 0.5), (float("nan"), 2), (0, float("inf"))):
            with self.assertRaises(ValueError):
                interval_from_step({"key_interval_mode": "random", "key_interval_min": minimum,
                                    "key_interval_max": maximum}, "key_interval")
        self.assertEqual(interval_from_step({"key_interval": 0.7, "key_interval_min": -1}, "key_interval"), 0.7)

    def test_real_random_source_stays_in_bounds(self):
        values = [interval_seconds(RandomInterval(0.5, 2.0), 4) for _ in range(500)]
        self.assertTrue(all(0.5 <= value <= 2.0 for value in values))
        self.assertGreater(len(set(values)), 1)

    def test_fixed_text_keeps_step_start_speed_even_if_speed_changes_during_input(self):
        variants = (False, True) if self.old_engine is not None else (False,)
        for backend, module_name, method, event_name in (
            ("pyautogui", "pyautogui", "write", "pyauto.write"),
            ("pynput", "pynput", "type", "pynput.type"),
            ("win32api", "win32clipboard", "SetClipboardText", "clipboard.SetClipboardText"),
        ):
            for old in variants:
                engine_type = self.old_engine if old else AutomationEngine
                modules = list(self.old_modules.values()) if old else self.modules
                with InputTrace(modules) as trace:
                    with patch.object(engine_type, "_detect_libraries", return_value=[backend]):
                        engine = engine_type()
                    engine.speed_factor = 2
                    def input_and_change_speed(*args, **kwargs):
                        trace.record(event_name)(*args, **kwargs)
                        engine.speed_factor = 4
                    target = sys.modules[module_name]
                    if backend == "pynput":
                        target = target.keyboard.Controller()
                    with patch.object(target, method, side_effect=input_and_change_speed):
                        engine._execute_text_action(dict(type="text", text="ab", simulate_typing=True,
                                                         text_interval=0.6), 0)
                self.assertEqual(trace.sleeps, [0.3, 0.3])

    def test_old_and_new_fixed_paths_match_for_modes_and_typing(self):
        self._require_baseline()
        steps = [dict(type="keyboard", keys=["Ctrl", "a"], action_mode=mode,
                      hold_duration=0.3, pre_delay=0.2, post_delay=0.4, key_interval=interval)
                 for mode in ("同时按下", "顺序按下", "切换按键", "长按") for interval in (0, 0.5)]
        steps += [dict(type="text", text="aB3", simulate_typing=typing, text_interval=interval,
                       auto_enter=True, pre_delay=0.2, post_delay=0.4)
                  for typing in (True, False) for interval in (0, 0.5)]
        for backend in BACKENDS:
            for speed in (0.5, 1.0, 4.0):
                for step in steps:
                    with self.subTest(backend=backend, speed=speed, step=step):
                        self.assertEqual(self.run_step(step, backend, speed).events,
                                         self.run_step(step, backend, speed, old=True).events)

    def test_combo_and_hold_do_not_consume_random_values(self):
        for backend in BACKENDS:
            for mode in ("同时按下", "长按"):
                step = dict(type="keyboard", keys=["Ctrl", "a"], action_mode=mode,
                            hold_duration=0.4, key_interval_mode="random",
                            key_interval_min=0.5, key_interval_max=2)
                with patch("core.input_interval.random.uniform") as draw:
                    actual = self.run_step(step, backend)
                draw.assert_not_called()
                if self.old_engine is not None:
                    old = {k: v for k, v in step.items() if not k.startswith("key_interval_")}
                    self.assertEqual(actual.events, self.run_step(old, backend, old=True).events)

    def test_read_only_real_configs_match_baseline(self):
        self._require_baseline()
        config_files = [p for p in [ROOT / "config.json", *sorted((ROOT / "configs").glob("*.json"))] if p.exists()]
        if not config_files:
            self.skipTest("当前仓库不含本地个人配置文件，跳过本地配置基线对照")

        def steps_in(value):
            if isinstance(value, dict):
                if value.get("type") in ("keyboard", "text"):
                    yield value
                else:
                    for nested in value.values():
                        yield from steps_in(nested)
            elif isinstance(value, list):
                for nested in value:
                    yield from steps_in(nested)

        def hits_fixed_legacy_bug(step, backend):
            # 基线 d46087c 存在两项已知缺陷（已由 ISSUE-025 / ISSUE-026 修复）：
            # 1) NumEnter 在 pyautogui/pynput/win32 三后端未映射或被丢弃；
            # 2) Win32 逐字输入丢弃除 ' .,!?;:' 之外的 ASCII 标点符号。
            if step.get("type") == "keyboard" and backend in ("pyautogui", "pynput", "win32api"):
                if any(str(k).lower() == "numenter" for k in step.get("keys", [])):
                    return True
            if step.get("type") == "text" and backend == "win32api" and step.get("simulate_typing"):
                text = step.get("text", "")
                if any(ord(c) < 128 and c not in "\n\t\r .,!?;:" and not c.isalnum() for c in text):
                    return True
            return False

        count = 0
        improved = 0
        for path in config_files:
            for step in steps_in(json.loads(path.read_text(encoding="utf-8-sig"))):
                if any(step.get(field + "_mode") == "random" for field in ("key_interval", "text_interval")):
                    continue
                for backend in BACKENDS:
                    with self.subTest(path=path.name, backend=backend, index=count):
                        actual = self.run_step(step, backend).events
                        legacy = self.run_step(step, backend, old=True).events
                        if hits_fixed_legacy_bug(step, backend):
                            # 新版应正确补全旧版丢失的按键/符号事件，而非退回静默丢弃
                            self.assertGreaterEqual(len(actual), len(legacy))
                            improved += 1
                        else:
                            self.assertEqual(actual, legacy)
                count += 1
        self.assertGreater(count, 0)
        print(f"REAL_CONFIG_BASELINE_COMPARISONS: {count} steps x 3 backends (mocked OS input; {improved} improved over d46087c)")


if __name__ == "__main__":
    unittest.main()
