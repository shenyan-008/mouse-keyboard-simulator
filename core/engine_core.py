"""自动化执行引擎核心"""

import itertools
import os
import sys
import time
import threading
from collections import OrderedDict, deque
from contextlib import contextmanager
from copy import deepcopy
from time import monotonic as _monotonic
from PyQt5.QtCore import QObject, pyqtSignal, QTimer

from core.engine_increment import IncrementMixin
from core.input_interval import RandomInterval, interval_enabled, interval_from_step, interval_seconds
from core.backends.pyautogui_backend import PyAutoGUIBackendMixin
from core.backends.pynput_backend import PynputBackendMixin
from core.backends.win32_backend import Win32BackendMixin


class _ExecutionCancelled(BaseException):
    """内部控制流异常：中止当前动作并跳过普通后端错误捕获。"""


# 鼠标长按动作 -> (按下动作, 松开动作)；按住时长来自步骤字段 hold_duration。
_MOUSE_LONG_PRESS_ACTIONS = {
    "左键长按": ("左键按下", "左键释放"),
    "右键长按": ("右键按下", "右键释放"),
    "中键长按": ("中键按下", "中键释放"),
}

# GUI 动作名与后端历史动作名统一映射，确保两者完全兼容。
_MOUSE_ACTION_ALIASES = {
    "移动鼠标": "鼠标移动",
    "拖拽操作": "拖拽到",
}

_MOUSE_PRESS_TO_RELEASE = {
    "左键按下": "左键释放",
    "右键按下": "右键释放",
    "中键按下": "中键释放",
}

_SUPPORTED_MOUSE_ACTIONS = frozenset({
    "左键单击", "右键单击", "中键单击",
    "左键双击", "右键双击", "中键双击",
    "左键按下", "左键释放", "右键按下", "右键释放", "中键按下", "中键释放",
    "鼠标移动", "拖拽到",
    "滚轮向上", "滚轮向下", "滚轮向左", "滚轮向右",
})


class AutomationEngine(
    IncrementMixin,
    PyAutoGUIBackendMixin,
    PynputBackendMixin,
    Win32BackendMixin,
    QObject
):
    """自动化引擎类"""

    execution_started = pyqtSignal()
    execution_finished = pyqtSignal()
    execution_paused = pyqtSignal()
    execution_resumed = pyqtSignal()
    execution_error = pyqtSignal(str)
    execution_summary = pyqtSignal(dict)

    step_started = pyqtSignal(int, dict)
    step_executed = pyqtSignal(int, dict)
    step_result = pyqtSignal(int, dict)
    progress_updated = pyqtSignal(int, int)
    loop_progress_updated = pyqtSignal(int, int)

    countdown_started = pyqtSignal(float)
    countdown_stopped = pyqtSignal()
    next_operation_preview = pyqtSignal(str)

    MAX_RETAINED_RESULTS = 500
    MAX_PROBLEM_GROUPS = 200
    UI_SIGNAL_MIN_INTERVAL = 0.033  # 高频长跑时最多约 30Hz 刷新 UI，防止事件队列洪泛

    def __init__(self):
        super().__init__()
        self.steps = []
        self.is_running = False
        self.is_paused = False
        self.current_step = 0
        self.loop_count = 1
        self.infinite_loop = False
        self.current_loop = 0
        self.delay_between_actions = 0.1
        self.execution_thread = None
        self.loop_interval = 1.0
        self.speed_factor = 1.0
        self._execution_lock = threading.Lock()
        self._pause_condition = threading.Condition()
        self._cancel_event = threading.Event()
        self._stop_requested = False
        self.last_execution_status = "idle"
        self.execution_results = deque(maxlen=self.MAX_RETAINED_RESULTS)
        self.total_executed_steps = 0
        self.loop_execution_enabled = False
        self.loop_problems = []
        self._loop_problem_groups = OrderedDict()
        self.total_loop_problems = 0
        self._held_mouse_buttons = []

        self.available_libraries = self._detect_libraries()
        self.current_library = self._select_best_library()

    def _detect_libraries(self):
        """检测可用的自动化库"""
        libraries = []

        try:
            import pyautogui
            libraries.append("pyautogui")
        except ImportError:
            pass

        try:
            import pynput
            libraries.append("pynput")
        except ImportError:
            pass

        try:
            import win32api
            libraries.append("win32api")
        except ImportError:
            pass

        return libraries

    def _select_best_library(self):
        """选择最佳的自动化库"""
        if "pyautogui" in self.available_libraries:
            return "pyautogui"
        elif "pynput" in self.available_libraries:
            return "pynput"
        elif "win32api" in self.available_libraries:
            return "win32api"
        else:
            return None

    def get_available_libraries(self):
        """获取可用的自动化库列表"""
        return self.available_libraries

    def set_current_library(self, library_name):
        """设置当前使用的库"""
        if library_name in self.available_libraries:
            self.current_library = library_name
            return True
        return False

    def set_steps(self, steps):
        """设置要执行的步骤"""
        self.steps = deepcopy(steps) if steps else []

    def set_loop_count(self, count):
        """设置循环次数"""
        self.infinite_loop = False
        self.loop_count = max(1, count)

    def set_delay(self, delay):
        """设置动作间延迟"""
        self.delay_between_actions = max(0, delay)

    def _effective_speed(self):
        """返回保证为正的执行速度倍率，防止外部非法值导致除零。"""
        try:
            value = float(self.speed_factor)
            return value if value > 0 else 1.0
        except (TypeError, ValueError):
            return 1.0

    def set_execution_settings(self, settings):
        """设置执行参数"""
        self.loop_execution_enabled = bool(settings.get("loop_execution", False))
        if self.loop_execution_enabled:
            if settings.get("infinite_loop", False):
                self.infinite_loop = True
                self.loop_count = 999999
            else:
                self.infinite_loop = False
                self.loop_count = max(1, int(settings.get("loop_count", 10)))
        else:
            self.infinite_loop = False
            self.loop_count = 1

        self.loop_interval = max(0.0, float(settings.get("loop_interval", 1.0) or 0.0))
        speed = float(settings.get("speed_factor", 1.0) or 1.0)
        self.speed_factor = speed if speed > 0 else 1.0

        loop_text = "无限次" if (self.infinite_loop or self.loop_count >= 999999) else f"{self.loop_count}次"
        print(f"📋 应用执行设置: 循环{loop_text}, 间隔{self.loop_interval}秒, 速度{self.speed_factor}x")

    def start_execution(self):
        """开始执行"""
        with self._execution_lock:
            if self.is_running or (self.execution_thread and self.execution_thread.is_alive()):
                return False

            if not self.steps:
                self.last_execution_status = "failed"
                self.execution_error.emit("没有可执行的步骤")
                return False

            if not self.current_library:
                self.last_execution_status = "failed"
                self.execution_error.emit("没有可用的自动化库")
                return False

            self._cancel_event.clear()
            self._stop_requested = False
            self.execution_results = deque(maxlen=self.MAX_RETAINED_RESULTS)
            self.total_executed_steps = 0
            self._loop_problem_groups = OrderedDict()
            self.loop_problems = []
            self.total_loop_problems = 0
            self.last_execution_status = "running"
            self.is_running = True
            self.is_paused = False
            self.current_step = 0
            self.current_loop = 0

            self.execution_thread = threading.Thread(target=self._execute_steps)
            self.execution_thread.daemon = True
            self.execution_thread.start()

        self.execution_started.emit()
        return True

    def pause_execution(self):
        """暂停执行"""
        with self._pause_condition:
            if self.is_running and not self.is_paused and not self._cancel_event.is_set():
                self.is_paused = True
                self._pause_condition.notify_all()
            else:
                return False
        self.execution_paused.emit()
        return True

    def resume_execution(self):
        """恢复执行"""
        with self._pause_condition:
            if self.is_running and self.is_paused and not self._cancel_event.is_set():
                self.is_paused = False
                self._pause_condition.notify_all()
            else:
                return False
        self.execution_resumed.emit()
        return True

    def stop_execution(self):
        """停止执行"""
        with self._pause_condition:
            thread_alive = bool(self.execution_thread and self.execution_thread.is_alive())
            if not self.is_running and not thread_alive:
                return False
            self._stop_requested = True
            self._cancel_event.set()
            self.is_paused = False
            self._pause_condition.notify_all()
        print("🛑 已发送停止执行请求，等待执行线程收尾")
        return True

    def is_paused_state(self):
        """获取暂停状态"""
        return self.is_paused

    def toggle_pause(self):
        """切换暂停状态"""
        if self.is_running:
            if self.is_paused:
                self.resume_execution()
            else:
                self.pause_execution()

    def _wait_interruptible(self, seconds=0.0):
        """等待指定时长，同时响应暂停和停止请求；暂停期间冻结剩余计时。"""
        remaining = max(0.0, float(seconds or 0.0))
        last_tick = _monotonic()
        while True:
            if self._cancel_event.is_set():
                raise _ExecutionCancelled()

            with self._pause_condition:
                if self.is_paused:
                    while self.is_paused and not self._cancel_event.is_set():
                        self._pause_condition.wait(timeout=0.1)
                    if self._cancel_event.is_set():
                        raise _ExecutionCancelled()
                    last_tick = _monotonic()
                    continue

                now = _monotonic()
                remaining -= max(0.0, now - last_tick)
                last_tick = now
                if remaining <= 0:
                    return True
                self._pause_condition.wait(timeout=min(0.05, remaining))

    def _checkpoint(self):
        """在无等待的动作边界检查暂停/停止状态。"""
        return self._wait_interruptible(0.0)

    def _check_interrupt(self):
        """兼容平台辅助模块的暂停/急停检查入口。"""
        return self._checkpoint()

    def _sleep_interruptible(self, seconds):
        """后端统一使用的可中断等待入口。"""
        if self.execution_thread is None or threading.current_thread() is not self.execution_thread:
            time.sleep(max(0.0, float(seconds or 0.0)))
            return True
        return self._wait_interruptible(seconds)

    def _record_loop_problem(self, loop, step_index, result):
        """以 O(1) 有界分组聚合记录循环执行期间的问题，杜绝长跑内存增长。"""
        self.total_loop_problems += 1
        err_type = result.get("error_type", "")
        err_msg = result.get("error_message", "")
        key = (step_index, err_type, err_msg)
        entry = self._loop_problem_groups.get(key)
        if entry is None:
            if len(self._loop_problem_groups) >= self.MAX_PROBLEM_GROUPS:
                overflow_key = (-1, "Overflow", "更多不同错误已省略")
                entry = self._loop_problem_groups.get(overflow_key)
                if entry is None:
                    entry = {
                        "loop": loop,
                        "first_loop": loop,
                        "last_loop": loop,
                        "count": 0,
                        "step_index": step_index,
                        "description": "其余不同错误汇总",
                        "error_type": "Overflow",
                        "error_message": "错误种类超过上限，已合并计数",
                    }
                    self._loop_problem_groups[overflow_key] = entry
                    self.loop_problems.append(entry)
            else:
                entry = {
                    "loop": loop,
                    "first_loop": loop,
                    "last_loop": loop,
                    "count": 0,
                    "step_index": step_index,
                    "description": result["description"],
                    "error_type": err_type,
                    "error_message": err_msg,
                }
                self._loop_problem_groups[key] = entry
                self.loop_problems.append(entry)
        entry["count"] += 1
        entry["last_loop"] = loop

    def _execute_steps(self):
        """执行步骤的主循环（恒定 O(1) 内存、真无限循环、高频 UI 刷新节流）。"""
        execution_status = "completed"
        last_ui_emit_ts = 0.0
        total_steps_count = len(self.steps)
        enabled_steps = [
            (step_index, step)
            for step_index, step in enumerate(self.steps)
            if step.get("enabled", True)
        ]
        for step_index, step in enumerate(self.steps):
            if not step.get("enabled", True):
                print(f"🔇 跳过禁用的步骤 {step_index + 1}: {step.get('description', '未知操作')}")

        loop_iter = itertools.count(0) if self.infinite_loop else range(self.loop_count)
        signal_total_loops = -1 if self.infinite_loop else self.loop_count

        try:
            for loop in loop_iter:
                self._checkpoint()

                self.current_loop = loop
                is_final_loop = (not self.infinite_loop) and (loop == self.loop_count - 1)

                for pos_idx, (step_index, step) in enumerate(enabled_steps):
                    self._checkpoint()

                    self.current_step = step_index
                    now_ts = _monotonic()
                    is_final_step = is_final_loop and (pos_idx == len(enabled_steps) - 1)
                    emit_ui = (
                        self.total_executed_steps < 50
                        or is_final_step
                        or (now_ts - last_ui_emit_ts) >= self.UI_SIGNAL_MIN_INTERVAL
                    )
                    if emit_ui:
                        last_ui_emit_ts = now_ts
                        self.progress_updated.emit(step_index, total_steps_count)
                        self.loop_progress_updated.emit(min(loop, 2_000_000_000), signal_total_loops)
                        self.step_started.emit(step_index, step)
                        print(f"🎯 执行步骤 {step_index + 1}/{total_steps_count}: {step.get('description', '未知操作')}")

                    started_at = _monotonic()
                    try:
                        result_status = self._execute_single_step(step, loop)
                        result = self._make_step_result(
                            step_index, step, result_status, started_at)
                    except _ExecutionCancelled:
                        result = self._make_step_result(
                            step_index, step, "cancelled", started_at)
                    except Exception as exc:
                        result = self._make_step_result(
                            step_index, step, "failed", started_at, exc)

                    self.total_executed_steps += 1
                    self.execution_results.append(result)
                    if emit_ui or result["status"] in ("cancelled", "failed"):
                        self.step_result.emit(step_index, result)
                    if result["status"] == "success":
                        if emit_ui:
                            self.step_executed.emit(step_index, step)
                            print(f"✅ 步骤 {step_index + 1} 执行完成")
                    elif result["status"] == "skipped":
                        if emit_ui:
                            print(f"⏭️ 步骤 {step_index + 1} 已跳过")
                    elif result["status"] == "cancelled":
                        execution_status = "cancelled"
                        break
                    else:
                        if self.loop_execution_enabled:
                            self._record_loop_problem(loop, step_index, result)
                            if emit_ui:
                                print(f"⚠️ 第 {loop + 1} 轮 步骤 {step_index + 1} 失败，已忽略并继续: {result.get('error_message', '')}")
                        else:
                            execution_status = "failed"
                            self.execution_error.emit(result["error_message"])
                            break

                    if self.delay_between_actions > 0:
                        adjusted_delay = self.delay_between_actions / self._effective_speed()
                        self._sleep_interruptible(adjusted_delay)

                if execution_status != "completed":
                    break

                has_more_loops = self.infinite_loop or (loop < self.loop_count - 1)
                if has_more_loops and self.loop_interval > 0:
                    adjusted_interval = self.loop_interval / self._effective_speed()
                    self.countdown_started.emit(adjusted_interval)

                    self._sleep_interruptible(adjusted_interval)
                    self.countdown_stopped.emit()

        except _ExecutionCancelled:
            execution_status = "cancelled"
        except Exception as e:
            execution_status = "failed"
            self.execution_error.emit(f"执行错误: {str(e)}")
        finally:
            self._release_held_mouse_buttons()
            with self._pause_condition:
                self.last_execution_status = execution_status
                self.is_running = False
                self.is_paused = False
                self._pause_condition.notify_all()
            self._report_loop_problems_if_any(execution_status)
            self.execution_summary.emit({
                "status": execution_status,
                "total_executed_steps": self.total_executed_steps,
                "results": list(self.execution_results),
            })
            self.execution_finished.emit()

    def _report_loop_problems_if_any(self, execution_status):
        """循环模式下，把本轮执行收集到的问题一次性汇总上报，不中途弹窗。"""
        if not self.loop_problems:
            return
        if execution_status == "cancelled":
            headline = "循环执行已被停止，以下为停止前出现的问题"
        elif execution_status == "failed":
            headline = "循环执行已中断，以下为中断前出现的问题"
        else:
            headline = "本次循环执行已完成，以下为执行期间出现的问题（按你的要求未中断作业，已继续执行完毕）"
        self.execution_error.emit(self._format_loop_problems(headline))

    def _format_loop_problems(self, headline):
        """按“步骤 + 错误”分组，汇总所有问题及出现次数与轮次范围。"""
        grouped = {}
        order = []
        total_count = 0
        for item in self.loop_problems:
            key = (item["step_index"], item.get("error_type", ""), item.get("error_message", ""))
            item_count = int(item.get("count", 1) or 1)
            first_loop = int(item.get("first_loop", item.get("loop", 0)))
            last_loop = int(item.get("last_loop", item.get("loop", first_loop)))
            total_count += item_count
            entry = grouped.get(key)
            if entry is None:
                entry = {
                    "count": item_count,
                    "first_loop": first_loop,
                    "last_loop": last_loop,
                    "description": item["description"],
                }
                grouped[key] = entry
                order.append(key)
            else:
                entry["count"] += item_count
                entry["first_loop"] = min(entry["first_loop"], first_loop)
                entry["last_loop"] = max(entry["last_loop"], last_loop)

        if self.total_loop_problems > total_count:
            total_count = self.total_loop_problems

        lines = [f"{headline}：共 {total_count} 次问题。"]
        for index, key in enumerate(order, 1):
            entry = grouped[key]
            if entry["first_loop"] == entry["last_loop"]:
                loop_text = f"第 {entry['first_loop'] + 1} 轮"
            else:
                loop_text = f"第 {entry['first_loop'] + 1}–{entry['last_loop'] + 1} 轮"
            lines.append("")
            lines.append(
                f"{index}. 步骤 {key[0] + 1}：{entry['description']}"
                f"（{loop_text}，失败 {entry['count']} 次）"
            )
            lines.append(f"   原因：{key[2]}")
        return "\n".join(lines)

    @staticmethod
    def _make_step_result(step_index, step, status, started_at, error=None):
        result = {
            "step_index": step_index,
            "status": status,
            "duration": max(0.0, _monotonic() - started_at),
            "description": step.get("description", f"步骤 {step_index + 1}"),
        }
        if error is not None:
            result["error_type"] = type(error).__name__
            result["error_message"] = (
                f"步骤 {step_index + 1} 执行失败: {result['description']} - {error}"
            )
        elif status == "cancelled":
            result["error_type"] = "ExecutionCancelled"
            result["error_message"] = f"步骤 {step_index + 1} 已取消"
        else:
            result["error_type"] = ""
            result["error_message"] = ""
        return result

    def _execute_single_step(self, step, loop_iteration):
        """执行单个步骤"""
        step_type = step.get("type", "")
        if step_type == "mouse":
            result = self._execute_mouse_action(step, loop_iteration)
        elif step_type == "keyboard":
            result = self._execute_keyboard_action(step, loop_iteration)
        elif step_type == "text":
            result = self._execute_text_action(step, loop_iteration)
        elif step_type == "delay":
            result = self._execute_delay_action(step)
        else:
            raise ValueError(f"未知的步骤类型: {step_type}")

        return result or "success"

    def _get_screen_center(self):
        """获取主屏幕中心坐标。"""
        if sys.platform == "darwin":
            from core.platform_macos import get_macos_screen_center
            return get_macos_screen_center()
        try:
            import ctypes
            user32 = ctypes.windll.user32
            width = user32.GetSystemMetrics(0)
            height = user32.GetSystemMetrics(1)
            if width > 0 and height > 0:
                return width // 2, height // 2
        except Exception:
            pass
        if self.current_library == "pyautogui":
            import pyautogui
            size = pyautogui.size()
            return int(size[0]) // 2, int(size[1]) // 2
        raise RuntimeError("无法获取屏幕尺寸以计算相对屏幕中心坐标")

    def _get_cursor_position(self):
        """获取当前鼠标指针位置。"""
        if self.current_library == "pyautogui":
            import pyautogui
            pos = pyautogui.position()
            return int(pos[0]), int(pos[1])
        if self.current_library == "pynput":
            from pynput import mouse
            pos = mouse.Controller().position
            return int(pos[0]), int(pos[1])
        if self.current_library == "win32api":
            import win32api
            pos = win32api.GetCursorPos()
            return int(pos[0]), int(pos[1])
        import ctypes
        class _POINT(ctypes.Structure):
            _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]
        pt = _POINT()
        if ctypes.windll.user32.GetCursorPos(ctypes.byref(pt)):
            return int(pt.x), int(pt.y)
        raise RuntimeError("无法获取当前鼠标位置")

    def _get_foreground_window_origin(self):
        """获取当前目标活动窗口左上角坐标（若前台为本程序自身窗口，自动匹配下层外部可见窗口）。"""
        from core.window_locator import get_target_window_origin
        return get_target_window_origin(prefer_external_to_pid=os.getpid())

    def _resolve_mouse_position(self, step, loop_iteration):
        """解析鼠标目标坐标（支持绝对坐标、相对屏幕中心、相对当前位置、相对窗口与循环步进）。"""
        relative_mode = step.get("relative_mode", "绝对坐标")
        x = int(step.get("x", 0) or 0)
        y = int(step.get("y", 0) or 0)
        offset_x = int(step.get("offset_x", 0) or 0)
        offset_y = int(step.get("offset_y", 0) or 0)

        if relative_mode in ("", "绝对坐标", None):
            base_x, base_y = x, y
        elif relative_mode == "相对屏幕中心":
            cx, cy = self._get_screen_center()
            base_x, base_y = cx + offset_x, cy + offset_y
        elif relative_mode == "相对当前位置":
            cx, cy = self._get_cursor_position()
            base_x, base_y = cx + offset_x, cy + offset_y
        elif relative_mode == "相对窗口":
            wx, wy = self._get_foreground_window_origin()
            base_x, base_y = wx + offset_x, wy + offset_y
        else:
            raise ValueError(f"不支持的位置模式: {relative_mode}")

        increment_config = step.get("increment_config", {})
        if increment_config.get("enabled", False):
            mouse_config = increment_config.get("mouse", {})
            base_x += int(mouse_config.get("x_offset", 0) or 0) * loop_iteration
            base_y += int(mouse_config.get("y_offset", 0) or 0) * loop_iteration
        return base_x, base_y

    @contextmanager
    def _with_mouse_modifiers(self, modifiers):
        """在鼠标操作期间按住修饰键，操作结束/异常/取消时逆序无条件释放。"""
        normalized = [str(m).strip().lower() for m in (modifiers or []) if str(m).strip()]
        if not normalized:
            yield
            return

        pressed = []
        lib = self.current_library
        try:
            if lib == "pyautogui":
                import pyautogui
                meta_name = "command" if sys.platform == "darwin" else "winleft"
                py_map = {"ctrl": "ctrl", "shift": "shift", "alt": "alt", "cmd": meta_name, "command": meta_name, "meta": meta_name}
                for mod in normalized:
                    target = py_map.get(mod, mod)
                    pyautogui.keyDown(target)
                    pressed.append(("pyautogui", pyautogui, target))
            elif lib == "pynput":
                from pynput import keyboard
                kbd = keyboard.Controller()
                cmd_key = getattr(keyboard.Key, "cmd", None)
                key_map = {
                    "ctrl": keyboard.Key.ctrl,
                    "shift": keyboard.Key.shift,
                    "alt": keyboard.Key.alt,
                    "cmd": cmd_key,
                    "command": cmd_key,
                    "meta": cmd_key,
                }
                for mod in normalized:
                    target = key_map.get(mod)
                    if target is None:
                        raise ValueError(f"不支持的鼠标修饰键: {mod}")
                    kbd.press(target)
                    pressed.append(("pynput", kbd, target))
            elif lib == "win32api":
                import win32api
                import win32con
                vk_map = {"ctrl": win32con.VK_CONTROL, "shift": win32con.VK_SHIFT, "alt": win32con.VK_MENU}
                for mod in normalized:
                    vk = vk_map.get(mod)
                    if vk is None:
                        raise ValueError(f"不支持的鼠标修饰键: {mod}")
                    win32api.keybd_event(vk, 0, 0, 0)
                    pressed.append(("win32api", (win32api, win32con), vk))
            else:
                raise RuntimeError(f"无可用的自动化库执行鼠标修饰键: {lib}")
            yield
        finally:
            for kind, handle, key_obj in reversed(pressed):
                try:
                    if kind == "pyautogui":
                        handle.keyUp(key_obj)
                    elif kind == "pynput":
                        handle.release(key_obj)
                    elif kind == "win32api":
                        api, con = handle
                        api.keybd_event(key_obj, 0, con.KEYEVENTF_KEYUP, 0)
                except Exception:
                    pass

    def _release_held_mouse_buttons(self):
        """在执行线程收尾时，兜底释放尚未成对释放的独立鼠标按下按键。"""
        held = list(self._held_mouse_buttons)
        self._held_mouse_buttons.clear()
        for release_action, x, y in reversed(held):
            try:
                self._dispatch_mouse_action(release_action, x, y, {})
            except Exception:
                pass

    def _execute_mouse_action(self, step, loop_iteration):
        """执行鼠标操作"""
        try:
            raw_action = step.get("action", "左键单击")
            action = _MOUSE_ACTION_ALIASES.get(raw_action, raw_action)
            if action not in _MOUSE_LONG_PRESS_ACTIONS and action not in _SUPPORTED_MOUSE_ACTIONS:
                raise ValueError(f"不支持的鼠标操作: {raw_action}")

            pre_delay = step.get("pre_delay", 0.0)
            post_delay = step.get("post_delay", 0.0)

            if pre_delay > 0:
                adjusted_pre_delay = pre_delay / self._effective_speed()
                print(f"⏱️ 鼠标操作前延迟: {adjusted_pre_delay:.2f}秒")
                self._sleep_interruptible(adjusted_pre_delay)

            x, y = self._resolve_mouse_position(step, loop_iteration)
            modifiers = step.get("modifiers") or []

            with self._with_mouse_modifiers(modifiers):
                long_press_actions = _MOUSE_LONG_PRESS_ACTIONS.get(action)
                if long_press_actions:
                    self._execute_mouse_long_press(long_press_actions[0], long_press_actions[1], x, y, step)
                else:
                    self._dispatch_mouse_action(action, x, y, step)
                    if action in _MOUSE_PRESS_TO_RELEASE:
                        self._held_mouse_buttons.append((_MOUSE_PRESS_TO_RELEASE[action], x, y))
                    elif action in _MOUSE_PRESS_TO_RELEASE.values():
                        for idx in range(len(self._held_mouse_buttons) - 1, -1, -1):
                            if self._held_mouse_buttons[idx][0] == action:
                                self._held_mouse_buttons.pop(idx)
                                break

            if post_delay > 0:
                adjusted_post_delay = post_delay / self._effective_speed()
                print(f"⏱️ 鼠标操作后延迟: {adjusted_post_delay:.2f}秒")
                self._sleep_interruptible(adjusted_post_delay)
        except Exception:
            raise

    def _dispatch_mouse_action(self, action, x, y, step):
        """把鼠标动作分发给当前后端，保持原有分发语义。"""
        canonical = _MOUSE_ACTION_ALIASES.get(action, action)
        if canonical not in _SUPPORTED_MOUSE_ACTIONS:
            raise ValueError(f"不支持的鼠标操作: {action}")
        if self.current_library == "pyautogui":
            import pyautogui
            self._execute_pyautogui_mouse_action(pyautogui, canonical, x, y, step)
        elif self.current_library == "pynput":
            self._execute_pynput_mouse_action(canonical, x, y, step)
        elif self.current_library == "win32api":
            self._execute_win32_mouse_action(canonical, x, y, step)
        else:
            raise RuntimeError(f"无可用的鼠标自动化库: {self.current_library}")

    def _execute_mouse_long_press(self, press_action, release_action, x, y, step):
        """鼠标长按：按下 -> 按住 hold_duration -> 无条件松开。

        hold_duration 与键盘长按同语义，按执行速度等比缩短；按住期间复用可中断等待，
        暂停时保持按住并冻结剩余计时，停止/取消/异常一定松开按键。
        """
        try:
            hold_duration = max(0.0, float(step.get("hold_duration", 0.0) or 0.0))
        except (TypeError, ValueError):
            hold_duration = 0.0
        adjusted_hold = hold_duration / self._effective_speed()
        print(f"⏳ 鼠标长按: {press_action}，按住 {adjusted_hold:.2f}秒")
        try:
            self._dispatch_mouse_action(press_action, x, y, step)
            if adjusted_hold > 0:
                self._sleep_interruptible(adjusted_hold)
        finally:
            self._dispatch_mouse_action(release_action, x, y, step)

    def _execute_keyboard_action(self, step, loop_iteration):
        """执行键盘操作"""
        try:
            keys = step.get("keys", [])
            action_mode = step.get("action_mode", "同时按下")
            pre_delay = step.get("pre_delay", 0.0)
            post_delay = step.get("post_delay", 0.0)
            key_interval = interval_from_step(step, "key_interval")
            hold_duration = step.get("hold_duration", 0.0)

            if pre_delay > 0:
                adjusted_pre_delay = pre_delay / self.speed_factor if self.speed_factor > 0 else pre_delay
                print(f"⏱️ 键盘操作前延迟: {adjusted_pre_delay:.2f}秒")
                self._sleep_interruptible(adjusted_pre_delay)

            increment_config = step.get("increment_config", {})
            if increment_config.get("enabled", False):
                expanded_keys, expanded_hold_states = self._expand_keys_with_repeats(keys, increment_config, loop_iteration)
                print(f"🔄 原始按键: {keys}")
                print(f"🔄 扩展后按键: {expanded_keys}")
                print(f"🔄 长按状态: {expanded_hold_states}")
            else:
                expanded_keys = keys
                expanded_hold_states = [True] * len(keys)

            if self.current_library == "pyautogui":
                self._execute_pyautogui_keyboard_action_with_hold_states(expanded_keys, expanded_hold_states, action_mode, key_interval, hold_duration)
            elif self.current_library == "pynput":
                self._execute_pynput_keyboard_action_with_hold_states(expanded_keys, expanded_hold_states, action_mode, key_interval, hold_duration)
            elif self.current_library == "win32api":
                self._execute_win32_keyboard_action_with_hold_states(expanded_keys, expanded_hold_states, action_mode, key_interval, hold_duration)

            if post_delay > 0:
                adjusted_post_delay = post_delay / self.speed_factor if self.speed_factor > 0 else post_delay
                print(f"⏱️ 键盘操作后延迟: {adjusted_post_delay:.2f}秒")
                self._sleep_interruptible(adjusted_post_delay)
        except Exception:
            raise

    def _execute_text_action(self, step, loop_iteration):
        """执行文本输入操作"""
        try:
            text = step.get("text", "")
            pre_delay = step.get("pre_delay", 0.0)
            post_delay = step.get("post_delay", 0.0)
            simulate_typing = step.get("simulate_typing", False)
            auto_enter = step.get("auto_enter", False)
            text_interval = interval_from_step(step, "text_interval")

            use_random = step.get("use_random", False)
            if use_random:
                text = self._generate_random_text(step, loop_iteration)
                print(f"🎲 生成随机文本: {text[:50]}{'...' if len(text) > 50 else ''}")

            if not text:
                print("⚠️  文本内容为空，跳过执行")
                return "skipped"

            if pre_delay > 0:
                adjusted_pre_delay = pre_delay / self.speed_factor if self.speed_factor > 0 else pre_delay
                print(f"⏱️ 文本操作前延迟: {adjusted_pre_delay:.2f}秒")
                self._sleep_interruptible(adjusted_pre_delay)

            increment_config = step.get("increment_config", {})
            if increment_config.get("enabled", False):
                text = self._apply_text_increment(text, increment_config, loop_iteration)

            has_non_ascii = any(ord(c) > 127 for c in text)
            use_win32_for_text = has_non_ascii and ("win32api" in self.available_libraries)
            use_macos_for_text = (
                sys.platform == "darwin"
                and has_non_ascii
                and not use_win32_for_text
                and self.current_library != "win32api"
            )

            if use_macos_for_text:
                from core.platform_macos import execute_macos_text_action
                if isinstance(text_interval, RandomInterval):
                    mac_interval = lambda: interval_seconds(text_interval, self.speed_factor)
                elif interval_enabled(text_interval):
                    fixed_delay = interval_seconds(text_interval, self.speed_factor)
                    mac_interval = (lambda d=fixed_delay: d)
                else:
                    mac_interval = 0.0
                execute_macos_text_action(
                    text,
                    simulate_typing=simulate_typing,
                    auto_enter=auto_enter,
                    text_interval=mac_interval,
                    check_interrupt=self._check_interrupt,
                    sleep_func=self._sleep_interruptible,
                )
            elif use_win32_for_text:
                self._execute_win32_text_action(text, simulate_typing, auto_enter, text_interval)
            else:
                if self.current_library == "pyautogui":
                    self._execute_pyautogui_text_action(text, simulate_typing, auto_enter, text_interval)
                elif self.current_library == "pynput":
                    self._execute_pynput_text_action(text, simulate_typing, auto_enter, text_interval)
                elif self.current_library == "win32api":
                    self._execute_win32_text_action(text, simulate_typing, auto_enter, text_interval)
                else:
                    raise RuntimeError(f"无可用的文本输入库: {self.current_library}")

            if post_delay > 0:
                adjusted_post_delay = post_delay / self.speed_factor if self.speed_factor > 0 else post_delay
                print(f"⏱️ 文本操作后延迟: {adjusted_post_delay:.2f}秒")
                self._sleep_interruptible(adjusted_post_delay)
        except Exception:
            raise

    def _execute_delay_action(self, step):
        """执行延迟操作"""
        duration = step.get("duration", 1.0)
        adjusted_duration = duration / self.speed_factor if self.speed_factor > 0 else duration
        print(f"⏱️ 延迟 {adjusted_duration:.2f} 秒")
        self._sleep_interruptible(adjusted_duration)

    def get_execution_status(self):
        """获取执行状态"""
        return {
            "is_running": self.is_running,
            "is_paused": self.is_paused,
            "stop_requested": self._stop_requested,
            "last_execution_status": self.last_execution_status,
            "current_step": self.current_step,
            "current_loop": self.current_loop,
            "total_steps": len(self.steps),
            "total_loops": self.loop_count
        }
