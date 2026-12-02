#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
自动模拟鼠标键盘程序 - 主程序
"""

import sys
import os
import subprocess

if sys.platform == "darwin" and getattr(sys, "frozen", False):
    os.environ.setdefault("OPENSSL_CONF", "/dev/null")
    os.environ.setdefault("OPENSSL_MODULES", "/dev/null")
    os.environ.setdefault("TERMINFO", "/usr/share/terminfo")
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont


def _configure_stdio():
    """防止 Windows 默认 GBK 控制台输出 Unicode/emoji 时直接崩溃，并兼容无控制台模式。"""
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


_configure_stdio()

# 导入功能模块
from gui.main_window import MainWindow
from core.config_manager import ConfigManager
from core.config_paths import default_config_file, migrate_into_program_data
from core.version import APP_TITLE, APP_VERSION

def get_conda_python():
    """获取当前Python路径"""
    return sys.executable


def _run_smoke_test():
    """打包产物冒烟检查：不进入 GUI、不请求提权，验证冻结路径与模块导入。"""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt5.QtWidgets import QApplication
    app = QApplication(sys.argv[:1])
    app.setApplicationName("自动模拟鼠标键盘程序")
    app.setOrganizationName("AutoSimulator")
    from core.config_paths import config_root, default_config_file, project_root
    from core.config_manager import ConfigManager
    print("SMOKE_FROZEN", getattr(sys, "frozen", False))
    print("SMOKE_VERSION", APP_VERSION)
    print("SMOKE_EXE", sys.executable)
    print("SMOKE_PROJECT_ROOT", project_root())
    print("SMOKE_CONFIG_ROOT", config_root())
    print("SMOKE_CONFIG_EXISTS", default_config_file().exists())
    print("SMOKE_CONFIG_MANAGER", ConfigManager().config_file)
    import core.engine_core  # noqa: F401
    import gui.main_window  # noqa: F401
    print("SMOKE_BACKENDS", core.engine_core.AutomationEngine().get_available_libraries())
    print("SMOKE_IMPORTS_OK")
    return 0


def _build_elevation_command(argv=None):
    """构造提权重启所需的 (executable, params, working_dir)，避免依赖 .py 文件关联。"""
    args = list(sys.argv if argv is None else argv)
    extra_args = [arg for arg in args[1:] if arg != "--no-admin"]
    if getattr(sys, "frozen", False):
        executable = os.path.abspath(sys.executable)
        working_dir = os.path.dirname(executable)
        params = subprocess.list2cmdline(extra_args) if extra_args else ""
    else:
        script_path = os.path.abspath(args[0] if args else __file__)
        executable = os.path.abspath(sys.executable)
        working_dir = os.path.dirname(script_path)
        params = subprocess.list2cmdline([script_path, *extra_args])
    return executable, params, working_dir


def check_admin_rights(argv=None):
    """检查并尝试请求管理员权限。

    返回值：
    - "admin": 已拥有管理员权限（或非 Windows 平台无需 UAC）
    - "elevated": 已成功通过 UAC 启动提权子进程，当前进程应退出
    - "degraded": 用户指定 --no-admin、取消 UAC 或提权失败，降级为普通权限继续运行
    """
    args = list(sys.argv if argv is None else argv)
    if "--no-admin" in args:
        print("ℹ️  已通过 --no-admin 以普通权限启动（对管理员窗口的模拟可能受限）")
        return "degraded"
    if os.name != "nt":
        return "admin"

    try:
        import ctypes
        if ctypes.windll.shell32.IsUserAnAdmin():
            return "admin"

        print("⚠️  检测到程序未以管理员身份运行，正在请求管理员权限...")
        executable, params, working_dir = _build_elevation_command(args)
        result = ctypes.windll.shell32.ShellExecuteW(
            None, "runas", executable, params, working_dir, 1
        )
        if result > 32:
            return "elevated"

        print(f"⚠️  未获取管理员权限（返回码: {result}），将以降级普通权限继续启动")
        return "degraded"
    except Exception as e:
        print(f"⚠️  管理员权限检查异常（{e}），将以降级普通权限继续启动")
        return "degraded"

def main():
    _configure_stdio()
    if "--smoke-test" in sys.argv:
        return _run_smoke_test()
    print("="*60)
    print(f"🚀 {APP_TITLE} v{APP_VERSION}")
    print("="*60)
    
    # 设置DPI感知（Windows 保持与 PyAutoGUI/Win32 物理像素坐标 1:1 一致；macOS 启用 Retina 高分屏缩放）
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.user32.SetProcessDPIAware()
            print("✅ DPI感知已启用")
        except Exception as e:
            print(f"⚠️  DPI感知设置失败: {e}")
    elif sys.platform == "darwin":
        QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    
    # 检查管理员权限；成功提权则退出当前进程，取消/失败则安全降级运行
    privilege_state = check_admin_rights()
    if privilege_state == "elevated":
        return 0
    if privilege_state == "admin":
        print("✅ 管理员权限验证通过")
    else:
        print("ℹ️  当前以普通权限运行，如需操作管理员权限窗口请以管理员身份重启")
    print("📱 正在初始化应用程序...")

    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication(sys.argv)
    app.setApplicationName("自动模拟鼠标键盘程序")
    app.setOrganizationName("AutoSimulator")
    print("📂 正在检查程序目录 data 文件夹...")
    # 便携模式：所有配置统一放在程序目录的 data 下；旧位置只复制、不删除
    if not default_config_file().exists():
        migration = migrate_into_program_data()
        if migration["copied"]:
            print(f"✅ 配置已复制到程序目录: {migration['target']}（{len(migration['copied'])} 个文件；旧位置文件保留未动）")
        if migration["kept"]:
            print(f"ℹ️  已有相同配置，未重复复制（{len(migration['kept'])} 个）")
        for problem in migration["errors"]:
            print(f"⚠️  配置迁移问题: {problem}")
    else:
        print(f"✅ 程序目录配置已存在，跳过迁移: {default_config_file()}")

    config_manager = ConfigManager()
    legacy_root = (os.path.dirname(os.path.abspath(sys.executable))
                   if getattr(sys, "frozen", False)
                   else os.path.dirname(os.path.abspath(__file__)))
    legacy_config = os.path.join(legacy_root, "config.json")
    if not os.path.exists(config_manager.config_file) and os.path.exists(legacy_config):
        print("⚠️  配置迁移未完成，本次仍使用程序目录配置")
        config_manager = ConfigManager(
            legacy_config,
            os.path.join(legacy_root, "configs"),
        )
    print(f"📂 用户配置目录: {config_manager.config_file}")
    
    print("🎨 正在加载界面样式...")
    print("🖼️  正在创建主窗口...")
    
    window = MainWindow(config_manager=config_manager)
    if privilege_state == "degraded":
        window.statusBar().showMessage("当前以普通权限运行（对管理员权限窗口的模拟可能受限）", 8000)
    elif sys.platform == "darwin":
        from core.platform_macos import check_macos_accessibility
        if not check_macos_accessibility(prompt=False):
            msg = "⚠️ 请前往 系统设置 -> 隐私与安全性 -> 辅助功能 与 输入监控 勾选授权本程序，否则模拟键鼠与全局热键会被系统拦截"
            print(msg)
            window.statusBar().showMessage(msg, 15000)
    print("✅ 主窗口创建完成")
    print("🖥️  正在显示界面...")
    window.show()
    
    print("🎯 程序启动完成，等待用户操作...")
    print("="*60)

    soak_seconds = os.environ.get("MKS_SOAK_RUN_SECONDS", "").strip()
    if soak_seconds:
        from core.soak_probe import attach_soak_probe
        attach_soak_probe(
            app,
            window,
            duration_seconds=float(soak_seconds),
            interval_seconds=float(os.environ.get("MKS_SOAK_INTERVAL_SECONDS", "30") or 30.0),
            log_path=os.environ.get("MKS_SOAK_LOG_PATH", ""),
        )

    sys.exit(app.exec_())

if __name__ == "__main__":
    main()
