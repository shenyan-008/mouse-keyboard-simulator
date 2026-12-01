"""线程安全的可配置全局快捷键；只负责派发控制动作。"""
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

    def handle_key_press(self, key, injected=False):
        try:
            token = key_to_token(key)
        except ValueError:
            return
        identity = self._identity(key)
        with self._shortcut_lock:
            if identity in self._pressed:
                return
            self._pressed[identity] = token
            pressed = set(self._pressed.values())
            if token in MODIFIERS:
                return
            for action, shortcut in self._shortcuts.items():
                if not self._events_enabled and action not in self._allowed:
                    continue
                chord = shortcut_tokens(shortcut)
                if token != chord[-1] or pressed & MODIFIERS != set(chord[:-1]):
                    continue
                # 在锁内标记和派发；Qt 主线程再次用 revision 丢弃已过期的排队事件。
                self.action_requested.emit(action, self.revision)
                self.shortcut_triggered.emit(action)
                getattr(self, {
                    "start": "f5_pressed", "stop": "f6_pressed",
                    "pause": "f7_pressed", "emergency_stop": "escape_pressed",
                }[action]).emit()
                break

    def handle_key_release(self, key, injected=False):
        with self._shortcut_lock:
            self._pressed.pop(self._identity(key), None)

    def start_listening(self, shortcuts=None):
        if shortcuts is not None:
            self.set_shortcuts(shortcuts)
        if self.check_health():
            return True
        try:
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
