"""Pynput 后端实现"""

import time
from core.input_interval import RandomInterval, interval_enabled, interval_seconds


def _build_pynput_key_mapping(keyboard):
    """构造跨平台安全的 pynput 键映射（macOS 无 Key.insert / Key.menu 等属性，必须用 getattr 防崩溃）。"""
    key_cls = keyboard.Key
    cmd_key = getattr(key_cls, "cmd", None)
    mapping = {
        "ctrl": key_cls.ctrl,
        "control": key_cls.ctrl,
        "lctrl": getattr(key_cls, "ctrl_l", key_cls.ctrl),
        "rctrl": getattr(key_cls, "ctrl_r", key_cls.ctrl),
        "alt": key_cls.alt,
        "lalt": getattr(key_cls, "alt_l", key_cls.alt),
        "ralt": getattr(key_cls, "alt_r", key_cls.alt),
        "shift": key_cls.shift,
        "lshift": getattr(key_cls, "shift_l", key_cls.shift),
        "rshift": getattr(key_cls, "shift_r", key_cls.shift),
        "win": cmd_key,
        "windows": cmd_key,
        "winleft": cmd_key,
        "winright": getattr(key_cls, "cmd_r", cmd_key),
        "cmd": cmd_key,
        "command": cmd_key,
        "meta": cmd_key,
        "tab": key_cls.tab,
        "enter": key_cls.enter,
        "return": key_cls.enter,
        "numenter": key_cls.enter,
        "space": key_cls.space,
        "backspace": key_cls.backspace,
        "delete": key_cls.delete,
        "del": key_cls.delete,
        "escape": key_cls.esc,
        "esc": key_cls.esc,
        "up": key_cls.up,
        "down": key_cls.down,
        "left": key_cls.left,
        "right": key_cls.right,
        "home": getattr(key_cls, "home", None),
        "end": getattr(key_cls, "end", None),
        "pageup": getattr(key_cls, "page_up", None),
        "page_up": getattr(key_cls, "page_up", None),
        "pagedown": getattr(key_cls, "page_down", None),
        "page_down": getattr(key_cls, "page_down", None),
        "insert": getattr(key_cls, "insert", None),
        "ins": getattr(key_cls, "insert", None),
        "capslock": getattr(key_cls, "caps_lock", None),
        "caps_lock": getattr(key_cls, "caps_lock", None),
        "numlock": getattr(key_cls, "num_lock", None),
        "num_lock": getattr(key_cls, "num_lock", None),
        "scrolllock": getattr(key_cls, "scroll_lock", None),
        "scroll_lock": getattr(key_cls, "scroll_lock", None),
        "printscreen": getattr(key_cls, "print_screen", None),
        "print_screen": getattr(key_cls, "print_screen", None),
        "pause": getattr(key_cls, "pause", None),
        "break": getattr(key_cls, "pause", None),
        "menu": getattr(key_cls, "menu", None),
        "apps": getattr(key_cls, "menu", None),
    }
    for n in range(1, 21):
        fk = getattr(key_cls, f"f{n}", None)
        if fk is not None:
            mapping[f"f{n}"] = fk
    return {k: v for k, v in mapping.items() if v is not None}


class PynputBackendMixin:
    """Pynput 库的鼠标、键盘、文本动作实现。

    作为 mixin 使用，通过 self 访问 AutomationEngine 的属性和信号。
    """

    def _execute_pynput_keyboard_action_with_hold_states(self, keys, hold_states, action_mode, key_interval, hold_duration):
        """使用pynput执行键盘操作（支持长按状态控制）"""
        from pynput import keyboard

        if not keys:
            return

        kbd = keyboard.Controller()
        key_mapping = _build_pynput_key_mapping(keyboard)

        def get_key(key_str):
            """获取pynput键对象"""
            key_lower = key_str.lower()
            if key_lower in key_mapping:
                return key_mapping[key_lower]
            else:
                return key_str

        if action_mode == "同时按下":
            pynput_keys = [get_key(key) for key in keys]
            print(f"🎯 pynput组合键（长按控制）: {' + '.join(keys)} -> {pynput_keys}")
            print(f"🔄 长按状态: {hold_states}")

            try:
                pressed_keys = []
                for i, (key, hold_state) in enumerate(zip(pynput_keys, hold_states)):
                    print(f"📌 处理第{i+1}个按键: {key} (长按: {hold_state})")
                    kbd.press(key)
                    pressed_keys.append(key)
                    self._sleep_interruptible(0.01)

                    if hold_state:
                        print(f"   保持按住: {key}")
                    else:
                        try:
                            kbd.release(key)
                        finally:
                            pressed_keys.remove(key)
                        print(f"   立即释放: {key}")

                if pressed_keys:
                    print(f"⏳ 保持长按状态的按键: {pressed_keys}")
                    self._sleep_interruptible(0.05)

                if pressed_keys:
                    print("🔓 释放所有长按的按键:")
                    for key in reversed(pressed_keys[:]):
                        try:
                            kbd.release(key)
                        finally:
                            pressed_keys.remove(key)
                        print(f"   释放: {key}")
                        self._sleep_interruptible(0.001)

                print("✅ pynput长按控制组合键执行成功")
            except Exception as e:
                print(f"❌ pynput长按控制组合键执行失败: {e}")
                raise
            finally:
                for key in reversed(pressed_keys):
                    try:
                        kbd.release(key)
                    except Exception:
                        pass
        else:
            self._execute_pynput_keyboard_action(keys, action_mode, key_interval, hold_duration)

    def _execute_pynput_keyboard_action_with_repeat(self, keys, action_mode, key_interval, hold_duration, repeat_counts):
        """使用pynput执行键盘操作（支持重复功能）"""
        max_repeat = max(repeat_counts) if repeat_counts else 1

        for repeat_cycle in range(max_repeat):
            current_keys = []
            for j, key in enumerate(keys):
                if repeat_cycle < repeat_counts[j]:
                    current_keys.append(key)

            if current_keys:
                self._execute_pynput_keyboard_action(current_keys, action_mode, key_interval, hold_duration)
                if repeat_cycle < max_repeat - 1:
                    self._sleep_interruptible(0.1)

    def _execute_pynput_mouse_action(self, action, x, y, step):
        """使用pynput执行鼠标操作"""
        from pynput.mouse import Button
        from pynput import mouse

        mouse_controller = mouse.Controller()
        click_count = max(1, int(step.get("click_count", 1) or 1))
        scroll_distance = abs(int(step.get("scroll_distance", 0) or 0))
        relative_move = bool(step.get("relative_move", False))
        smooth_move = bool(step.get("smooth_move", False))
        move_speed = max(0.0, float(step.get("move_speed", 0.0) or 0.0))

        def move_cursor(target_x, target_y):
            if smooth_move and move_speed > 0:
                start_x, start_y = mouse_controller.position
                steps_count = max(1, min(60, int(move_speed / 0.015) or 1))
                interval = move_speed / steps_count
                for idx in range(1, steps_count + 1):
                    ratio = idx / steps_count
                    nx = int(round(start_x + (target_x - start_x) * ratio))
                    ny = int(round(start_y + (target_y - start_y) * ratio))
                    mouse_controller.position = (nx, ny)
                    self._sleep_interruptible(interval)
            else:
                mouse_controller.position = (target_x, target_y)

        if action == "左键单击":
            mouse_controller.position = (x, y)
            for _ in range(click_count):
                mouse_controller.click(Button.left, 1)
        elif action == "右键单击":
            mouse_controller.position = (x, y)
            for _ in range(click_count):
                mouse_controller.click(Button.right, 1)
        elif action == "中键单击":
            mouse_controller.position = (x, y)
            for _ in range(click_count):
                mouse_controller.click(Button.middle, 1)
        elif action == "左键双击":
            mouse_controller.position = (x, y)
            mouse_controller.click(Button.left, 2)
        elif action == "右键双击":
            mouse_controller.position = (x, y)
            mouse_controller.click(Button.right, 2)
        elif action == "中键双击":
            mouse_controller.position = (x, y)
            mouse_controller.click(Button.middle, 2)
        elif action == "左键按下":
            mouse_controller.position = (x, y)
            mouse_controller.press(Button.left)
        elif action == "左键释放":
            mouse_controller.position = (x, y)
            mouse_controller.release(Button.left)
        elif action == "右键按下":
            mouse_controller.position = (x, y)
            mouse_controller.press(Button.right)
        elif action == "右键释放":
            mouse_controller.position = (x, y)
            mouse_controller.release(Button.right)
        elif action == "中键按下":
            mouse_controller.position = (x, y)
            mouse_controller.press(Button.middle)
        elif action == "中键释放":
            mouse_controller.position = (x, y)
            mouse_controller.release(Button.middle)
        elif action in ("鼠标移动", "移动鼠标"):
            if relative_move:
                current_x, current_y = mouse_controller.position
                target_x, target_y = current_x + x, current_y + y
            else:
                target_x, target_y = x, y
            move_cursor(target_x, target_y)
        elif action in ("拖拽到", "拖拽操作"):
            if relative_move:
                current_x, current_y = mouse_controller.position
                target_x, target_y = current_x + x, current_y + y
            else:
                target_x, target_y = x, y
            mouse_controller.press(Button.left)
            try:
                move_cursor(target_x, target_y)
            finally:
                mouse_controller.release(Button.left)
        elif action in ["滚轮向上", "滚轮向下", "滚轮向左", "滚轮向右"]:
            mouse_controller.position = (x, y)
            if action == "滚轮向上":
                mouse_controller.scroll(0, scroll_distance)
            elif action == "滚轮向下":
                mouse_controller.scroll(0, -scroll_distance)
            elif action == "滚轮向左":
                mouse_controller.scroll(-scroll_distance, 0)
            elif action == "滚轮向右":
                mouse_controller.scroll(scroll_distance, 0)
        else:
            raise ValueError(f"Pynput 后端不支持的鼠标操作: {action}")

    def _execute_pynput_keyboard_action(self, keys, action_mode, key_interval, hold_duration):
        """使用pynput执行键盘操作"""
        from pynput import keyboard

        if not keys:
            return

        kbd = keyboard.Controller()
        key_mapping = _build_pynput_key_mapping(keyboard)

        def get_key(key_str):
            """获取pynput键对象"""
            key_lower = key_str.lower()
            if key_lower in key_mapping:
                return key_mapping[key_lower]
            else:
                return key_str

        if action_mode == "同时按下":
            pynput_keys = [get_key(key) for key in keys]
            print(f"🎯 pynput组合键: {' + '.join(keys)} -> {pynput_keys}")
            pressed_keys = []
            try:
                print("📌 依次按下键盘按键（保持按住）:")
                for i, key in enumerate(pynput_keys):
                    kbd.press(key)
                    pressed_keys.append(key)
                    print(f"   按下第{i+1}个键: {key} (保持按住)")
                    self._sleep_interruptible(0.01)

                print("⏳ 保持所有键按住状态...")
                self._sleep_interruptible(0.05)

                print("🔓 同时释放所有键:")
                for i, key in enumerate(reversed(pynput_keys)):
                    try:
                        kbd.release(key)
                    finally:
                        pressed_keys.remove(key)
                    print(f"   释放键: {key}")
                    self._sleep_interruptible(0.001)

                print("✅ pynput组合键执行成功")
            except Exception as e:
                print(f"❌ pynput组合键执行失败: {e}")
                raise
            finally:
                for key in reversed(pressed_keys):
                    try:
                        kbd.release(key)
                    except Exception:
                        pass
        elif action_mode == "顺序按下":
            for key in keys:
                pynput_key = get_key(key)
                try:
                    kbd.press(pynput_key)
                    kbd.release(pynput_key)
                except Exception as e:
                    print(f"❌ pynput顺序按键失败 {key}: {e}")
                    raise
                if interval_enabled(key_interval):
                    adjusted_interval = interval_seconds(key_interval, self.speed_factor)
                    self._sleep_interruptible(adjusted_interval)
        elif action_mode == "长按":
            if keys:
                key = get_key(keys[0])
                pressed = False
                try:
                    kbd.press(key)
                    pressed = True
                    if hold_duration > 0:
                        adjusted_duration = hold_duration / (self.speed_factor if self.speed_factor > 0 else 1.0)
                        self._sleep_interruptible(adjusted_duration)
                    kbd.release(key)
                    pressed = False
                except Exception as e:
                    print(f"❌ pynput长按失败 {keys[0]}: {e}")
                    raise
                finally:
                    if pressed:
                        try:
                            kbd.release(key)
                        except Exception:
                            pass
        elif action_mode == "切换按键":
            for key in keys:
                pynput_key = get_key(key)
                try:
                    kbd.press(pynput_key)
                    kbd.release(pynput_key)
                except Exception as e:
                    print(f"❌ pynput切换按键失败 {key}: {e}")
                    raise
                if interval_enabled(key_interval):
                    adjusted_interval = interval_seconds(key_interval, self.speed_factor)
                    self._sleep_interruptible(adjusted_interval)

    def _execute_pynput_text_action(self, text, simulate_typing, auto_enter, text_interval):
        """使用pynput执行文本输入操作"""
        from pynput import keyboard

        if not text:
            return

        try:
            kbd = keyboard.Controller()

            if simulate_typing and interval_enabled(text_interval):
                fixed_interval = (None if isinstance(text_interval, RandomInterval)
                                  else interval_seconds(text_interval, self.speed_factor))
                for char in text:
                    kbd.type(char)
                    adjusted_interval = (interval_seconds(text_interval, self.speed_factor)
                                         if isinstance(text_interval, RandomInterval) else fixed_interval)
                    if adjusted_interval > 0:
                        self._sleep_interruptible(adjusted_interval)
            else:
                kbd.type(text)

            if auto_enter:
                if any(ord(c) > 127 for c in text):
                    self._sleep_interruptible(0.1)
                kbd.press(keyboard.Key.enter)
                kbd.release(keyboard.Key.enter)

        except Exception as e:
            print(f"pynput文本输入失败: {e}")
            raise
