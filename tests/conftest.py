"""
pytest 配置文件：将项目根目录加入 sys.path，
使 tests/ 下的测试文件可以直接 import core 和 gui 模块。
"""
import sys
import os

# 项目根目录 = tests/ 的上一级
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

try:
    from PyQt5 import sip
    if hasattr(sip, "setdestroyonexit"):
        # 防止 Python 解释器退出阶段按哈希随机顺序析构全局 QApplication / QObject 引发 macOS arm64 SIGSEGV (139)
        sip.setdestroyonexit(False)
except Exception:
    pass


def pytest_sessionfinish(session, exitstatus):
    """测试会话结束进入解释器退出前，解除全局单例 QApplication/ThemeManager 的 Python 析构所有权，
    防止 CPython 3.11 finalize_modules 按字典序无序调用 ~QApplication 导致 macOS arm64 SIGSEGV (139)。
    """
    try:
        import gc
        from PyQt5 import sip
        from PyQt5.QtCore import QEvent
        from PyQt5.QtWidgets import QApplication
        if hasattr(sip, "setdestroyonexit"):
            sip.setdestroyonexit(False)
        app = QApplication.instance()
        if app is not None:
            for w in list(app.topLevelWidgets()):
                try:
                    if hasattr(w, "global_hotkey_listener") and w.global_hotkey_listener is not None:
                        w.global_hotkey_listener.stop_listening()
                    w.hide()
                    w.close()
                    w.deleteLater()
                except Exception:
                    pass
            try:
                for w in list(app.topLevelWidgets()):
                    app.sendPostedEvents(w, QEvent.DeferredDelete)
                app.processEvents()
                gc.collect()
                app.processEvents()
            except Exception:
                pass
            if hasattr(sip, "transferto"):
                for w in list(app.topLevelWidgets()):
                    try:
                        sip.transferto(w, None)
                    except Exception:
                        pass
                sip.transferto(app, None)
        if "gui.theme_manager" in sys.modules and hasattr(sip, "transferto"):
            tm = getattr(sys.modules["gui.theme_manager"], "theme_manager", None)
            if tm is not None:
                sip.transferto(tm, None)
    except Exception:
        pass
