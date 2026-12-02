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
    """测试会话结束但解释器尚未销毁模块前，有序关闭残留顶层窗口并清空延迟删除事件。"""
    try:
        from PyQt5.QtCore import QEvent
        from PyQt5.QtWidgets import QApplication
        app = QApplication.instance()
        if app is not None:
            for w in list(app.topLevelWidgets()):
                try:
                    w.close()
                    w.deleteLater()
                except Exception:
                    pass
            app.sendPostedEvents(None, QEvent.DeferredDelete)
            app.processEvents()
    except Exception:
        pass
