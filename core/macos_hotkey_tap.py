#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""macOS 纯 Quartz (CGEventTap) 全局热键监听器。

设计目的（解决 ISSUE-026）：
- macOS 13.3+/14/15 上，pynput.keyboard.Listener 在后台线程调用 HIToolbox
  (TISCopyCurrentKeyboardLayoutInputSource / UCKeyTranslate) 转换字符时，遇到中文/日文等
  CJK 输入法会触发系统主线程队列断言 _dispatch_assert_queue_fail (SIGTRAP) 导致进程闪退。
- 本模块仅使用 CoreGraphics 硬件虚拟键码 (kCGKeyboardEventKeycode) 与修饰键标志位，
  全程零接触 HIToolbox / TIS / AppKit，并支持超时自动重连与幽灵修饰键物理状态核验。
"""

import os
import threading
from types import SimpleNamespace

# Apple Events.h 硬件虚拟键码 -> GlobalHotkeyListener 兼容键名
DARWIN_VK_TO_KEY_NAME = {
    0x00: "A", 0x01: "S", 0x02: "D", 0x03: "F", 0x04: "H", 0x05: "G", 0x06: "Z", 0x07: "X",
    0x08: "C", 0x09: "V", 0x0B: "B", 0x0C: "Q", 0x0D: "W", 0x0E: "E", 0x0F: "R", 0x10: "Y",
    0x11: "T", 0x12: "1", 0x13: "2", 0x14: "3", 0x15: "4", 0x16: "6", 0x17: "5", 0x18: "=",
    0x19: "9", 0x1A: "7", 0x1B: "-", 0x1C: "8", 0x1D: "0", 0x1E: "]", 0x1F: "O", 0x20: "U",
    0x21: "[", 0x22: "I", 0x23: "P", 0x25: "L", 0x26: "J", 0x27: "'", 0x28: "K", 0x29: ";",
    0x2A: "\\", 0x2B: ",", 0x2C: "/", 0x2D: "N", 0x2E: "M", 0x2F: ".", 0x32: "`",
    # 控制键与导航键
    0x24: "enter", 0x4C: "enter", 0x30: "tab", 0x31: "space", 0x33: "backspace",
    0x35: "esc", 0x72: "insert", 0x73: "home", 0x74: "page_up", 0x75: "delete",
    0x77: "end", 0x79: "page_down", 0x7B: "left", 0x7C: "right", 0x7D: "down", 0x7E: "up",
    # 功能键 F1 - F20
    0x7A: "f1", 0x78: "f2", 0x63: "f3", 0x76: "f4", 0x60: "f5", 0x61: "f6",
    0x62: "f7", 0x64: "f8", 0x65: "f9", 0x6D: "f10", 0x67: "f11", 0x6F: "f12",
    0x69: "f13", 0x6B: "f14", 0x71: "f15", 0x6A: "f16", 0x40: "f17", 0x4F: "f18",
    0x50: "f19", 0x5A: "f20",
    # 小键盘数字与运算符
    0x52: "0", 0x53: "1", 0x54: "2", 0x55: "3", 0x56: "4",
    0x57: "5", 0x58: "6", 0x59: "7", 0x5B: "8", 0x5C: "9",
    0x45: "+", 0x4E: "-", 0x41: ".", 0x51: "=", 0x4B: "/",
}

# 修饰键虚拟键码 -> (键名, CGEventFlags 掩码, 同组左/右虚拟键码)
DARWIN_MODIFIER_VKS = {
    0x3B: ("ctrl_l", 0x00040000, (0x3B, 0x3E)),
    0x3E: ("ctrl_r", 0x00040000, (0x3B, 0x3E)),
    0x3A: ("alt_l", 0x00080000, (0x3A, 0x3D)),
    0x3D: ("alt_r", 0x00080000, (0x3A, 0x3D)),
    0x38: ("shift_l", 0x00020000, (0x38, 0x3C)),
    0x3C: ("shift_r", 0x00020000, (0x38, 0x3C)),
    0x37: ("cmd_l", 0x00100000, (0x37, 0x36)),
    0x36: ("cmd_r", 0x00100000, (0x37, 0x36)),
    0x39: ("caps_lock", 0x00010000, (0x39,)),
}

DARWIN_MOD_TOKEN_MASK = {
    "CTRL": 0x00040000,
    "ALT": 0x00080000,
    "SHIFT": 0x00020000,
    "META": 0x00100000,
}


def is_darwin_modifier_physically_down(mod_token, quartz_mod=None):
    """通过 Quartz HID 硬件源状态查询修饰键是否仍处于物理按下状态。"""
    mask = DARWIN_MOD_TOKEN_MASK.get(mod_token)
    if not mask:
        return True
    try:
        q = quartz_mod
        if q is None:
            import Quartz as q
        flags = int(q.CGEventSourceFlagsState(q.kCGEventSourceStateHIDSystemState))
        return bool(flags & mask)
    except Exception:
        return True


def make_key_obj(name, vk):
    if len(name) == 1:
        return SimpleNamespace(name=None, char=name, vk=vk)
    return SimpleNamespace(name=name, char=None, vk=vk)


class MacOSQuartzHotkeyListener:
    """与 pynput.keyboard.Listener 接口兼容的纯 Quartz 被动键盘监听器。"""

    def __init__(self, on_press=None, on_release=None, quartz_mod=None):
        self._on_press = on_press
        self._on_release = on_release
        self._quartz = quartz_mod
        self._thread = None
        self._stop_event = threading.Event()
        self._ready_event = threading.Event()
        self._started_ok = False
        self._tap = None
        self._run_loop = None
        self._held_mod_vks = set()

    def start(self):
        if os.environ.get("QT_QPA_PLATFORM", "").strip().lower() == "offscreen":
            raise RuntimeError("offscreen 模式下跳过全局 CGEventTap 监听")
        if self._quartz is None:
            import Quartz
            self._quartz = Quartz
        self._stop_event.clear()
        self._ready_event.clear()
        self._started_ok = False
        self._thread = threading.Thread(target=self._run_loop_thread, name="MacOSQuartzHotkeyTap", daemon=True)
        self._thread.start()
        self._ready_event.wait(timeout=2.0)
        if not self._started_ok:
            self.stop()
            raise RuntimeError("无法创建 macOS CGEventTap（请确认已在 系统设置 -> 隐私与安全性 -> 输入监控/辅助功能 中授权）")

    def is_alive(self):
        return bool(self._started_ok and self._thread is not None and self._thread.is_alive() and not self._stop_event.is_set())

    def stop(self):
        self._stop_event.set()
        q = self._quartz
        tap, self._tap = self._tap, None
        rl, self._run_loop = self._run_loop, None
        if q is not None:
            try:
                if tap is not None:
                    q.CGEventTapEnable(tap, False)
            except Exception:
                pass
            try:
                if rl is not None:
                    q.CFRunLoopStop(rl)
            except Exception:
                pass
        if self._thread is not None and self._thread.is_alive() and threading.current_thread() is not self._thread:
            self._thread.join(timeout=1.0)
        self._started_ok = False

    def _handle_event(self, _proxy, event_type, event, _refcon):
        q = self._quartz
        if event_type in (
            getattr(q, "kCGEventTapDisabledByTimeout", 0xFFFFFFFE),
            getattr(q, "kCGEventTapDisabledByUserInput", 0xFFFFFFFF),
        ):
            if self._tap is not None and not self._stop_event.is_set():
                try:
                    q.CGEventTapEnable(self._tap, True)
                except Exception:
                    pass
            return event

        try:
            vk = int(q.CGEventGetIntegerValueField(event, q.kCGKeyboardEventKeycode))
            if event_type == q.kCGEventFlagsChanged:
                mod_info = DARWIN_MODIFIER_VKS.get(vk)
                if mod_info is None:
                    return event
                mod_name, mask, group_vks = mod_info
                flags = int(q.CGEventGetFlags(event))
                if not (flags & mask):
                    for gvk in group_vks:
                        if gvk in self._held_mod_vks:
                            self._held_mod_vks.discard(gvk)
                            gname = DARWIN_MODIFIER_VKS[gvk][0]
                            if self._on_release:
                                self._on_release(make_key_obj(gname, gvk))
                elif vk not in self._held_mod_vks:
                    self._held_mod_vks.add(vk)
                    if self._on_press:
                        self._on_press(make_key_obj(mod_name, vk))
                else:
                    self._held_mod_vks.discard(vk)
                    if self._on_release:
                        self._on_release(make_key_obj(mod_name, vk))
                return event

            key_name = DARWIN_VK_TO_KEY_NAME.get(vk)
            if key_name is None:
                return event
            key_obj = make_key_obj(key_name, vk)
            if event_type == q.kCGEventKeyDown:
                autorepeat = int(q.CGEventGetIntegerValueField(event, q.kCGKeyboardEventAutorepeat))
                if autorepeat == 0 and self._on_press:
                    self._on_press(key_obj)
            elif event_type == q.kCGEventKeyUp:
                if self._on_release:
                    self._on_release(key_obj)
        except Exception:
            pass
        return event

    def _run_loop_thread(self):
        q = self._quartz
        try:
            mask = (
                (1 << int(q.kCGEventKeyDown))
                | (1 << int(q.kCGEventKeyUp))
                | (1 << int(q.kCGEventFlagsChanged))
            )
            tap = q.CGEventTapCreate(
                q.kCGSessionEventTap,
                q.kCGHeadInsertEventTap,
                q.kCGEventTapOptionListenOnly,
                mask,
                self._handle_event,
                None,
            )
            if tap is None:
                self._ready_event.set()
                return
            source = q.CFMachPortCreateRunLoopSource(None, tap, 0)
            rl = q.CFRunLoopGetCurrent()
            q.CFRunLoopAddSource(rl, source, q.kCFRunLoopDefaultMode)
            q.CGEventTapEnable(tap, True)
            self._tap = tap
            self._run_loop = rl
            self._started_ok = True
            self._ready_event.set()
            while not self._stop_event.is_set():
                q.CFRunLoopRunInMode(q.kCFRunLoopDefaultMode, 0.25, False)
        except Exception:
            self._started_ok = False
            self._ready_event.set()
