#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
创建桌面快捷方式工具（基于 pywin32 WScript.Shell，无需额外安装 winshell）。
"""

import os
import sys


def _configure_stdio():
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


_configure_stdio()


def _get_shell_and_desktop():
    from win32com.client import Dispatch
    shell = Dispatch("WScript.Shell")
    desktop = shell.SpecialFolders("Desktop")
    return shell, desktop


def create_desktop_shortcut():
    """在桌面创建直接运行 main.py 的快捷方式"""
    try:
        scripts_dir = os.path.dirname(os.path.abspath(__file__))
        project_dir = os.path.dirname(scripts_dir)
        main_script = os.path.join(project_dir, "main.py")
        icon_path = os.path.join(project_dir, "app_icon.ico")

        shell, desktop = _get_shell_and_desktop()
        shortcut_path = os.path.join(desktop, "自动模拟鼠标键盘程序.lnk")
        shortcut = shell.CreateShortCut(shortcut_path)
        shortcut.Targetpath = sys.executable
        shortcut.Arguments = f'"{main_script}"'
        shortcut.WorkingDirectory = project_dir
        shortcut.IconLocation = icon_path if os.path.exists(icon_path) else sys.executable
        shortcut.Description = "自动模拟鼠标键盘程序"
        shortcut.save()

        print(f"✅ 桌面快捷方式创建成功: {shortcut_path}")
        return True
    except ImportError:
        print("❌ 缺少 pywin32 依赖，请先运行: pip install -r requirements.txt")
        return False
    except Exception as e:
        print(f"❌ 创建快捷方式失败: {e}")
        return False


def create_admin_shortcut():
    """创建指向 启动程序.bat 的快捷方式"""
    try:
        scripts_dir = os.path.dirname(os.path.abspath(__file__))
        project_dir = os.path.dirname(scripts_dir)
        target_bat = os.path.join(scripts_dir, "启动程序.bat")
        icon_path = os.path.join(project_dir, "app_icon.ico")

        shell, desktop = _get_shell_and_desktop()
        shortcut_path = os.path.join(desktop, "自动模拟鼠标键盘程序(启动器).lnk")
        shortcut = shell.CreateShortCut(shortcut_path)
        shortcut.Targetpath = target_bat
        shortcut.WorkingDirectory = project_dir
        if os.path.exists(icon_path):
            shortcut.IconLocation = icon_path
        shortcut.Description = "自动模拟鼠标键盘程序 - 启动脚本"
        shortcut.save()

        print(f"✅ 启动器快捷方式创建成功: {shortcut_path}")
        return True
    except Exception as e:
        print(f"❌ 创建启动器快捷方式失败: {e}")
        return False


def main():
    _configure_stdio()
    print("=" * 60)
    print("🔗 桌面快捷方式创建工具")
    print("=" * 60)
    ok1 = create_desktop_shortcut()
    ok2 = create_admin_shortcut()
    print("=" * 60)
    return 0 if (ok1 or ok2) else 1


if __name__ == "__main__":
    raise SystemExit(main())
