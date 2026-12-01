"""步骤列表项组件。"""

from PyQt5.QtWidgets import QListWidgetItem
from PyQt5.QtGui import QBrush, QColor


class StepItem(QListWidgetItem):
    """步骤项目类。"""

    TYPE_META = {
        "mouse": ("鼠标", "位置操作"),
        "keyboard": ("键盘", "按键操作"),
        "text": ("文本", "输入内容"),
        "delay": ("延迟", "等待"),
        "unknown": ("未知", "未分类"),
    }

    def __init__(self, step_data):
        super().__init__()
        self.step_data = step_data
        self.update_display()

    def update_display(self):
        description = self.step_data.get("description", "未知操作")
        step_type = self.step_data.get("type", "unknown")
        enabled = self.step_data.get("enabled", True)
        step_number = self.listWidget().row(self) + 1 if self.listWidget() else 1
        type_title, type_hint = self.TYPE_META.get(step_type, self.TYPE_META["unknown"])

        summary = description
        detail_parts = [type_title]
        if step_type == "mouse":
            relative_mode = self.step_data.get("relative_mode", "绝对坐标")
            if relative_mode and relative_mode != "绝对坐标":
                detail_parts.append(f"{relative_mode} {self.step_data.get('offset_x', 0):+d},{self.step_data.get('offset_y', 0):+d}")
            else:
                detail_parts.append(f"坐标 {self.step_data.get('x', 0)},{self.step_data.get('y', 0)}")
        elif step_type == "keyboard":
            keys = self.step_data.get("keys", [])
            if keys:
                detail_parts.append(" + ".join(keys[:4]))
            action_mode = self.step_data.get("action_mode", "顺序按下")
            detail_parts.append(action_mode)
            if action_mode in ("顺序按下", "切换按键"):
                if self.step_data.get("key_interval_mode", "fixed") == "random":
                    minimum = self.step_data.get("key_interval_min", 0.5)
                    maximum = self.step_data.get("key_interval_max", 2.0)
                    detail_parts.append(f"间隔随机 {minimum:.2f}s–{maximum:.2f}s")
                else:
                    detail_parts.append(f"间隔 {self.step_data.get('key_interval', 0.0):.2f}s")
            else:
                detail_parts.append("按键间隔不生效")
        elif step_type == "text":
            text = (self.step_data.get("text", "") or "").replace("\n", " ").replace("\r", " ")
            if text:
                detail_parts.append(text[:18] + ("..." if len(text) > 18 else ""))
            if self.step_data.get("simulate_typing", False):
                if self.step_data.get("text_interval_mode", "fixed") == "random":
                    minimum = self.step_data.get("text_interval_min", 0.5)
                    maximum = self.step_data.get("text_interval_max", 2.0)
                    detail_parts.append(f"字符随机 {minimum:.2f}s–{maximum:.2f}s")
                else:
                    detail_parts.append(f"字符间隔 {self.step_data.get('text_interval', 0.0):.2f}s")
        pre_delay = self.step_data.get("pre_delay", 0)
        post_delay = self.step_data.get("post_delay", 0)
        if pre_delay > 0 or post_delay > 0:
            detail_parts.append(f"延迟 {pre_delay:.1f}s + {post_delay:.1f}s")
        if not enabled:
            detail_parts.append("已禁用")

        self.setText(f"[{step_number:02d}] {summary}\n{type_hint} · {' · '.join(detail_parts)}")
        self.set_background_color_by_type(step_type, enabled)

    def get_step_data(self):
        return self.step_data.copy()

    def set_step_data(self, step_data):
        self.step_data = step_data.copy()
        self.update_display()

    def set_background_color_by_type(self, step_type, enabled=True):
        try:
            from gui.theme_manager import theme_manager
            is_dark = theme_manager.is_dark_theme()
        except ImportError:
            is_dark = False
        color_map = {
            "mouse": QColor(232, 240, 255, 255) if not is_dark else QColor(28, 48, 82, 220),
            "keyboard": QColor(237, 244, 250, 255) if not is_dark else QColor(32, 42, 61, 220),
            "text": QColor(239, 247, 239, 255) if not is_dark else QColor(29, 55, 44, 220),
            "delay": QColor(250, 244, 231, 255) if not is_dark else QColor(69, 54, 30, 220),
            "unknown": QColor(239, 241, 245, 255) if not is_dark else QColor(40, 46, 57, 220),
        }
        text_color = QColor(22, 32, 51) if not is_dark else QColor(232, 237, 247)
        if not enabled:
            bg = QColor(233, 236, 242, 255) if not is_dark else QColor(35, 40, 49, 220)
            fg = QColor(115, 126, 143) if not is_dark else QColor(132, 145, 166)
        else:
            bg = color_map.get(step_type, color_map["unknown"])
            fg = text_color
        self.setBackground(QBrush(bg))
        self.setForeground(QBrush(fg))

    def set_execution_highlight(self, is_executing=False):
        if is_executing:
            try:
                from gui.theme_manager import theme_manager
                is_dark = theme_manager.is_dark_theme()
            except ImportError:
                is_dark = False
            bg = QColor(213, 228, 255) if not is_dark else QColor(56, 88, 140)
            fg = QColor(22, 32, 51) if not is_dark else QColor(255, 255, 255)
            self.setBackground(QBrush(bg))
            self.setForeground(QBrush(fg))
        else:
            self.set_background_color_by_type(self.step_data.get("type", "unknown"), self.step_data.get("enabled", True))
