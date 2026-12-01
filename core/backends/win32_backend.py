"""Win32 API 后端实现"""

import time
from core.input_interval import RandomInterval, interval_enabled, interval_seconds


CLIPBOARD_RETRY_ATTEMPTS = 20
CLIPBOARD_RETRY_DELAY = 0.05

# 标准 US 键盘布局 OEM 标点 -> (Windows 虚拟键码, 是否需要 Shift)
# 避免对单字符标点直接用 ord(ch)（例如 ord('.') == 0x2E 实际是 VK_DELETE）
_WIN32_PUNCTUATION_VK = {
    ';': (0xBA, False), ':': (0xBA, True),
    '=': (0xBB, False), '+': (0xBB, True),
    ',': (0xBC, False), '<': (0xBC, True),
    '-': (0xBD, False), '_': (0xBD, True),
    '.': (0xBE, False), '>': (0xBE, True),
    '/': (0xBF, False), '?': (0xBF, True),
    '`': (0xC0, False), '~': (0xC0, True),
    '[': (0xDB, False), '{': (0xDB, True),
    '\\': (0xDC, False), '|': (0xDC, True),
    ']': (0xDD, False), '}': (0xDD, True),
    "'": (0xDE, False), '"': (0xDE, True),
    '!': (ord('1'), True), '@': (ord('2'), True), '#': (ord('3'), True),
    '$': (ord('4'), True), '%': (ord('5'), True), '^': (ord('6'), True),
    '&': (ord('7'), True), '*': (ord('8'), True), '(': (ord('9'), True),
    ')': (ord('0'), True),
}

_WIN32_NUMPAD_VK = {
    'num0': 0x60, 'num1': 0x61, 'num2': 0x62, 'num3': 0x63, 'num4': 0x64,
    'num5': 0x65, 'num6': 0x66, 'num7': 0x67, 'num8': 0x68, 'num9': 0x69,
    'nummultiply': 0x6A, 'numplus': 0x6B, 'numminus': 0x6D,
    'numdecimal': 0x6E, 'numdivide': 0x6F, 'numenter': 0x0D,
}


def _set_clipboard_text(text, attempts=CLIPBOARD_RETRY_ATTEMPTS, delay=CLIPBOARD_RETRY_DELAY, wait_func=None):
    """写入剪贴板；被其他程序短暂占用时自动重试。

    Windows 剪贴板同一时刻只允许一个进程打开，OpenClipboard 在占用期间会抛出
    pywintypes.error(5, 'OpenClipboard', '拒绝访问。')。目标程序处理 Ctrl+V、
    剪贴板历史/管理程序读取新内容时都会短暂占用，这里等待其释放后重试。
    每次打开都保证用 finally 关闭，避免异常时把剪贴板留在打开状态。
    传入 wait_func（如引擎的 _sleep_interruptible）时支持中途响应停止/暂停。
    """
    import win32clipboard
    import win32con

    sleeper = wait_func if wait_func is not None else time.sleep
    last_error = None
    for attempt in range(attempts):
        opened = False
        try:
            win32clipboard.OpenClipboard()
            opened = True
            win32clipboard.EmptyClipboard()
            win32clipboard.SetClipboardText(text, win32con.CF_UNICODETEXT)
            return
        except Exception as exc:
            last_error = exc
            if attempt < attempts - 1:
                sleeper(delay)
        finally:
            if opened:
                try:
                    win32clipboard.CloseClipboard()
                except Exception:
                    pass

    raise RuntimeError(
        f"剪贴板被其他程序占用，重试 {attempts} 次仍写入失败: {last_error}"
    )


class Win32BackendMixin:
    """Win32 API 的鼠标、键盘、文本动作实现。

    作为 mixin 使用，通过 self 访问 AutomationEngine 的属性和信号。
    """

    def _execute_win32_keyboard_action_with_hold_states(self, keys, hold_states, action_mode, key_interval, hold_duration):
        """使用win32api执行键盘操作（支持长按状态控制）"""
        try:
            import win32api
            import win32con

            if not keys:
                return

            vk_mapping = {
                'ctrl': 0x11, 'control': 0x11, 'lctrl': 0xA2, 'rctrl': 0xA3,
                'alt': 0x12, 'lalt': 0xA4, 'ralt': 0xA5,
                'shift': 0x10, 'lshift': 0xA0, 'rshift': 0xA1,
                'win': 0x5B, 'windows': 0x5B, 'winleft': 0x5B, 'winright': 0x5C,
                'lwin': 0x5B, 'rwin': 0x5C, 'cmd': 0x5B, 'menu': 0x5D, 'apps': 0x5D,
                'tab': 0x09, 'enter': 0x0D, 'return': 0x0D, 'space': 0x20,
                'backspace': 0x08, 'delete': 0x2E, 'del': 0x2E, 'escape': 0x1B, 'esc': 0x1B,
                'up': 0x26, 'down': 0x28, 'left': 0x25, 'right': 0x27,
                'home': 0x24, 'end': 0x23, 'pageup': 0x21, 'page_up': 0x21,
                'pagedown': 0x22, 'page_down': 0x22, 'insert': 0x2D, 'ins': 0x2D,
                'capslock': 0x14, 'caps_lock': 0x14, 'numlock': 0x90, 'num_lock': 0x90,
                'scrolllock': 0x91, 'scroll_lock': 0x91, 'printscreen': 0x2C, 'print_screen': 0x2C,
                'pause': 0x13, 'break': 0x13,
                'f1': 0x70, 'f2': 0x71, 'f3': 0x72, 'f4': 0x73, 'f5': 0x74, 'f6': 0x75,
                'f7': 0x76, 'f8': 0x77, 'f9': 0x78, 'f10': 0x79, 'f11': 0x7A, 'f12': 0x7B,
                **_WIN32_NUMPAD_VK,
            }

            def get_vk_code(key_str):
                """获取虚拟键码"""
                key_lower = key_str.lower()
                if key_lower in vk_mapping:
                    return vk_mapping[key_lower]
                if key_str in _WIN32_PUNCTUATION_VK:
                    return _WIN32_PUNCTUATION_VK[key_str][0]
                if len(key_str) == 1 and (key_str.isalpha() or key_str.isdigit()):
                    return ord(key_str.upper())
                return None

            if action_mode == "同时按下":
                vk_codes = [get_vk_code(key) for key in keys if get_vk_code(key) is not None]
                print(f"🎯 win32api组合键（长按控制）: {' + '.join(keys)} -> VK codes: {vk_codes}")
                print(f"🔄 长按状态: {hold_states}")

                if not vk_codes:
                    print("❌ win32api组合键：无有效的虚拟键码")
                    return

                try:
                    pressed_vks = []
                    for i, (vk, hold_state) in enumerate(zip(vk_codes, hold_states)):
                        print(f"📌 处理第{i+1}个按键: VK_{vk} (长按: {hold_state})")
                        win32api.keybd_event(vk, 0, 0, 0)
                        pressed_vks.append(vk)
                        self._sleep_interruptible(0.01)

                        if hold_state:
                            print(f"   保持按住: VK_{vk}")
                        else:
                            try:
                                win32api.keybd_event(vk, 0, win32con.KEYEVENTF_KEYUP, 0)
                            finally:
                                pressed_vks.remove(vk)
                            print(f"   立即释放: VK_{vk}")

                    if pressed_vks:
                        print(f"⏳ 保持长按状态的按键: {pressed_vks}")
                        self._sleep_interruptible(0.05)

                    if pressed_vks:
                        print("🔓 释放所有长按的按键:")
                        for vk in reversed(pressed_vks[:]):
                            try:
                                win32api.keybd_event(vk, 0, win32con.KEYEVENTF_KEYUP, 0)
                            finally:
                                pressed_vks.remove(vk)
                            print(f"   释放: VK_{vk}")
                            self._sleep_interruptible(0.001)

                    print("✅ win32api长按控制组合键执行成功")
                except Exception as e:
                    print(f"❌ win32api长按控制组合键执行失败: {e}")
                    raise
                finally:
                    for vk in reversed(pressed_vks):
                        try:
                            win32api.keybd_event(vk, 0, win32con.KEYEVENTF_KEYUP, 0)
                        except Exception:
                            pass
            else:
                self._execute_win32_keyboard_action(keys, action_mode, key_interval, hold_duration)

        except ImportError:
            print("win32api库未安装")
            raise

    def _execute_win32_keyboard_action_with_repeat(self, keys, action_mode, key_interval, hold_duration, repeat_counts):
        """使用win32api执行键盘操作（支持重复功能）"""
        max_repeat = max(repeat_counts) if repeat_counts else 1

        for repeat_cycle in range(max_repeat):
            current_keys = []
            for j, key in enumerate(keys):
                if repeat_cycle < repeat_counts[j]:
                    current_keys.append(key)

            if current_keys:
                self._execute_win32_keyboard_action(current_keys, action_mode, key_interval, hold_duration)
                if repeat_cycle < max_repeat - 1:
                    self._sleep_interruptible(0.1)

    def _execute_win32_mouse_action(self, action, x, y, step):
        """使用win32api执行鼠标操作"""
        try:
            import win32api
            import win32con

            click_count = max(1, int(step.get("click_count", 1) or 1))
            scroll_distance = abs(int(step.get("scroll_distance", 0) or 0))
            relative_move = bool(step.get("relative_move", False))
            smooth_move = bool(step.get("smooth_move", False))
            move_speed = max(0.0, float(step.get("move_speed", 0.0) or 0.0))

            def move_cursor(target_x, target_y):
                if smooth_move and move_speed > 0:
                    start_x, start_y = win32api.GetCursorPos()
                    steps_count = max(1, min(60, int(move_speed / 0.015) or 1))
                    interval = move_speed / steps_count
                    for idx in range(1, steps_count + 1):
                        ratio = idx / steps_count
                        nx = int(round(start_x + (target_x - start_x) * ratio))
                        ny = int(round(start_y + (target_y - start_y) * ratio))
                        win32api.SetCursorPos((nx, ny))
                        self._sleep_interruptible(interval)
                else:
                    win32api.SetCursorPos((target_x, target_y))

            if action in ("鼠标移动", "移动鼠标"):
                if relative_move:
                    cx, cy = win32api.GetCursorPos()
                    target_x, target_y = cx + x, cy + y
                else:
                    target_x, target_y = x, y
                move_cursor(target_x, target_y)
                return

            if action in ("拖拽到", "拖拽操作"):
                if relative_move:
                    cx, cy = win32api.GetCursorPos()
                    target_x, target_y = cx + x, cy + y
                else:
                    target_x, target_y = x, y
                start_x, start_y = win32api.GetCursorPos()
                win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, start_x, start_y, 0, 0)
                try:
                    move_cursor(target_x, target_y)
                finally:
                    win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, target_x, target_y, 0, 0)
                return

            win32api.SetCursorPos((x, y))

            if action == "左键单击":
                for _ in range(click_count):
                    win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, x, y, 0, 0)
                    win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, x, y, 0, 0)
            elif action == "右键单击":
                for _ in range(click_count):
                    win32api.mouse_event(win32con.MOUSEEVENTF_RIGHTDOWN, x, y, 0, 0)
                    win32api.mouse_event(win32con.MOUSEEVENTF_RIGHTUP, x, y, 0, 0)
            elif action == "中键单击":
                for _ in range(click_count):
                    win32api.mouse_event(win32con.MOUSEEVENTF_MIDDLEDOWN, x, y, 0, 0)
                    win32api.mouse_event(win32con.MOUSEEVENTF_MIDDLEUP, x, y, 0, 0)
            elif action == "左键双击":
                for _ in range(2):
                    win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, x, y, 0, 0)
                    win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, x, y, 0, 0)
            elif action == "右键双击":
                for _ in range(2):
                    win32api.mouse_event(win32con.MOUSEEVENTF_RIGHTDOWN, x, y, 0, 0)
                    win32api.mouse_event(win32con.MOUSEEVENTF_RIGHTUP, x, y, 0, 0)
            elif action == "中键双击":
                for _ in range(2):
                    win32api.mouse_event(win32con.MOUSEEVENTF_MIDDLEDOWN, x, y, 0, 0)
                    win32api.mouse_event(win32con.MOUSEEVENTF_MIDDLEUP, x, y, 0, 0)
            elif action == "左键按下":
                win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, x, y, 0, 0)
            elif action == "左键释放":
                win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, x, y, 0, 0)
            elif action == "右键按下":
                win32api.mouse_event(win32con.MOUSEEVENTF_RIGHTDOWN, x, y, 0, 0)
            elif action == "右键释放":
                win32api.mouse_event(win32con.MOUSEEVENTF_RIGHTUP, x, y, 0, 0)
            elif action == "中键按下":
                win32api.mouse_event(win32con.MOUSEEVENTF_MIDDLEDOWN, x, y, 0, 0)
            elif action == "中键释放":
                win32api.mouse_event(win32con.MOUSEEVENTF_MIDDLEUP, x, y, 0, 0)
            elif action in ["滚轮向上", "滚轮向下"]:
                wheel_delta = scroll_distance * 120
                if action == "滚轮向下":
                    wheel_delta = -wheel_delta
                win32api.mouse_event(win32con.MOUSEEVENTF_WHEEL, x, y, wheel_delta, 0)
            elif action in ["滚轮向左", "滚轮向右"]:
                hwheel_flag = getattr(win32con, "MOUSEEVENTF_HWHEEL", 0x01000)
                wheel_delta = scroll_distance * 120
                if action == "滚轮向左":
                    wheel_delta = -wheel_delta
                win32api.mouse_event(hwheel_flag, x, y, wheel_delta, 0)
            else:
                raise ValueError(f"Win32 后端不支持的鼠标操作: {action}")

        except ImportError:
            print("win32api库不可用，跳过win32鼠标操作")
            raise

    def _execute_win32_keyboard_action(self, keys, action_mode, key_interval, hold_duration):
        """使用win32api执行键盘操作"""
        try:
            import win32api
            import win32con

            if not keys:
                return

            key_mapping = {
                'ctrl': win32con.VK_CONTROL,
                'control': win32con.VK_CONTROL,
                'lctrl': win32con.VK_LCONTROL,
                'rctrl': win32con.VK_RCONTROL,
                'alt': win32con.VK_MENU,
                'lalt': win32con.VK_LMENU,
                'ralt': win32con.VK_RMENU,
                'shift': win32con.VK_SHIFT,
                'lshift': win32con.VK_LSHIFT,
                'rshift': win32con.VK_RSHIFT,
                'win': win32con.VK_LWIN,
                'windows': win32con.VK_LWIN,
                'winleft': win32con.VK_LWIN,
                'winright': win32con.VK_RWIN,
                'cmd': win32con.VK_LWIN,
                'menu': getattr(win32con, 'VK_APPS', 0x5D),
                'apps': getattr(win32con, 'VK_APPS', 0x5D),
                'tab': win32con.VK_TAB,
                'enter': win32con.VK_RETURN,
                'return': win32con.VK_RETURN,
                'space': win32con.VK_SPACE,
                'backspace': win32con.VK_BACK,
                'delete': win32con.VK_DELETE,
                'del': win32con.VK_DELETE,
                'escape': win32con.VK_ESCAPE,
                'esc': win32con.VK_ESCAPE,
                'up': win32con.VK_UP,
                'down': win32con.VK_DOWN,
                'left': win32con.VK_LEFT,
                'right': win32con.VK_RIGHT,
                'home': win32con.VK_HOME,
                'end': win32con.VK_END,
                'page_up': win32con.VK_PRIOR,
                'pageup': win32con.VK_PRIOR,
                'page_down': win32con.VK_NEXT,
                'pagedown': win32con.VK_NEXT,
                'insert': win32con.VK_INSERT,
                'ins': win32con.VK_INSERT,
                'caps_lock': win32con.VK_CAPITAL,
                'capslock': win32con.VK_CAPITAL,
                'num_lock': win32con.VK_NUMLOCK,
                'numlock': win32con.VK_NUMLOCK,
                'scroll_lock': win32con.VK_SCROLL,
                'scrolllock': win32con.VK_SCROLL,
                'print_screen': win32con.VK_SNAPSHOT,
                'printscreen': win32con.VK_SNAPSHOT,
                'pause': win32con.VK_PAUSE,
                'f1': win32con.VK_F1, 'f2': win32con.VK_F2, 'f3': win32con.VK_F3,
                'f4': win32con.VK_F4, 'f5': win32con.VK_F5, 'f6': win32con.VK_F6,
                'f7': win32con.VK_F7, 'f8': win32con.VK_F8, 'f9': win32con.VK_F9,
                'f10': win32con.VK_F10, 'f11': win32con.VK_F11, 'f12': win32con.VK_F12,
                'lwin': win32con.VK_LWIN, 'rwin': win32con.VK_RWIN, 'break': win32con.VK_PAUSE,
                **_WIN32_NUMPAD_VK,
            }

            def get_vk_code(key_str):
                """获取虚拟键码"""
                key_lower = key_str.lower()
                if key_lower in key_mapping:
                    return key_mapping[key_lower]
                if key_str in _WIN32_PUNCTUATION_VK:
                    return _WIN32_PUNCTUATION_VK[key_str][0]
                if len(key_str) == 1 and key_str.isalpha():
                    return ord(key_str.upper())
                if len(key_str) == 1 and key_str.isdigit():
                    return ord(key_str)
                return None

            def press_key(key_str, vk):
                """单独输入大写英文字母或需 Shift 的标点时加 Shift，并保证异常时释放。"""
                is_upper = len(key_str) == 1 and 'A' <= key_str <= 'Z'
                needs_shift = is_upper or bool(_WIN32_PUNCTUATION_VK.get(key_str, (None, False))[1])
                if needs_shift:
                    win32api.keybd_event(win32con.VK_SHIFT, 0, 0, 0)
                try:
                    try:
                        win32api.keybd_event(vk, 0, 0, 0)
                    finally:
                        win32api.keybd_event(vk, 0, win32con.KEYEVENTF_KEYUP, 0)
                finally:
                    if needs_shift:
                        win32api.keybd_event(win32con.VK_SHIFT, 0, win32con.KEYEVENTF_KEYUP, 0)

            if action_mode == "同时按下":
                vk_codes = [get_vk_code(key) for key in keys if get_vk_code(key) is not None]
                print(f"🎯 win32api组合键: {' + '.join(keys)} -> VK codes: {vk_codes}")

                if not vk_codes:
                    print("❌ win32api组合键：无有效的虚拟键码")
                    return

                pressed_vks = []
                try:
                    print("📌 依次按下键盘按键（保持按住）:")
                    for i, vk in enumerate(vk_codes):
                        win32api.keybd_event(vk, 0, 0, 0)
                        pressed_vks.append(vk)
                        print(f"   按下第{i+1}个键: VK_{vk} (保持按住)")
                        self._sleep_interruptible(0.01)

                    print("⏳ 保持所有键按住状态...")
                    self._sleep_interruptible(0.05)

                    print("🔓 同时释放所有键:")
                    for i, vk in enumerate(reversed(vk_codes)):
                        try:
                            win32api.keybd_event(vk, 0, win32con.KEYEVENTF_KEYUP, 0)
                        finally:
                            pressed_vks.remove(vk)
                        print(f"   释放键: VK_{vk}")
                        self._sleep_interruptible(0.001)

                    print("✅ win32api组合键执行成功")
                except Exception as e:
                    print(f"❌ win32api组合键执行失败: {e}")
                    raise
                finally:
                    for vk in reversed(pressed_vks):
                        try:
                            win32api.keybd_event(vk, 0, win32con.KEYEVENTF_KEYUP, 0)
                        except Exception:
                            pass
            elif action_mode == "顺序按下":
                for key in keys:
                    vk = get_vk_code(key)
                    if vk is not None:
                        try:
                            press_key(key, vk)
                        except Exception as e:
                            print(f"❌ win32api顺序按键失败 {key}: {e}")
                            raise
                        if interval_enabled(key_interval):
                            adjusted_interval = interval_seconds(key_interval, self.speed_factor)
                            self._sleep_interruptible(adjusted_interval)
                    else:
                        print(f"❌ win32api无法识别按键: {key}")
            elif action_mode == "长按":
                if keys:
                    vk = get_vk_code(keys[0])
                    if vk is not None:
                        pressed = False
                        try:
                            win32api.keybd_event(vk, 0, 0, 0)
                            pressed = True
                            if hold_duration > 0:
                                adjusted_duration = hold_duration / (self.speed_factor if self.speed_factor > 0 else 1.0)
                                self._sleep_interruptible(adjusted_duration)
                            win32api.keybd_event(vk, 0, win32con.KEYEVENTF_KEYUP, 0)
                            pressed = False
                        except Exception as e:
                            print(f"❌ win32api长按失败 {keys[0]}: {e}")
                            raise
                        finally:
                            if pressed:
                                try:
                                    win32api.keybd_event(vk, 0, win32con.KEYEVENTF_KEYUP, 0)
                                except Exception:
                                    pass
                    else:
                        print(f"❌ win32api无法识别按键: {keys[0]}")
            elif action_mode == "切换按键":
                for key in keys:
                    vk = get_vk_code(key)
                    if vk is not None:
                        try:
                            press_key(key, vk)
                        except Exception as e:
                            print(f"❌ win32api切换按键失败 {key}: {e}")
                            raise
                        if interval_enabled(key_interval):
                            adjusted_interval = interval_seconds(key_interval, self.speed_factor)
                            self._sleep_interruptible(adjusted_interval)
                    else:
                        print(f"❌ win32api无法识别按键: {key}")

        except ImportError:
            print("win32api库不可用，跳过win32键盘操作")
            raise

    def _execute_win32_text_action(self, text, simulate_typing, auto_enter, text_interval):
        """使用win32api执行文本输入操作"""
        try:
            import win32api
            import win32con
            import win32clipboard

            if not text:
                return

            if simulate_typing and interval_enabled(text_interval):
                fixed_interval = (None if isinstance(text_interval, RandomInterval)
                                  else interval_seconds(text_interval, self.speed_factor))
                for char in text:
                    if char == '\n':
                        win32api.keybd_event(win32con.VK_RETURN, 0, 0, 0)
                        win32api.keybd_event(win32con.VK_RETURN, 0, win32con.KEYEVENTF_KEYUP, 0)
                    elif char == '\t':
                        win32api.keybd_event(win32con.VK_TAB, 0, 0, 0)
                        win32api.keybd_event(win32con.VK_TAB, 0, win32con.KEYEVENTF_KEYUP, 0)
                    elif char == '\r':
                        continue
                    else:
                        _set_clipboard_text(char, wait_func=self._sleep_interruptible)
                        win32api.keybd_event(win32con.VK_CONTROL, 0, 0, 0)
                        win32api.keybd_event(ord('V'), 0, 0, 0)
                        win32api.keybd_event(ord('V'), 0, win32con.KEYEVENTF_KEYUP, 0)
                        win32api.keybd_event(win32con.VK_CONTROL, 0, win32con.KEYEVENTF_KEYUP, 0)

                    adjusted_interval = (interval_seconds(text_interval, self.speed_factor)
                                         if isinstance(text_interval, RandomInterval) else fixed_interval)
                    if adjusted_interval > 0:
                        self._sleep_interruptible(adjusted_interval)
            else:
                _set_clipboard_text(text, wait_func=self._sleep_interruptible)
                win32api.keybd_event(win32con.VK_CONTROL, 0, 0, 0)
                win32api.keybd_event(ord('V'), 0, 0, 0)
                win32api.keybd_event(ord('V'), 0, win32con.KEYEVENTF_KEYUP, 0)
                win32api.keybd_event(win32con.VK_CONTROL, 0, win32con.KEYEVENTF_KEYUP, 0)

            if auto_enter:
                if any(ord(c) > 127 for c in text):
                    self._sleep_interruptible(0.1)

                win32api.keybd_event(win32con.VK_RETURN, 0, 0, 0)
                win32api.keybd_event(win32con.VK_RETURN, 0, win32con.KEYEVENTF_KEYUP, 0)

        except ImportError:
            print("win32api库不可用，跳过win32文本输入")
            raise
        except Exception as e:
            print(f"win32api文本输入失败: {e}")
            raise
