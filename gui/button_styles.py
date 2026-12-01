#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""统一按钮样式。"""


class ButtonStyles:
    """按钮样式配置类。"""

    SIZE_STYLES = {
        "small": {"padding": "6px 12px", "height": 30, "font": "9pt"},
        "normal": {"padding": "9px 16px", "height": 38, "font": "9.5pt"},
        "large": {"padding": "12px 18px", "height": 46, "font": "10.5pt"},
    }

    @classmethod
    def _get_colors(cls, button_type):
        try:
            from gui.theme_manager import theme_manager
            return theme_manager.get_button_colors(button_type), theme_manager
        except ImportError:
            return ({"primary": "#7f8ea3", "hover": "#708096", "pressed": "#5e6d82"}, None)

    @classmethod
    def get_button_style(cls, button_type="default", size="normal"):
        colors, theme_manager = cls._get_colors(button_type)
        size_style = cls.SIZE_STYLES.get(size, cls.SIZE_STYLES["normal"])
        disabled_bg = theme_manager.get_color("surface_alt") if theme_manager else "#edf1f6"
        disabled_fg = theme_manager.get_color("text_muted") if theme_manager else "#8a95a6"

        return f"""
        QPushButton {{
            background-color: {colors['primary']};
            color: #ffffff;
            border: none;
            border-radius: 10px;
            padding: {size_style['padding']};
            min-height: {size_style['height']}px;
            font-family: "Microsoft YaHei UI", "微软雅黑", "PingFang SC", ".AppleSystemUIFont", "Segoe UI", sans-serif;
            font-size: {size_style['font']};
            font-weight: 600;
            text-align: center;
        }}
        QPushButton:hover {{ background-color: {colors['hover']}; }}
        QPushButton:pressed {{ background-color: {colors['pressed']}; }}
        QPushButton:disabled {{ background-color: {disabled_bg}; color: {disabled_fg}; }}
        """

    @classmethod
    def get_icon_button_style(cls, button_type="default"):
        colors, theme_manager = cls._get_colors(button_type)
        disabled_bg = theme_manager.get_color("surface_alt") if theme_manager else "#edf1f6"
        disabled_fg = theme_manager.get_color("text_muted") if theme_manager else "#8a95a6"
        return f"""
        QPushButton {{
            background-color: {colors['primary']};
            color: white;
            border: none;
            border-radius: 10px;
            min-width: 34px;
            max-width: 34px;
            min-height: 34px;
            max-height: 34px;
            font-size: 10pt;
            font-weight: 700;
        }}
        QPushButton:hover {{ background-color: {colors['hover']}; }}
        QPushButton:pressed {{ background-color: {colors['pressed']}; }}
        QPushButton:disabled {{ background-color: {disabled_bg}; color: {disabled_fg}; }}
        """

    @classmethod
    def get_toggle_button_style(cls, button_type="default"):
        colors, theme_manager = cls._get_colors(button_type)
        surface = theme_manager.get_color("surface_alt") if theme_manager else "#f8fafc"
        border = theme_manager.get_color("border") if theme_manager else "#dbe1ea"
        disabled_fg = theme_manager.get_color("text_muted") if theme_manager else "#8a95a6"
        return f"""
        QPushButton {{
            background-color: {surface};
            border: 1px solid {border};
            border-radius: 10px;
            padding: 8px 14px;
            color: {colors['primary']};
            font-weight: 600;
        }}
        QPushButton:hover {{ border-color: {colors['primary']}; }}
        QPushButton:checked {{ background-color: {colors['primary']}; border-color: {colors['primary']}; color: white; }}
        QPushButton:disabled {{ color: {disabled_fg}; border-color: {border}; }}
        """

    @classmethod
    def apply_style(cls, button, button_type="default", size="normal"):
        button.setStyleSheet(cls.get_button_style(button_type, size))

    @classmethod
    def apply_icon_style(cls, button, button_type="default"):
        button.setStyleSheet(cls.get_icon_button_style(button_type))

    @classmethod
    def apply_toggle_style(cls, button, button_type="default"):
        button.setStyleSheet(cls.get_toggle_button_style(button_type))


def apply_button_style(button, button_type="default", size="normal"):
    ButtonStyles.apply_style(button, button_type, size)


def apply_icon_button_style(button, button_type="default"):
    ButtonStyles.apply_icon_style(button, button_type)


def apply_toggle_button_style(button, button_type="default"):
    ButtonStyles.apply_toggle_style(button, button_type)
