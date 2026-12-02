#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""可选长稳挂机自检探针（仅在显式设置 MKS_SOAK_RUN_SECONDS 环境变量时激活，常规运行零加载）。"""

import ctypes
from datetime import datetime
import gc
import json
import os
from pathlib import Path
import sys
import threading
import time

try:
    import resource
except ImportError:  # Windows 无 Unix resource 模块
    resource = None

from PyQt5.QtCore import QPoint, QTimer
from PyQt5.QtGui import QCursor
from PyQt5.QtWidgets import QMenu


class _MachTaskBasicInfo(ctypes.Structure):
    _fields_ = [
        ("virtual_size", ctypes.c_uint64),
        ("resident_size", ctypes.c_uint64),
        ("resident_size_max", ctypes.c_uint64),
        ("user_time_seconds", ctypes.c_int32),
        ("user_time_microseconds", ctypes.c_int32),
        ("system_time_seconds", ctypes.c_int32),
        ("system_time_microseconds", ctypes.c_int32),
        ("policy", ctypes.c_int32),
        ("suspend_count", ctypes.c_int32),
    ]


def _read_rss_mb(pid: int) -> float:
    if os.name == "nt":
        try:
            from ctypes import wintypes

            class _ProcessMemoryCounters(ctypes.Structure):
                _fields_ = [
                    ("cb", wintypes.DWORD),
                    ("PageFaultCount", wintypes.DWORD),
                    ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t),
                ]

            kernel32 = ctypes.windll.kernel32
            psapi = ctypes.windll.psapi
            kernel32.GetCurrentProcess.argtypes = []
            kernel32.GetCurrentProcess.restype = wintypes.HANDLE
            psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
            psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
            pmc = _ProcessMemoryCounters()
            pmc.cb = ctypes.sizeof(pmc)
            if psapi.GetProcessMemoryInfo(kernel32.GetCurrentProcess(), ctypes.byref(pmc), pmc.cb):
                return round(pmc.WorkingSetSize / (1024.0 * 1024.0), 2)
        except Exception:
            pass
        return 0.0
    if sys.platform == "darwin":
        try:
            libc = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
            info = _MachTaskBasicInfo()
            count = ctypes.c_uint32(ctypes.sizeof(info) // ctypes.sizeof(ctypes.c_int32))
            if libc.task_info(libc.mach_task_self(), 20, ctypes.byref(info), ctypes.byref(count)) == 0:
                return round(info.resident_size / (1024.0 * 1024.0), 2)
        except Exception:
            pass
        if resource is not None:
            return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024.0 * 1024.0), 2)
    return 0.0


def _read_os_thread_count(pid: int) -> int:
    if os.name == "nt":
        try:
            from ctypes import wintypes

            class _ThreadEntry32(ctypes.Structure):
                _fields_ = [
                    ("dwSize", wintypes.DWORD),
                    ("cntUsage", wintypes.DWORD),
                    ("th32ThreadID", wintypes.DWORD),
                    ("th32OwnerProcessID", wintypes.DWORD),
                    ("tpBasePri", ctypes.c_long),
                    ("tpDeltaPri", ctypes.c_long),
                    ("dwFlags", wintypes.DWORD),
                ]

            kernel32 = ctypes.windll.kernel32
            kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
            kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
            kernel32.Thread32First.argtypes = [wintypes.HANDLE, ctypes.POINTER(_ThreadEntry32)]
            kernel32.Thread32First.restype = wintypes.BOOL
            kernel32.Thread32Next.argtypes = [wintypes.HANDLE, ctypes.POINTER(_ThreadEntry32)]
            kernel32.Thread32Next.restype = wintypes.BOOL
            kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

            snap = kernel32.CreateToolhelp32Snapshot(0x00000004, 0)
            if snap and snap != wintypes.HANDLE(-1).value:
                try:
                    te = _ThreadEntry32()
                    te.dwSize = ctypes.sizeof(te)
                    count = 0
                    if kernel32.Thread32First(snap, ctypes.byref(te)):
                        while True:
                            if int(te.th32OwnerProcessID) == int(pid):
                                count += 1
                            if not kernel32.Thread32Next(snap, ctypes.byref(te)):
                                break
                    if count > 0:
                        return count
                finally:
                    kernel32.CloseHandle(snap)
        except Exception:
            pass
        return threading.active_count()
    if sys.platform == "darwin":
        try:
            libc = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
            self_task = libc.mach_task_self()
            threads_ptr = ctypes.c_void_p()
            thread_count = ctypes.c_uint32(0)
            if libc.task_threads(self_task, ctypes.byref(threads_ptr), ctypes.byref(thread_count)) == 0:
                n = int(thread_count.value)
                if threads_ptr.value and n > 0:
                    ports = (ctypes.c_uint32 * n).from_address(threads_ptr.value)
                    for port in ports:
                        libc.mach_port_deallocate(self_task, port)
                    libc.vm_deallocate(self_task, threads_ptr, n * ctypes.sizeof(ctypes.c_uint32))
                return n
        except Exception:
            pass
    return threading.active_count()


def _read_win32_gui_handles() -> tuple:
    """在 Windows 下返回当前进程的 (GDI 句柄数, USER 句柄数)；非 Windows 返回 (-1, -1)。"""
    if os.name != "nt":
        return (-1, -1)
    try:
        from ctypes import wintypes
        kernel32 = ctypes.windll.kernel32
        user32 = ctypes.windll.user32
        kernel32.GetCurrentProcess.argtypes = []
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        user32.GetGuiResources.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        user32.GetGuiResources.restype = wintypes.DWORD
        hproc = kernel32.GetCurrentProcess()
        return (int(user32.GetGuiResources(hproc, 0)), int(user32.GetGuiResources(hproc, 1)))
    except Exception:
        return (-1, -1)


def _read_open_fd_count() -> int:
    if os.name != "nt" and os.path.isdir("/dev/fd"):
        try:
            return len(os.listdir("/dev/fd"))
        except OSError:
            pass
    return -1


def attach_soak_probe(
    app,
    window,
    duration_seconds: float,
    interval_seconds: float = 30.0,
    log_path: str = "",
    quit_app_on_finish: bool = True,
):
    """在真实主窗口事件循环内挂载非侵入式长稳挂机验收采样器。"""
    duration_s = max(1.0, float(duration_seconds))
    interval_s = max(0.2, float(interval_seconds))
    total_samples = int(round(duration_s / interval_s))
    pid = os.getpid()
    out_file = Path(log_path) if log_path else None
    if out_file is not None:
        out_file.parent.mkdir(parents=True, exist_ok=True)

    state = {
        "started_mono": 0.0,
        "sample_index": 0,
        "preview_count": 0,
        "context_menu_count": 0,
        "pause_resume_count": 0,
        "finished": False,
        "summary_written": False,
    }

    def _append_record(record: dict):
        line = json.dumps(record, ensure_ascii=False)
        print(f"SOAK_SAMPLE {line}", flush=True)
        if out_file is not None:
            with out_file.open("a", encoding="utf-8") as fp:
                fp.write(line + "\n")

    def _collect_and_schedule():
        if state["finished"]:
            return
        ping_t0 = time.monotonic()

        def _after_ui_ping():
            if state["finished"]:
                return
            ui_ping_ms = round((time.monotonic() - ping_t0) * 1000.0, 3)
            now_mono = time.monotonic()
            elapsed_s = round(now_mono - state["started_mono"], 2)
            idx = state["sample_index"]
            target_s = round(idx * interval_s, 2)

            gc.collect()
            engine = window.automation_engine
            tlw = [w for w in app.topLevelWidgets() if not (isinstance(w, QMenu) and not w.isVisible())]
            active_timers = sum(1 for t in window.findChildren(QTimer) if t.isActive())

            gdi_h, user_h = _read_win32_gui_handles()
            record = {
                "kind": "sample",
                "sample_index": idx,
                "target_s": target_s,
                "elapsed_s": elapsed_s,
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "pid": pid,
                "frozen": bool(getattr(sys, "frozen", False)),
                "rss_mb": _read_rss_mb(pid),
                "os_threads": _read_os_thread_count(pid),
                "py_threads": threading.active_count(),
                "open_fds": _read_open_fd_count(),
                "gdi_handles": gdi_h,
                "user_handles": user_h,
                "ui_ping_ms": ui_ping_ms,
                "window_visible": bool(window.isVisible()),
                "window_responsive": bool(ui_ping_ms < 500.0),
                "top_level_widgets": len(tlw),
                "active_timers": active_timers,
                "is_running": bool(engine.is_running),
                "is_paused": bool(engine.is_paused_state()),
                "current_loop": int(engine.current_loop),
                "execution_results_len": len(engine.execution_results),
                "loop_problems_count": len(getattr(engine, "loop_problems", {})),
                "preview_count": state["preview_count"],
                "context_menu_count": state["context_menu_count"],
                "pause_resume_count": state["pause_resume_count"],
            }
            _append_record(record)

            if idx >= total_samples or elapsed_s >= duration_s - 0.05:
                state["finished"] = True
                window.stop_execution()

                def _shutdown():
                    exec_thread = getattr(engine, "execution_thread", None)
                    if exec_thread is not None and exec_thread.is_alive():
                        exec_thread.join(timeout=1.0)
                    app.processEvents()
                    end_gdi, end_user = _read_win32_gui_handles()
                    end_record = {
                        "kind": "summary",
                        "elapsed_s": round(time.monotonic() - state["started_mono"], 2),
                        "total_samples": idx + 1,
                        "final_loop": int(engine.current_loop),
                        "engine_stopped": not bool(engine.is_running),
                        "rss_mb": _read_rss_mb(pid),
                        "open_fds": _read_open_fd_count(),
                        "gdi_handles": end_gdi,
                        "user_handles": end_user,
                        "os_threads": _read_os_thread_count(pid),
                        "preview_count": state["preview_count"],
                        "context_menu_count": state["context_menu_count"],
                        "pause_resume_count": state["pause_resume_count"],
                    }
                    _append_record(end_record)
                    state["summary_written"] = True
                    window.close()
                    if quit_app_on_finish:
                        app.quit()

                QTimer.singleShot(350, _shutdown)
                return

            state["sample_index"] = idx + 1
            next_target = state["started_mono"] + state["sample_index"] * interval_s
            wait_ms = max(10, int(round((next_target - time.monotonic()) * 1000.0)))
            QTimer.singleShot(wait_ms, _collect_and_schedule)

        QTimer.singleShot(0, _after_ui_ping)

    def _run_interleaved_ui_exercise():
        if state["finished"] or not window.automation_engine.is_running:
            return
        try:
            saved_pos = QCursor.pos()
            sp = window.step_manager.step_detail_panel.screen_position
            sp.relative_mode_combo.setCurrentText("绝对坐标")
            sp.x_spin.setValue(24)
            sp.y_spin.setValue(48)
            sp.preview_target_position(duration_ms=320)
            QCursor.setPos(saved_pos)
            if sys.platform == "darwin" and os.environ.get("QT_QPA_PLATFORM", "").strip().lower() not in ("offscreen", "minimal"):
                try:
                    import Quartz
                    Quartz.CGWarpMouseCursorPosition((float(saved_pos.x()), float(saved_pos.y())))
                except Exception:
                    pass
            state["preview_count"] += 1
        except Exception:
            pass

        try:
            is_headless_qpa = os.environ.get("QT_QPA_PLATFORM", "").strip().lower() in ("offscreen", "minimal")
            if is_headless_qpa:
                orig_exec = QMenu.exec_
                QMenu.exec_ = lambda self_menu, *_a: None
                try:
                    window.step_manager.show_context_menu(QPoint(18, 18))
                finally:
                    QMenu.exec_ = orig_exec
            else:
                QTimer.singleShot(
                    60,
                    lambda: [w.close() for w in app.topLevelWidgets() if isinstance(w, QMenu) and w.isVisible()],
                )
                window.step_manager.show_context_menu(QPoint(18, 18))
            state["context_menu_count"] += 1
        except Exception:
            pass

        if not state["finished"]:
            QTimer.singleShot(max(500, int(min(60.0, duration_s / 3.0) * 1000)), _run_interleaved_ui_exercise)

    def _run_interleaved_pause_resume():
        if state["finished"] or not window.automation_engine.is_running:
            return
        if not window.automation_engine.is_paused_state():
            window.pause_execution()

            def _resume():
                if not state["finished"] and window.automation_engine.is_paused_state():
                    window.pause_execution()
                    state["pause_resume_count"] += 1

            QTimer.singleShot(600, _resume)
        if not state["finished"]:
            QTimer.singleShot(max(800, int(min(150.0, duration_s / 2.5) * 1000)), _run_interleaved_pause_resume)

    def _kickoff():
        sm = window.step_manager
        sm.load_steps([
            {"type": "delay", "duration": 0.04, "enabled": True, "description": "长稳循环步进A"},
            {"type": "delay", "duration": 0.04, "enabled": True, "description": "长稳循环步进B"},
        ])
        if sm.step_list.count() > 0:
            sm.step_list.setCurrentRow(0)
        cp = window.control_panel
        cp.loop_execution_check.setChecked(True)
        cp.infinite_loop_check.setChecked(True)
        cp.loop_interval_spin.setValue(0.02)
        cp.speed_factor_spin.setValue(1.0)
        window.start_execution()
        state["started_mono"] = time.monotonic()
        QTimer.singleShot(80, _collect_and_schedule)
        QTimer.singleShot(max(300, int(min(15.0, duration_s * 0.2) * 1000)), _run_interleaved_ui_exercise)
        QTimer.singleShot(max(450, int(min(45.0, duration_s * 0.4) * 1000)), _run_interleaved_pause_resume)

    QTimer.singleShot(250, _kickoff)
    return state
