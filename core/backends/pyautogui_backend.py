"""PyAutoGUI 后端实现"""

import sys
import time
from core.input_interval import RandomInterval, interval_enabled, interval_seconds


def _pyautogui_meta_key():
    return "command" if sys.platform == "darwin" else "winleft"


class PyAutoGUIBackendMixin:
    """PyAutoGUI 库的鼠标、键盘、文本动作实现。

    作为 mixin 使用，通过 self 访问 AutomationEngine 的属性和信号。
    """

    def _execute_pyautogui_keyboard_action_with_hold_states(self, keys, hold_states, action_mode, key_interval, hold_duration):
        """使用pyautogui执行键盘操作（支持长按状态控制）"""
        import pyautogui

        if not keys:
            return

        key_mapping = {
            'ctrl': 'ctrl', 'control': 'ctrl', 'lctrl': 'ctrlleft', 'rctrl': 'ctrlright',
            'alt': 'alt', 'lalt': 'altleft', 'ralt': 'altright',
            'shift': 'shift', 'lshift': 'shiftleft', 'rshift': 'shiftright',
            'win': 'winleft', 'windows': 'winleft', 'winleft': 'winleft', 'winright': 'winright',
            'lwin': 'winleft', 'rwin': 'winright',
            'cmd': _pyautogui_meta_key(), 'command': _pyautogui_meta_key(), 'meta': _pyautogui_meta_key(), 'menu': 'apps', 'apps': 'apps', 'tab': 'tab',
            'enter': 'enter', 'return': 'enter', 'space': 'space',
            'backspace': 'backspace', 'delete': 'delete', 'del': 'delete',
            'escape': 'esc', 'esc': 'esc', 'up': 'up', 'down': 'down',
            'left': 'left', 'right': 'right', 'home': 'home', 'end': 'end',
            'pageup': 'pageup', 'page_up': 'pageup', 'pagedown': 'pagedown',
            'page_down': 'pagedown', 'insert': 'insert', 'ins': 'insert',
            'capslock': 'capslock', 'caps_lock': 'capslock',
            'numlock': 'numlock', 'num_lock': 'numlock',
            'scrolllock': 'scrolllock', 'scroll_lock': 'scrolllock',
            'printscreen': 'printscreen', 'print_screen': 'printscreen',
            'pause': 'pause', 'break': 'pause',
            'num0': 'num0', 'num1': 'num1', 'num2': 'num2', 'num3': 'num3', 'num4': 'num4',
            'num5': 'num5', 'num6': 'num6', 'num7': 'num7', 'num8': 'num8', 'num9': 'num9',
            'numdecimal': 'decimal', 'numplus': 'add', 'numminus': 'subtract',
            'nummultiply': 'multiply', 'numdivide': 'divide', 'numenter': 'enter',
        }

        def normalize_key(key_str):
            """标准化键名"""
            key_lower = key_str.lower()
            if key_lower in key_mapping:
                return key_mapping[key_lower]
            if key_lower.startswith('f') and key_lower[1:].isdigit():
                return key_lower
            return key_lower

        normalized_keys = [normalize_key(key) for key in keys]

        if action_mode == "同时按下":
            print(f"🎯 pyautogui组合键（长按控制）: {' + '.join(keys)} -> {' + '.join(normalized_keys)}")
            print(f"🔄 长按状态: {hold_states}")

            try:
                pressed_keys = []
                for i, (key, hold_state) in enumerate(zip(normalized_keys, hold_states)):
                    print(f"📌 处理第{i+1}个按键: {key} (长按: {hold_state})")
                    pyautogui.keyDown(key)
                    pressed_keys.append(key)
                    self._sleep_interruptible(0.01)

                    if hold_state:
                        print(f"   保持按住: {key}")
                    else:
                        try:
                            pyautogui.keyUp(key)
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
                            pyautogui.keyUp(key)
                        finally:
                            pressed_keys.remove(key)
                        print(f"   释放: {key}")
                        self._sleep_interruptible(0.001)

                print("✅ pyautogui长按控制组合键执行成功")
            except Exception as e:
                print(f"❌ pyautogui长按控制组合键执行失败: {e}")
                raise
            finally:
                for key in reversed(pressed_keys):
                    try:
                        pyautogui.keyUp(key)
                    except Exception:
                        pass
        else:
            self._execute_pyautogui_keyboard_action(keys, action_mode, key_interval, hold_duration)

    def _execute_pyautogui_keyboard_action_with_repeat(self, keys, action_mode, key_interval, hold_duration, repeat_counts):
        """使用pyautogui执行键盘操作（支持重复功能）"""
        import pyautogui

        if not keys:
            return

        key_mapping = {
            'ctrl': 'ctrl', 'control': 'ctrl', 'lctrl': 'ctrlleft', 'rctrl': 'ctrlright',
            'alt': 'alt', 'lalt': 'altleft', 'ralt': 'altright',
            'shift': 'shift', 'lshift': 'shiftleft', 'rshift': 'shiftright',
            'win': 'winleft', 'windows': 'winleft', 'winleft': 'winleft', 'winright': 'winright',
            'lwin': 'winleft', 'rwin': 'winright',
            'cmd': _pyautogui_meta_key(), 'command': _pyautogui_meta_key(), 'meta': _pyautogui_meta_key(), 'menu': 'apps', 'apps': 'apps', 'tab': 'tab',
            'enter': 'enter', 'return': 'enter', 'space': 'space',
            'backspace': 'backspace', 'delete': 'delete', 'del': 'delete',
            'escape': 'esc', 'esc': 'esc', 'up': 'up', 'down': 'down',
            'left': 'left', 'right': 'right', 'home': 'home', 'end': 'end',
            'pageup': 'pageup', 'page_up': 'pageup', 'pagedown': 'pagedown',
            'page_down': 'pagedown', 'insert': 'insert', 'ins': 'insert',
            'capslock': 'capslock', 'caps_lock': 'capslock',
            'numlock': 'numlock', 'num_lock': 'numlock',
            'scrolllock': 'scrolllock', 'scroll_lock': 'scrolllock',
            'printscreen': 'printscreen', 'print_screen': 'printscreen',
            'pause': 'pause', 'break': 'pause',
            'num0': 'num0', 'num1': 'num1', 'num2': 'num2', 'num3': 'num3', 'num4': 'num4',
            'num5': 'num5', 'num6': 'num6', 'num7': 'num7', 'num8': 'num8', 'num9': 'num9',
            'numdecimal': 'decimal', 'numplus': 'add', 'numminus': 'subtract',
            'nummultiply': 'multiply', 'numdivide': 'divide', 'numenter': 'enter',
        }

        def normalize_key(key_str):
            """标准化键名"""
            key_lower = key_str.lower()
            if key_lower in key_mapping:
                return key_mapping[key_lower]
            if key_lower.startswith('f') and key_lower[1:].isdigit():
                return key_lower
            return key_lower

        max_repeat = max(repeat_counts) if repeat_counts else 1
        normalized_keys = [normalize_key(key) for key in keys]

        print(f"🎯 pyautogui键盘操作（重复）: {' + '.join(keys)} -> {' + '.join(normalized_keys)}")
        print(f"🔄 重复次数: {repeat_counts}")

        if action_mode == "同时按下":
            for repeat_cycle in range(max_repeat):
                active_keys = []
                for i, key in enumerate(normalized_keys):
                    if repeat_cycle < repeat_counts[i]:
                        active_keys.append(key)

                if active_keys:
                    try:
                        print(f"🔄 第{repeat_cycle+1}次重复组合键: {' + '.join(active_keys)}")
                        print("📌 依次按下键盘按键（保持按住）:")
                        for i, key in enumerate(active_keys):
                            pyautogui.keyDown(key)
                            print(f"   按下第{i+1}个键: {key} (保持按住)")
                            self._sleep_interruptible(0.01)

                        print("⏳ 保持所有键按住状态...")
                        self._sleep_interruptible(0.05)

                        print("🔓 同时释放所有键:")
                        for key in reversed(active_keys):
                            pyautogui.keyUp(key)
                            print(f"   释放键: {key}")
                            self._sleep_interruptible(0.001)

                        print(f"✅ 第{repeat_cycle+1}次重复组合键执行成功")
                    except Exception as e:
                        print(f"❌ 第{repeat_cycle+1}次重复组合键失败: {e}")

                if repeat_cycle < max_repeat - 1:
                    self._sleep_interruptible(key_interval / self.speed_factor if key_interval > 0 else 0.1)

        elif action_mode == "顺序按下":
            for i, key in enumerate(keys):
                repeat_count = repeat_counts[i] if i < len(repeat_counts) else 1
                normalized_key = normalize_key(key)
                for repeat_idx in range(repeat_count):
                    try:
                        pyautogui.press(normalized_key)
                        print(f"✅ {key} 第{repeat_idx+1}次按键成功")
                    except Exception as e:
                        print(f"❌ {key} 第{repeat_idx+1}次按键失败: {e}")

                    if repeat_idx < repeat_count - 1:
                        self._sleep_interruptible((key_interval * 0.5) / self.speed_factor if key_interval > 0 else 0.05)

                if i < len(keys) - 1 and key_interval > 0:
                    self._sleep_interruptible(key_interval / self.speed_factor)

        elif action_mode == "长按":
            for repeat_cycle in range(max_repeat):
                active_keys = []
                for i, key in enumerate(keys):
                    if repeat_cycle < repeat_counts[i]:
                        active_keys.append(normalize_key(key))

                if active_keys:
                    try:
                        for key in active_keys:
                            pyautogui.keyDown(key)

                        adjusted_duration = hold_duration / self.speed_factor if hold_duration > 0 else 0.5
                        self._sleep_interruptible(adjusted_duration)

                        for key in reversed(active_keys):
                            pyautogui.keyUp(key)

                        print(f"✅ 长按第{repeat_cycle+1}次执行成功: {active_keys}")
                    except Exception as e:
                        print(f"❌ 长按第{repeat_cycle+1}次失败: {e}")

                if repeat_cycle < max_repeat - 1:
                    self._sleep_interruptible((hold_duration * 0.2) / self.speed_factor if hold_duration > 0 else 0.2)

    def _execute_pyautogui_mouse_action(self, pyautogui, action, x, y, step):
        """使用pyautogui执行鼠标操作"""
        click_count = max(1, int(step.get("click_count", 1) or 1))
        scroll_distance = abs(int(step.get("scroll_distance", 0) or 0))
        relative_move = bool(step.get("relative_move", False))
        smooth_move = bool(step.get("smooth_move", False))
        move_speed = max(0.0, float(step.get("move_speed", 0.0) or 0.0))

        if action == "左键单击":
            pyautogui.click(x, y, clicks=click_count, button='left')
        elif action == "右键单击":
            pyautogui.click(x, y, clicks=click_count, button='right')
        elif action == "中键单击":
            pyautogui.click(x, y, clicks=click_count, button='middle')
        elif action == "左键双击":
            pyautogui.doubleClick(x, y)
        elif action == "右键双击":
            pyautogui.doubleClick(x, y, button='right')
        elif action == "中键双击":
            pyautogui.doubleClick(x, y, button='middle')
        elif action == "左键按下":
            pyautogui.mouseDown(x, y, button='left')
        elif action == "左键释放":
            pyautogui.mouseUp(x, y, button='left')
        elif action == "右键按下":
            pyautogui.mouseDown(x, y, button='right')
        elif action == "右键释放":
            pyautogui.mouseUp(x, y, button='right')
        elif action == "中键按下":
            pyautogui.mouseDown(x, y, button='middle')
        elif action == "中键释放":
            pyautogui.mouseUp(x, y, button='middle')
        elif action in ("鼠标移动", "移动鼠标"):
            if relative_move:
                current_x, current_y = pyautogui.position()
                target_x, target_y = current_x + x, current_y + y
            else:
                target_x, target_y = x, y

            if smooth_move and move_speed > 0:
                pyautogui.moveTo(target_x, target_y, duration=move_speed)
            else:
                pyautogui.moveTo(target_x, target_y)
        elif action in ("拖拽到", "拖拽操作"):
            if relative_move:
                current_x, current_y = pyautogui.position()
                target_x, target_y = current_x + x, current_y + y
            else:
                target_x, target_y = x, y
            pyautogui.dragTo(target_x, target_y, duration=move_speed if smooth_move else 0)
        elif action == "滚轮向上":
            pyautogui.scroll(scroll_distance, x, y)
        elif action == "滚轮向下":
            pyautogui.scroll(-scroll_distance, x, y)
        elif action == "滚轮向左":
            pyautogui.hscroll(-scroll_distance, x, y)
        elif action == "滚轮向右":
            pyautogui.hscroll(scroll_distance, x, y)
        else:
            raise ValueError(f"PyAutoGUI 后端不支持的鼠标操作: {action}")

    def _execute_pyautogui_keyboard_action(self, keys, action_mode, key_interval, hold_duration):
        """使用pyautogui执行键盘操作"""
        import pyautogui

        if not keys:
            return

        key_mapping = {
            'ctrl': 'ctrl',
            'control': 'ctrl',
            'lctrl': 'ctrlleft',
            'rctrl': 'ctrlright',
            'alt': 'alt',
            'lalt': 'altleft',
            'ralt': 'altright',
            'shift': 'shift',
            'lshift': 'shiftleft',
            'rshift': 'shiftright',
            'win': 'winleft',
            'windows': 'winleft',
            'winleft': 'winleft',
            'winright': 'winright',
            'lwin': 'winleft',
            'rwin': 'winright',
            'cmd': _pyautogui_meta_key(),
            'command': _pyautogui_meta_key(),
            'meta': _pyautogui_meta_key(),
            'menu': 'apps',
            'apps': 'apps',
            'tab': 'tab',
            'enter': 'enter',
            'return': 'enter',
            'space': 'space',
            'backspace': 'backspace',
            'delete': 'delete',
            'del': 'delete',
            'escape': 'esc',
            'esc': 'esc',
            'up': 'up',
            'down': 'down',
            'left': 'left',
            'right': 'right',
            'home': 'home',
            'end': 'end',
            'pageup': 'pageup',
            'page_up': 'pageup',
            'pagedown': 'pagedown',
            'page_down': 'pagedown',
            'insert': 'insert',
            'ins': 'insert',
            'capslock': 'capslock',
            'caps_lock': 'capslock',
            'numlock': 'numlock',
            'num_lock': 'numlock',
            'scrolllock': 'scrolllock',
            'scroll_lock': 'scrolllock',
            'printscreen': 'printscreen',
            'print_screen': 'printscreen',
            'pause': 'pause',
            'break': 'pause',
            'num0': 'num0', 'num1': 'num1', 'num2': 'num2', 'num3': 'num3', 'num4': 'num4',
            'num5': 'num5', 'num6': 'num6', 'num7': 'num7', 'num8': 'num8', 'num9': 'num9',
            'numdecimal': 'decimal', 'numplus': 'add', 'numminus': 'subtract',
            'nummultiply': 'multiply', 'numdivide': 'divide', 'numenter': 'enter',
        }

        def normalize_key(key_str):
            """标准化键名"""
            key_lower = key_str.lower()
            if key_lower in key_mapping:
                return key_mapping[key_lower]
            if key_lower.startswith('f') and key_lower[1:].isdigit():
                return key_lower
            return key_lower

        def press_key(key_str, random_interval):
            """按下一个键，PyAutoGUI 单字符大写需要显式 Shift。"""
            pause_kwargs = {"_pause": False} if random_interval else {}
            if len(key_str) == 1 and key_str.isalpha() and key_str.isupper():
                pyautogui.keyDown("shift")
                try:
                    pyautogui.press(key_str.lower(), **pause_kwargs)
                finally:
                    pyautogui.keyUp("shift")
            else:
                pyautogui.press(normalize_key(key_str), **pause_kwargs)

        if action_mode == "同时按下":
            normalized_keys = [normalize_key(key) for key in keys]
            print(f"🎯 pyautogui组合键: {' + '.join(keys)} -> {' + '.join(normalized_keys)}")
            pressed_keys = []
            try:
                print("📌 依次按下键盘按键（保持按住）:")
                for i, key in enumerate(normalized_keys):
                    pyautogui.keyDown(key)
                    pressed_keys.append(key)
                    print(f"   按下第{i+1}个键: {key} (保持按住)")
                    self._sleep_interruptible(0.01)

                print("⏳ 保持所有键按住状态...")
                self._sleep_interruptible(0.05)

                print("🔓 同时释放所有键:")
                for i, key in enumerate(reversed(normalized_keys)):
                    try:
                        pyautogui.keyUp(key)
                    finally:
                        pressed_keys.remove(key)
                    print(f"   释放键: {key}")
                    self._sleep_interruptible(0.001)

                print("✅ pyautogui组合键执行成功")
            except Exception as e:
                print(f"❌ pyautogui组合键执行失败: {e}")
                raise
            finally:
                for key in reversed(pressed_keys):
                    try:
                        pyautogui.keyUp(key)
                    except Exception:
                        pass
        elif action_mode == "顺序按下":
            for key in keys:
                try:
                    press_key(key, isinstance(key_interval, RandomInterval))
                except Exception as e:
                    print(f"❌ pyautogui顺序按键失败 {key}: {e}")
                    raise
                if interval_enabled(key_interval):
                    adjusted_interval = interval_seconds(key_interval, self.speed_factor)
                    self._sleep_interruptible(adjusted_interval)
        elif action_mode == "长按":
            if keys:
                key = normalize_key(keys[0])
                pressed = False
                try:
                    pyautogui.keyDown(key)
                    pressed = True
                    if hold_duration > 0:
                        adjusted_duration = hold_duration / (self.speed_factor if self.speed_factor > 0 else 1.0)
                        self._sleep_interruptible(adjusted_duration)
                    pyautogui.keyUp(key)
                    pressed = False
                except Exception as e:
                    print(f"❌ pyautogui长按失败 {keys[0]}: {e}")
                    raise
                finally:
                    if pressed:
                        try:
                            pyautogui.keyUp(key)
                        except Exception:
                            pass
        elif action_mode == "切换按键":
            for key in keys:
                try:
                    press_key(key, isinstance(key_interval, RandomInterval))
                except Exception as e:
                    print(f"❌ pyautogui切换按键失败 {key}: {e}")
                    raise
                if interval_enabled(key_interval):
                    adjusted_interval = interval_seconds(key_interval, self.speed_factor)
                    self._sleep_interruptible(adjusted_interval)

    def _execute_pyautogui_text_action(self, text, simulate_typing, auto_enter, text_interval):
        """使用pyautogui执行文本输入操作"""
        import pyautogui

        if not text:
            return

        try:
            if simulate_typing and interval_enabled(text_interval):
                fixed_interval = (None if isinstance(text_interval, RandomInterval)
                                  else interval_seconds(text_interval, self.speed_factor))
                for char in text:
                    if isinstance(text_interval, RandomInterval):
                        pyautogui.write(char, _pause=False)
                    else:
                        pyautogui.write(char)
                    adjusted_interval = (interval_seconds(text_interval, self.speed_factor)
                                         if isinstance(text_interval, RandomInterval) else fixed_interval)
                    if adjusted_interval > 0:
                        self._sleep_interruptible(adjusted_interval)
            else:
                pyautogui.write(text)

            if auto_enter:
                if any(ord(c) > 127 for c in text):
                    self._sleep_interruptible(0.1)
                pyautogui.press('enter')

        except Exception as e:
            print(f"pyautogui文本输入失败: {e}")
            raise
