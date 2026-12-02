"""线程安全的可配置全局快捷键；只负责派发控制动作。"""
import os
import sys
import threading
from PyQt5.QtCore import QObject, pyqtSignal
from core.shortcut_manager import (
    DEFAULT_SHORTCUTS, MODIFIERS, key_to_token, shortcut_tokens, validate_shortcuts,
)


class GlobalHotkeyListener(QObject):
    f5_pressed = pyqtSignal()
    f6_pressed = pyqtSignal()
    f7_pressed = pyqtSignal()
    escape_pressed = pyqtSignal()
    shortcut_triggered = pyqtSignal(str)
    action_requested = pyqtSignal(str, int)

    def __init__(self, shortcuts=None):
        super().__init__()
        self.listener = None
        self.is_running = False
        self._shortcut_lock = threading.RLock()
        self._shortcuts = self._validated(shortcuts or DEFAULT_SHORTCUTS)
        self._pressed = {}
        self._events_enabled = True
        self._allowed = set()
        self.revision = 0

    @staticmethod
    def _validated(mapping):
        normalized, conflicts = validate_shortcuts(mapping)
        if conflicts:
            raise ValueError("快捷键重复或已被程序占用")
        return normalized

    @property
    def current_pressed_keys(self):
        with self._shortcut_lock:
            return set(self._pressed.values())

    def set_shortcuts(self, shortcuts):
        normalized = self._validated(shortcuts)
        with self._shortcut_lock:
            self._shortcuts = normalized
            self.revision += 1
        return dict(normalized)

    def get_shortcuts(self):
        with self._shortcut_lock:
            return dict(self._shortcuts)

    def suspend_events(self, allowed_actions=None):
        with self._shortcut_lock:
            self._events_enabled = False
            self._allowed = set(allowed_actions or ())
            self.revision += 1

    def resume_events(self):
        with self._shortcut_lock:
            self._events_enabled = True
            self._allowed.clear()
            self.revision += 1

    def events_enabled(self):
        with self._shortcut_lock:
            return self._events_enabled

    @staticmethod
    def _identity(key):
        name = getattr(key, "name", None)
        vk = getattr(key, "vk", None)
        return ("name", name) if name else ("vk", vk) if vk is not None else ("key", str(key))

    def _is_modifier_physically_down(self, mod_token):
        """在真实监听态下核验修饰键是否仍处于物理按下状态（Windows 用 GetAsyncKeyState，macOS 用 Quartz HID 状态）。

        非真实监听态（如单元测试直接调用 handle_key_press）默认返回 True 以保留合成按键行为。
        """
        if not (self.is_running and self.listener is not None):
            return True
        if sys.platform == "darwin":
            from core.macos_hotkey_tap import is_darwin_modifier_physically_down
            return is_darwin_modifier_physically_down(
                mod_token, quartz_mod=getattr(self.listener, "_quartz", None)
            )
        if os.name != "nt":
            return True
        try:
            import ctypes
            user32 = ctypes.windll.user32
            vk_groups = {
                "CTRL": (0x11, 0xA2, 0xA3),
                "ALT": (0x12, 0xA4, 0xA5),
                "SHIFT": (0x10, 0xA0, 0xA1),
                "META": (0x5B, 0x5C),
            }
            vks = vk_groups.get(mod_token, ())
            if not vks:
                return True
            return any(bool(user32.GetAsyncKeyState(vk) & 0x8000) for vk in vks)
        except Exception:
            return True

    def _prune_ghost_modifiers_unlocked(self):
        """清理因锁屏/UAC/切窗丢失 KeyUp 事件而残留在 _pressed 中的幽灵修饰键。"""
        stale_keys = [
            ident for ident, tok in list(self._pressed.items())
            if tok in MODIFIERS and not self._is_modifier_physically_down(tok)
        ]
        for ident in stale_keys:
            self._pressed.pop(ident, None)

    def _emit_action_unlocked(self, action):
        self.action_requested.emit(action, self.revision)
        self.shortcut_triggered.emit(action)
        getattr(self, {
            "start": "f5_pressed", "stop": "f6_pressed",
            "pause": "f7_pressed", "emergency_stop": "escape_pressed",
        }[action]).emit()

    def handle_key_press(self, key, injected=False):
        try:
            token = key_to_token(key)
        except ValueError:
            return
        identity = self._identity(key)
        with self._shortcut_lock:
            if token not in MODIFIERS:
                self._prune_ghost_modifiers_unlocked()
            if identity in self._pressed:
                return
            self._pressed[identity] = token
            pressed = set(self._pressed.values())
            if token in MODIFIERS:
                return
            active_mods = pressed & MODIFIERS
            for action, shortcut in self._shortcuts.items():
                if not self._events_enabled and action not in self._allowed:
                    continue
                chord = shortcut_tokens(shortcut)
                if token != chord[-1] or active_mods != set(chord[:-1]):
                    continue
                # 在锁内标记和派发；Qt 主线程再次用 revision 丢弃已过期的排队事件。
                self._emit_action_unlocked(action)
                return

            # 兜底安全阀：若单键 emergency_stop（如 Esc）在步骤按住修饰键期间被按下，且未命中其他精确组合键，无条件触发急停
            em_shortcut = self._shortcuts.get("emergency_stop")
            if em_shortcut and (self._events_enabled or "emergency_stop" in self._allowed):
                em_chord = shortcut_tokens(em_shortcut)
                if len(em_chord) == 1 and token == em_chord[0]:
                    self._emit_action_unlocked("emergency_stop")

    def handle_key_release(self, key, injected=False):
        with self._shortcut_lock:
            self._pressed.pop(self._identity(key), None)

    def start_listening(self, shortcuts=None):
        if shortcuts is not None:
            self.set_shortcuts(shortcuts)
        if self.check_health():
            return True
        try:
            if sys.platform == "darwin":
                from core.macos_hotkey_tap import MacOSQuartzHotkeyListener
                listener = MacOSQuartzHotkeyListener(
                    on_press=self.handle_key_press, on_release=self.handle_key_release)
            else:
                from pynput import keyboard
                listener = keyboard.Listener(
                    on_press=self.handle_key_press, on_release=self.handle_key_release)
            self.listener = listener
            listener.start()
            self.is_running = True
            return True
        except Exception as exc:
            self.is_running = False
            if self.listener is not None:
                self.listener.stop()
                self.listener = None
            print(f"全局快捷键监听启动失败: {exc}")
            return False

    def check_health(self):
        self.is_running = bool(self.listener is not None and self.listener.is_alive())
        return self.is_running

    def stop_listening(self):
        listener, self.listener = self.listener, None
        self.is_running = False
        if listener is not None:
            listener.stop()
        with self._shortcut_lock:
            self._pressed.clear()
            self.revision += 1

    def is_key_pressed(self, key_name):
        try:
            return key_to_token(key_name) in self.current_pressed_keys
        except ValueError:
            return False

    def get_pressed_keys(self):
        return sorted(self.current_pressed_keys)
