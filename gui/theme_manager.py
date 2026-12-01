#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""主题管理器 - 统一管理 GUI 视觉 token 与主题切换。"""

import sys

from PyQt5.QtCore import QObject, pyqtSignal
from PyQt5.QtWidgets import QApplication

_IS_DARWIN = sys.platform == "darwin"
_UI_FONT_FAMILY = (
    '"PingFang SC", ".AppleSystemUIFont", "Helvetica Neue", sans-serif'
    if _IS_DARWIN
    else '"Microsoft YaHei UI", "微软雅黑", "PingFang SC", ".AppleSystemUIFont", "Segoe UI", sans-serif'
)
_MONO_FONT_FAMILY = (
    '"Menlo", "SF Mono", "PingFang SC", monospace'
    if _IS_DARWIN
    else '"Consolas", "Menlo", "Microsoft YaHei UI", "PingFang SC"'
)
_FONT_BASE = "12pt" if _IS_DARWIN else "9pt"
_FONT_SMALL = "11pt" if _IS_DARWIN else "8.5pt"
_FONT_CHECK = "13pt" if _IS_DARWIN else "10pt"
_FONT_TITLE = "17pt" if _IS_DARWIN else "15pt"


class ThemeManager(QObject):
    """主题管理器类。"""

    theme_changed = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.current_theme = "light"
        self.themes = {
            "light": self._get_light_theme(),
            "dark": self._get_dark_theme(),
        }

    def _build_theme(self, *, name, background, surface, surface_alt, panel, border,
                     border_strong, text, text_muted, accent, accent_soft,
                     success, warning, danger, selection):
        button_colors = {
            "start": {"primary": success, "hover": "#3f9c52", "pressed": "#2f7640"},
            "stop": {"primary": danger, "hover": "#c94949", "pressed": "#a03a3a"},
            "pause": {"primary": warning, "hover": "#c2923f", "pressed": "#9f7532"},
            "add": {"primary": accent, "hover": accent, "pressed": "#285db8"},
            "edit": {"primary": accent, "hover": accent, "pressed": "#285db8"},
            "apply": {"primary": accent, "hover": accent, "pressed": "#285db8"},
            "load": {"primary": accent, "hover": accent, "pressed": "#285db8"},
            "preview": {"primary": accent, "hover": accent, "pressed": "#285db8"},
            "capture": {"primary": accent, "hover": accent, "pressed": "#285db8"},
            "save": {"primary": success, "hover": "#3f9c52", "pressed": "#2f7640"},
            "move": {"primary": "#7f8ea3", "hover": "#708096", "pressed": "#5e6d82"},
            "copy": {"primary": "#7f8ea3", "hover": "#708096", "pressed": "#5e6d82"},
            "duplicate": {"primary": "#7f8ea3", "hover": "#708096", "pressed": "#5e6d82"},
            "paste": {"primary": "#7f8ea3", "hover": "#708096", "pressed": "#5e6d82"},
            "secondary": {"primary": "#7f8ea3", "hover": "#708096", "pressed": "#5e6d82"},
            "default": {"primary": "#7f8ea3", "hover": "#708096", "pressed": "#5e6d82"},
            "clear": {"primary": danger, "hover": "#c94949", "pressed": "#a03a3a"},
            "delete": {"primary": danger, "hover": "#c94949", "pressed": "#a03a3a"},
            "cancel": {"primary": "#7f8ea3", "hover": "#708096", "pressed": "#5e6d82"},
            "ok": {"primary": success, "hover": "#3f9c52", "pressed": "#2f7640"},
            "theme": {"primary": accent, "hover": accent, "pressed": "#285db8"},
        }

        stylesheet = f"""
            QMainWindow {{ background-color: {background}; color: {text}; }}
            QWidget {{
                font-family: {_UI_FONT_FAMILY};
                font-size: {_FONT_BASE};
                background-color: {background};
                color: {text};
            }}
            QFrame#PanelCard, QWidget#PanelCard {{ background-color: {panel}; border: 1px solid {border}; border-radius: 18px; }}
            QFrame#SubtleCard, QWidget#SubtleCard {{ background-color: {surface}; border: 1px solid {border}; border-radius: 14px; }}
            QFrame#ToolbarCard, QWidget#ToolbarCard {{ background-color: {surface}; border: 1px solid {border}; border-radius: 14px; }}
            QGroupBox {{ font-weight: 600; border: 1px solid {border}; border-radius: 14px; margin-top: 18px; padding: 16px; background-color: {surface}; color: {text}; }}
            QGroupBox::title {{ subcontrol-origin: margin; subcontrol-position: top left; left: 14px; top: 7px; padding: 0 8px; color: {text_muted}; background-color: {surface}; font-size: {_FONT_BASE}; font-weight: 600; }}
            QLabel {{ color: {text}; background-color: transparent; }}
            QLabel[role="muted"] {{ color: {text_muted}; }}
            QLabel[role="sectionTitle"] {{ font-size: {_FONT_TITLE}; font-weight: 700; color: {text}; }}
            QLabel[role="sectionMeta"] {{ color: {text_muted}; font-size: {_FONT_BASE}; }}
            QLabel[role="metricValue"] {{ font-size: {_FONT_TITLE}; font-weight: 700; color: {text}; }}
            QLabel[role="metricLabel"] {{ color: {text_muted}; font-size: {_FONT_SMALL}; }}
            QLabel[role="statusPill"] {{ background-color: {accent_soft}; color: {accent}; border: 1px solid {accent_soft}; border-radius: 10px; padding: 4px 10px; font-weight: 600; }}
            QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QTextEdit, QPlainTextEdit {{ background-color: {surface_alt}; border: 1px solid {border}; border-radius: 10px; padding: 8px 10px; color: {text}; selection-background-color: {selection}; selection-color: #ffffff; }}
            QLineEdit:hover, QSpinBox:hover, QDoubleSpinBox:hover, QComboBox:hover, QTextEdit:hover, QPlainTextEdit:hover {{ border-color: {border_strong}; }}
            QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus, QTextEdit:focus, QPlainTextEdit:focus {{ border: 1px solid {accent}; }}
            QLineEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QComboBox:disabled, QTextEdit:disabled, QPlainTextEdit:disabled {{ background-color: {background}; border-color: {border}; color: {text_muted}; }}
            QComboBox::drop-down {{ border: none; width: 26px; }}
            QComboBox::down-arrow {{ image: none; border-left: 5px solid transparent; border-right: 5px solid transparent; border-top: 5px solid {text_muted}; margin-right: 8px; }}
            QComboBox QAbstractItemView {{ background-color: {surface}; border: 1px solid {border}; border-radius: 10px; selection-background-color: {selection}; selection-color: #ffffff; padding: 4px; }}
            QListWidget {{ background-color: {surface_alt}; border: 1px solid {border}; border-radius: 14px; outline: 0; padding: 8px; }}
            QListWidget::item {{ border-radius: 12px; margin: 4px 0; padding: 0; }}
            QListWidget::item:selected {{ background-color: {accent_soft}; color: {text}; }}
            QTabWidget::pane {{ border: 1px solid {border}; border-radius: 18px; background-color: {panel}; top: -1px; }}
            QTabBar::tab {{ background-color: transparent; color: {text_muted}; padding: 10px 18px; margin-right: 4px; border-bottom: 2px solid transparent; font-weight: 600; }}
            QTabBar::tab:selected {{ color: {text}; border-bottom: 2px solid {accent}; }}
            QTabBar::tab:hover:!selected {{ color: {text}; }}
            QScrollArea {{ background-color: transparent; border: none; }}
            QScrollBar:vertical {{ background-color: transparent; width: 10px; margin: 4px; }}
            QScrollBar::handle:vertical {{ background-color: {border_strong}; border-radius: 5px; min-height: 30px; }}
            QScrollBar::handle:vertical:hover {{ background-color: {accent}; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical, QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical, QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal, QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{ border: none; background: none; width: 0; height: 0; }}
            QSplitter::handle {{ background-color: {border}; border-radius: 2px; }}
            QSplitter::handle:hover {{ background-color: {accent}; }}
            QMenuBar {{ background-color: {panel}; border-bottom: 1px solid {border}; padding: 6px 8px; }}
            QMenuBar::item {{ padding: 8px 12px; margin: 0 2px; border-radius: 8px; }}
            QMenuBar::item:selected {{ background-color: {accent_soft}; }}
            QMenu {{ background-color: {panel}; border: 1px solid {border}; border-radius: 12px; padding: 8px; }}
            QMenu::item {{ padding: 8px 22px; border-radius: 8px; }}
            QMenu::item:selected {{ background-color: {accent_soft}; color: {text}; }}
            QMenu::separator {{ height: 1px; background-color: {border}; margin: 6px 10px; }}
            QStatusBar {{ background-color: {panel}; color: {text_muted}; border-top: 1px solid {border}; padding: 6px 10px; }}
            QCheckBox {{ spacing: 8px; color: {text}; }}
            QCheckBox::indicator {{ width: 18px; height: 18px; border-radius: 5px; border: 1px solid {border_strong}; background-color: {surface_alt}; }}
            QCheckBox::indicator:checked {{ background-color: {accent}; border: 1px solid {accent}; }}
            QProgressBar {{ background-color: {surface_alt}; border: 1px solid {border}; border-radius: 8px; height: 12px; text-align: center; }}
            QProgressBar::chunk {{ background-color: {accent}; border-radius: 7px; }}
        """

        return {
            "name": name,
            "colors": {
                "background": background,
                "surface": surface,
                "surface_alt": surface_alt,
                "panel": panel,
                "border": border,
                "border_strong": border_strong,
                "text": text,
                "text_muted": text_muted,
                "accent": accent,
                "accent_soft": accent_soft,
                "success": success,
                "warning": warning,
                "danger": danger,
            },
            "stylesheet": stylesheet,
            "button_colors": button_colors,
        }

    def _get_light_theme(self):
        return self._build_theme(name="浅色模式", background="#f3f5f9", surface="#ffffff", surface_alt="#f8fafc", panel="#ffffff", border="#dbe1ea", border_strong="#b8c3d1", text="#162033", text_muted="#607086", accent="#2f6fed", accent_soft="#eaf1ff", success="#4c8c5a", warning="#c28b2c", danger="#cb5a5a", selection="#dce8ff")

    def _get_dark_theme(self):
        return self._build_theme(name="黑夜模式", background="#141922", surface="#1b2230", surface_alt="#111722", panel="#1a2130", border="#2b3648", border_strong="#43516a", text="#e8edf7", text_muted="#98a6bd", accent="#6ea2ff", accent_soft="#213250", success="#5da86f", warning="#d6a24b", danger="#d46b6b", selection="#2b4269")

    def get_current_theme_name(self):
        return self.themes[self.current_theme]["name"]

    def get_current_theme(self):
        return self.themes[self.current_theme]

    def switch_theme(self, theme_name=None):
        if theme_name is None:
            names = list(self.themes.keys())
            theme_name = names[(names.index(self.current_theme) + 1) % len(names)]
        if theme_name in self.themes:
            self.current_theme = theme_name
            self.apply_theme()
            self.theme_changed.emit(theme_name)
            return True
        return False

    def apply_theme(self):
        app = QApplication.instance()
        if app:
            app.setStyleSheet(self.get_current_theme()["stylesheet"])

    def get_button_colors(self, button_type="default"):
        return self.get_current_theme()["button_colors"].get(button_type, self.get_current_theme()["button_colors"]["default"])

    def get_color(self, color_name):
        return self.get_current_theme()["colors"][color_name]

    def _mix_color(self, first, second, ratio):
        first = first.lstrip("#")
        second = second.lstrip("#")

        def split(value):
            return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)

        r1, g1, b1 = split(first)
        r2, g2, b2 = split(second)
        r = int(r1 * (1 - ratio) + r2 * ratio)
        g = int(g1 * (1 - ratio) + g2 * ratio)
        b = int(b1 * (1 - ratio) + b2 * ratio)
        return f"#{r:02x}{g:02x}{b:02x}"

    def get_semantic_color(self, kind="info"):
        colors = self.get_current_theme()["colors"]
        mapping = {
            "info": colors["accent"],
            "tip": colors["accent"],
            "success": colors["success"],
            "warning": colors["warning"],
            "danger": colors["danger"],
            "result": colors["success"],
            "muted": colors["text_muted"],
        }
        return mapping.get(kind, colors["accent"])

    def build_prompt_style(self, kind="info", compact=False, monospace=False):
        colors = self.get_current_theme()["colors"]
        accent = self.get_semantic_color(kind)
        background = self._mix_color(colors["surface_alt"], accent, 0.12)
        border = self._mix_color(colors["border"], accent, 0.45)
        padding = "10px 12px" if compact else "12px 14px"
        font_family = _MONO_FONT_FAMILY if monospace else _UI_FONT_FAMILY
        return (
            f"QLabel {{ background-color: {background}; border: 1px solid {border}; "
            f"border-left: 4px solid {accent}; border-radius: 10px; padding: {padding}; "
            f"color: {colors['text']}; font-size: {_FONT_BASE}; font-family: {font_family}; line-height: 1.45; }}"
        )

    def build_status_label_style(self, kind="info"):
        colors = self.get_current_theme()["colors"]
        accent = self.get_semantic_color(kind)
        background = self._mix_color(colors["surface_alt"], accent, 0.12)
        return (
            f"QLabel {{ background-color: {background}; color: {accent}; border-radius: 8px; "
            f"padding: 6px 10px; font-weight: 600; }}"
        )

    def build_inline_note_style(self, kind="muted", monospace=False):
        colors = self.get_current_theme()["colors"]
        accent = self.get_semantic_color(kind)
        font_family = _MONO_FONT_FAMILY if monospace else _UI_FONT_FAMILY
        return (
            f"QLabel {{ color: {accent}; padding: 4px 2px; font-size: {_FONT_BASE}; "
            f"font-weight: 600; font-family: {font_family}; background-color: transparent; }}"
        )

    def build_checkbox_panel_style(self):
        colors = self.get_current_theme()["colors"]
        background = self._mix_color(colors["surface_alt"], colors["accent"], 0.10)
        border = self._mix_color(colors["border"], colors["accent"], 0.30)
        return (
            f"QCheckBox {{ color: {colors['text']}; font-size: {_FONT_CHECK}; font-weight: 700; spacing: 8px; "
            f"padding: 10px 12px; background-color: {background}; border: 1px solid {border}; "
            f"border-radius: 10px; }}"
        )

    def build_frame_card_style(self):
        colors = self.get_current_theme()["colors"]
        return (
            f"QFrame {{ background-color: {colors['surface']}; border: 1px solid {colors['border']}; "
            f"border-radius: 14px; padding: 8px; }}"
        )

    def is_dark_theme(self):
        return self.current_theme == "dark"

    def get_theme_button_style(self, size="normal"):
        from gui.button_styles import ButtonStyles
        return ButtonStyles.get_button_style("theme", size)


theme_manager = ThemeManager()


def get_theme_manager():
    """返回可用的全局 ThemeManager；跨测试 Qt 回收 C++ 包装对象时自动重建。"""
    global theme_manager
    try:
        import sip
        deleted = sip.isdeleted(theme_manager)
    except Exception:
        try:
            theme_manager.objectName()
            deleted = False
        except RuntimeError:
            deleted = True
    if deleted:
        theme_manager = ThemeManager()
    return theme_manager


def safe_connect_theme(owner, slot, apply_immediately=True):
    """安全订阅主题变化信号，并在 owner 销毁时自动断开，避免 ERR-045 跨测试崩溃。"""
    manager = get_theme_manager()
    try:
        manager.theme_changed.connect(slot)
    except (RuntimeError, TypeError):
        return None
    if owner is not None and hasattr(owner, "destroyed"):
        def _cleanup(*_args, _mgr=manager, _slot=slot):
            try:
                _mgr.theme_changed.disconnect(_slot)
            except (RuntimeError, TypeError):
                pass
        try:
            owner.destroyed.connect(_cleanup)
        except (RuntimeError, TypeError):
            pass
    if apply_immediately:
        try:
            slot(manager.current_theme)
        except TypeError:
            slot()
        except RuntimeError:
            pass
    return manager
