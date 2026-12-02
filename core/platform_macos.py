#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""macOS (darwin) 平台专属兼容辅助模块。

职责：
1. 安全移入 macOS 废纸篓 (~/.Trash)，严格遵循零永久删除原则（重名自动加时间戳防覆盖）。
2. macOS 系统剪贴板写入 (pbcopy) 与 Command+V 粘贴、Unicode/中文逐字输入（支持中断与暂停）。
3. macOS 屏幕中心尺寸与前台活动窗口左上角坐标查询（支持 Quartz 或 osascript）。
4. macOS 辅助功能 (Accessibility / AXIsProcessTrusted) 权限状态检测。
"""

from datetime import datetime
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time


def is_macos():
    """判断当前是否为 macOS 平台。"""
    return sys.platform == "darwin"


def move_to_macos_trash(path, trash_dir=None):
    """将文件或目录移入 macOS 用户废纸篓 (~/.Trash)，绝不覆盖已有同名文件，绝不永久删除。"""
    source = Path(path)
    if not source.exists():
        return True
    target_root = Path(trash_dir) if trash_dir is not None else (Path.home() / ".Trash")
    try:
        target_root.mkdir(parents=True, exist_ok=True)
        dest = target_root / source.name
        if dest.exists():
            stamp = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{time.time_ns() % 1000000}"
            if source.suffix:
                stem = source.name[: -len(source.suffix)]
                dest = target_root / f"{stem}_{stamp}{source.suffix}"
            else:
                dest = target_root / f"{source.name}_{stamp}"
        shutil.move(str(source), str(dest))
        return not source.exists() and dest.exists()
    except OSError:
        return False


def set_macos_clipboard_text(text, run_cmd=subprocess.run):
    """通过 macOS 原生 pbcopy 设置 UTF-8 剪贴板文本（可在后台线程安全调用）。"""
    payload = "" if text is None else str(text)
    last_error = None
    for _ in range(5):
        try:
            run_cmd(
                ["pbcopy"],
                input=payload.encode("utf-8"),
                check=True,
                timeout=3,
            )
            return
        except Exception as exc:
            last_error = exc
            time.sleep(0.05)
    raise RuntimeError(f"无法写入 macOS 剪贴板 (pbcopy): {last_error}")


def paste_clipboard_macos(wait_func=None):
    """在 macOS 上发送 Command+V 粘贴，使用 try...finally 确保修饰键必释放。"""
    sleeper = wait_func or time.sleep
    from pynput import keyboard

    kb = keyboard.Controller()
    cmd_key = getattr(keyboard.Key, "cmd", None) or keyboard.Key.ctrl
    kb.press(cmd_key)
    try:
        sleeper(0.02)
        kb.press("v")
        kb.release("v")
        sleeper(0.02)
    finally:
        kb.release(cmd_key)


def execute_macos_text_action(
    text,
    simulate_typing=False,
    auto_enter=False,
    text_interval=0.05,
    check_interrupt=None,
    sleep_func=None,
    clipboard_setter=None,
):
    """在 macOS 上执行中文/ASCII/符号文本输入（支持逐字输入或剪贴板 Cmd+V 整段粘贴）。"""
    guard = check_interrupt or (lambda: None)
    sleeper = sleep_func or time.sleep
    set_clip = clipboard_setter or set_macos_clipboard_text

    from pynput import keyboard

    kb = keyboard.Controller()
    guard()

    if simulate_typing:
        for index, ch in enumerate(text):
            guard()
            if ch == "\r":
                continue
            if ch == "\n":
                kb.press(keyboard.Key.enter)
                kb.release(keyboard.Key.enter)
            elif ch == "\t":
                kb.press(keyboard.Key.tab)
                kb.release(keyboard.Key.tab)
            else:
                kb.type(ch)
            if callable(text_interval):
                delay = float(text_interval() or 0.0)
                if delay > 0:
                    sleeper(delay)
            elif text_interval and text_interval > 0 and index < len(text) - 1:
                sleeper(text_interval)
    else:
        set_clip(text)
        sleeper(0.04)
        guard()
        paste_clipboard_macos(wait_func=sleeper)

    if auto_enter:
        sleeper(0.05)
        guard()
        kb.press(keyboard.Key.enter)
        kb.release(keyboard.Key.enter)


def get_macos_screen_center():
    """获取 macOS 主屏幕中心坐标（逻辑点，与 PyAutoGUI/Pynput/Cocoa 坐标系 1:1 对齐）。"""
    try:
        from PyQt5.QtGui import QGuiApplication

        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            geom = screen.geometry()
            if geom.width() > 0 and geom.height() > 0:
                return geom.x() + geom.width() // 2, geom.y() + geom.height() // 2
    except Exception:
        pass
    try:
        import pyautogui

        size = pyautogui.size()
        if size[0] > 0 and size[1] > 0:
            return int(size[0]) // 2, int(size[1]) // 2
    except Exception:
        pass
    raise RuntimeError("无法获取 macOS 主屏幕尺寸")


def _query_quartz_window_origin(exclude_pid=None, quartz_mod=None):
    """通过 Quartz CGWindowListCopyWindowInfo 按真实 Z 序读取最上层目标窗口左上角（零 AppleEvents 权限弹窗、亚毫秒级）。"""
    q = quartz_mod
    if q is None:
        import Quartz as q
    options = int(q.kCGWindowListOptionOnScreenOnly) | int(q.kCGWindowListExcludeDesktopElements)
    win_list = q.CGWindowListCopyWindowInfo(options, q.kCGNullWindowID) or []
    excluded = int(exclude_pid) if exclude_pid is not None else None
    first_valid = None
    for win in win_list:
        try:
            if int(win.get("kCGWindowLayer", -1)) != 0:
                continue
            if float(win.get("kCGWindowAlpha", 1.0)) <= 0.01:
                continue
            bounds = win.get("kCGWindowBounds") or {}
            w = float(bounds.get("Width", 0) or 0)
            h = float(bounds.get("Height", 0) or 0)
            if w <= 40 or h <= 40:
                continue
            origin = (int(round(float(bounds.get("X", 0)))), int(round(float(bounds.get("Y", 0)))))
            if first_valid is None:
                first_valid = origin
            owner_pid = int(win.get("kCGWindowOwnerPID", -1))
            if excluded is None or owner_pid != excluded:
                return origin
        except (TypeError, ValueError):
            continue
    return first_valid


def get_macos_foreground_window_origin(run_cmd=subprocess.run, exclude_pid=None, quartz_mod=None):
    """获取 macOS 当前前台目标应用窗口左上角坐标 (x, y)（优先使用 Quartz Z 序查询，回退 osascript）。"""
    if quartz_mod is not None or run_cmd is subprocess.run:
        try:
            quartz_origin = _query_quartz_window_origin(exclude_pid=exclude_pid, quartz_mod=quartz_mod)
            if quartz_origin is not None:
                return quartz_origin
        except Exception:
            pass
    if exclude_pid is None:
        script = (
            'tell application "System Events"\n'
            "  set frontApp to first application process whose frontmost is true\n"
            "  set winPos to position of front window of frontApp\n"
            '  return (item 1 of winPos as string) & "," & (item 2 of winPos as string)\n'
            "end tell"
        )
    else:
        pid_int = int(exclude_pid)
        script = (
            'tell application "System Events"\n'
            "  set targetApp to first application process whose frontmost is true\n"
            f"  if (unix id of targetApp) is {pid_int} then\n"
            "    try\n"
            f"      set targetApp to first application process whose visible is true and (unix id) is not {pid_int} and (count of windows) > 0\n"
            "    end try\n"
            "  end if\n"
            "  set winPos to position of front window of targetApp\n"
            '  return (item 1 of winPos as string) & "," & (item 2 of winPos as string)\n'
            "end tell"
        )
    try:
        proc = run_cmd(
            ["osascript", "-e", script],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(
            "调用 osascript 读取前台窗口超时（请确认已在 系统设置 -> 隐私与安全性 -> 辅助功能 与 自动化(System Events) 中授权）"
        ) from exc
    except Exception as exc:
        raise RuntimeError(f"调用 osascript 读取前台窗口失败: {exc}") from exc

    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()
        raise RuntimeError(
            f"无法读取 macOS 前台窗口坐标（请确认已在 系统设置 -> 隐私与安全性 -> 辅助功能 中授权）: {detail}"
        )

    raw = (proc.stdout or "").strip()
    parts = [p.strip() for p in raw.split(",")]
    if len(parts) != 2:
        raise RuntimeError(f"无法解析前台窗口坐标返回结果: {raw!r}")
    try:
        return int(float(parts[0])), int(float(parts[1]))
    except ValueError as exc:
        raise RuntimeError(f"前台窗口坐标格式无效: {raw!r}") from exc


def check_macos_accessibility(prompt=False):
    """检测当前进程是否已获得 macOS 辅助功能 (Accessibility) 信任授权。"""
    if sys.platform != "darwin":
        return True
    try:
        import ctypes
        import ctypes.util

        lib_path = (
            ctypes.util.find_library("ApplicationServices")
            or "/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices"
        )
        app_services = ctypes.cdll.LoadLibrary(lib_path)
        if not prompt:
            app_services.AXIsProcessTrusted.restype = ctypes.c_bool
            return bool(app_services.AXIsProcessTrusted())

        cf_path = (
            ctypes.util.find_library("CoreFoundation")
            or "/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation"
        )
        cf = ctypes.cdll.LoadLibrary(cf_path)
        k_cf_boolean_true = ctypes.c_void_p.in_dll(cf, "kCFBooleanTrue")
        k_ax_trusted_prompt = ctypes.c_void_p.in_dll(
            app_services, "kAXTrustedCheckOptionPrompt"
        )
        cf.CFDictionaryCreate.restype = ctypes.c_void_p
        cf.CFDictionaryCreate.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_void_p),
            ctypes.POINTER(ctypes.c_void_p),
            ctypes.c_long,
            ctypes.c_void_p,
            ctypes.c_void_p,
        ]
        keys = (ctypes.c_void_p * 1)(k_ax_trusted_prompt)
        values = (ctypes.c_void_p * 1)(k_cf_boolean_true)
        options = cf.CFDictionaryCreate(None, keys, values, 1, None, None)
        try:
            app_services.AXIsProcessTrustedWithOptions.argtypes = [ctypes.c_void_p]
            app_services.AXIsProcessTrustedWithOptions.restype = ctypes.c_bool
            return bool(app_services.AXIsProcessTrustedWithOptions(options))
        finally:
            if options:
                cf.CFRelease.argtypes = [ctypes.c_void_p]
                cf.CFRelease(options)
    except Exception:
        # 若系统库加载异常，不阻塞启动，由后续实际监听状态提示
        return True
