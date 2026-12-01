#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
自动模拟鼠标键盘程序 - 管理员权限启动器
确保程序优先以管理员权限运行；若用户选择不提权，则以 --no-admin 普通权限启动。
"""

import ctypes
import os
import subprocess
import sys


def _configure_stdio():
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


_configure_stdio()


def is_admin():
    """检查是否具有管理员权限"""
    if os.name != "nt":
        return True
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def get_conda_python():
    """获取当前 Python 路径"""
    return sys.executable


def _project_root_and_main():
    current_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    main_script = os.path.join(current_dir, "main.py")
    return current_dir, main_script


def run_as_admin():
    """以管理员权限重新运行程序"""
    try:
        print("🔄 正在请求管理员权限...")
        current_dir, main_script = _project_root_and_main()
        if not os.path.exists(main_script):
            print("❌ 找不到 main.py 文件")
            return False

        python_exe = get_conda_python()
        params = subprocess.list2cmdline([main_script])
        result = ctypes.windll.shell32.ShellExecuteW(
            None, "runas", python_exe, params, current_dir, 1
        )
        if result > 32:
            print("✅ 管理员权限请求成功，程序将在新窗口中启动")
            return True
        print(f"❌ 管理员权限请求未完成（返回码: {result}）")
        return False
    except Exception as e:
        print(f"❌ 启动失败: {e}")
        return False


def main():
    _configure_stdio()
    print("=" * 70)
    print("🚀 自动模拟鼠标键盘程序 - 启动器")
    print("=" * 70)

    current_dir, main_script = _project_root_and_main()
    if not os.path.exists(main_script):
        print("❌ 找不到 main.py 文件")
        return 1

    python_exe = get_conda_python()
    if is_admin():
        print("✅ 已经拥有管理员权限，直接启动主程序...")
        return subprocess.call([python_exe, main_script], cwd=current_dir)

    print("⚠️  当前没有管理员权限（操作管理员窗口可能需要提权）")
    response = input("是否以管理员权限启动程序？(Y/n): ").strip().lower()
    if response in ("", "y", "yes", "是"):
        if run_as_admin():
            return 0
        print("⚠️  将以普通权限继续启动主程序...")

    return subprocess.call([python_exe, main_script, "--no-admin"], cwd=current_dir)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\n程序被用户中断")
        raise SystemExit(130)
