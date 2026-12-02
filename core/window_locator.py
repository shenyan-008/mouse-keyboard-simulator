#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""跨平台活动目标窗口左上角定位器（统一供自动化引擎与 GUI「🎯 测试定位」复用）。

解决痛点：
1. 当用户通过鼠标点击本程序窗口内的「开始执行」按钮或打开模态编辑弹窗时，系统前台窗口为本程序自身；
   若直接取 GetForegroundWindow / frontmost process，会把本程序窗口误判为自动化目标窗口。
2. Windows 10/11 Z 序顶层常驻 DWM 隐形后台窗口（DWMWA_CLOAKED）与任务栏/桌面壳层窗口，必须过滤。
"""

import os
import sys


def get_target_window_origin(prefer_external_to_pid=None):
    """返回当前目标窗口左上角坐标 (x, y)。

    若 prefer_external_to_pid 指定了本进程 PID，且当前前台窗口恰好属于本进程（或为空），
    将自动沿 Z 序向下查找首个真实的外部可见窗口；若桌面不存在其他可见窗口则回退至原前台窗口。
    """
    if sys.platform == "darwin":
        from core.platform_macos import get_macos_foreground_window_origin
        if prefer_external_to_pid is None:
            return get_macos_foreground_window_origin()
        return get_macos_foreground_window_origin(exclude_pid=prefer_external_to_pid)

    if os.name == "nt":
        try:
            import ctypes

            class _RECT(ctypes.Structure):
                _fields_ = [
                    ("left", ctypes.c_long), ("top", ctypes.c_long),
                    ("right", ctypes.c_long), ("bottom", ctypes.c_long),
                ]

            user32 = ctypes.windll.user32
            orig_hwnd = user32.GetForegroundWindow()
            hwnd = orig_hwnd

            get_wtpid = getattr(user32, "GetWindowThreadProcessId", None)
            get_top = getattr(user32, "GetTopWindow", None)

            def _hwnd_pid(h):
                if get_wtpid is None or not h:
                    return -1
                pid = ctypes.c_ulong(0)
                get_wtpid(h, ctypes.byref(pid))
                return int(pid.value)

            need_fallback = (
                prefer_external_to_pid is not None
                and get_top is not None
                and (not hwnd or _hwnd_pid(hwnd) == int(prefer_external_to_pid))
            )
            if need_fallback:
                own_pid = int(prefer_external_to_pid)
                gw_hwndnext = 2
                gwl_exstyle = -20
                ws_ex_toolwindow = 0x00000080
                ws_ex_noactivate = 0x08000000
                dwmwa_cloaked = 14
                shell_classes = {
                    "Shell_TrayWnd", "Shell_SecondaryTrayWnd",
                    "Progman", "WorkerW", "IME", "MSCTFIME UI",
                }
                dwmapi = getattr(ctypes.windll, "dwmapi", None)

                def _is_cloaked(h):
                    if dwmapi is None or not hasattr(dwmapi, "DwmGetWindowAttribute"):
                        return False
                    cloaked = ctypes.c_int(0)
                    hr = dwmapi.DwmGetWindowAttribute(
                        h, dwmwa_cloaked, ctypes.byref(cloaked), ctypes.sizeof(cloaked)
                    )
                    return hr == 0 and cloaked.value != 0

                def _class_name(h):
                    buf = ctypes.create_unicode_buffer(128)
                    user32.GetClassNameW(h, buf, 128)
                    return buf.value

                cur = get_top(None)
                found_external = 0
                while cur:
                    if (
                        user32.IsWindowVisible(cur)
                        and not user32.IsIconic(cur)
                        and _hwnd_pid(cur) != own_pid
                        and not _is_cloaked(cur)
                    ):
                        ex = user32.GetWindowLongW(cur, gwl_exstyle)
                        cls_name = _class_name(cur)
                        if (
                            not (ex & ws_ex_toolwindow)
                            and not (ex & ws_ex_noactivate)
                            and cls_name not in shell_classes
                            and user32.GetWindowTextLengthW(cur) > 0
                        ):
                            r = _RECT()
                            if (
                                user32.GetWindowRect(cur, ctypes.byref(r))
                                and (r.right - r.left) > 20
                                and (r.bottom - r.top) > 20
                            ):
                                found_external = cur
                                break
                    cur = user32.GetWindow(cur, gw_hwndnext)
                if found_external:
                    hwnd = found_external

            if not hwnd:
                raise RuntimeError("当前没有活动窗口")
            rect = _RECT()
            if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                raise RuntimeError("无法读取当前活动窗口坐标")
            return int(rect.left), int(rect.top)
        except RuntimeError:
            raise
        except Exception as exc:
            raise RuntimeError(f"获取活动窗口位置失败: {exc}") from exc

    raise RuntimeError("当前平台暂不支持读取前台窗口坐标")
