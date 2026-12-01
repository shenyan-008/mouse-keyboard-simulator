"""步骤管理器主题样式 mixin。"""


class StepManagerStylesMixin:
    """StepManagerWidget 的主题样式方法。"""

    def connect_theme_signals(self):
        try:
            from gui.theme_manager import safe_connect_theme
            safe_connect_theme(self, self.on_theme_changed, apply_immediately=True)
        except (ImportError, RuntimeError):
            pass

    def on_theme_changed(self, theme_name):
        self.update_step_list_selector_style()
        self.update_title_label_style()
        self.update_count_label_style()
        self.update_step_list_style()
        self.refresh_all_step_colors()

    def update_step_list_selector_style(self):
        self.step_list_selector_widget.setStyleSheet("")

    def update_title_label_style(self):
        self.title_label_widget.setProperty("role", "sectionTitle")
        self.title_label_widget.style().unpolish(self.title_label_widget)
        self.title_label_widget.style().polish(self.title_label_widget)

    def update_count_label_style(self):
        self.count_label_widget.setProperty("role", "sectionMeta")
        self.count_label_widget.style().unpolish(self.count_label_widget)
        self.count_label_widget.style().polish(self.count_label_widget)

    def update_step_list_style(self):
        try:
            from gui.theme_manager import theme_manager
            border = theme_manager.get_color("border")
            hover = theme_manager.get_color("accent_soft")
            self.step_list_widget.setStyleSheet(f"""
                QListWidget {{
                    border: 1px solid {border};
                    border-radius: 16px;
                    padding: 8px;
                }}
                QListWidget::item {{
                    margin: 4px 0;
                    padding: 0;
                    border: none;
                }}
                QListWidget::item:hover:!selected {{
                    background-color: {hover};
                }}
            """)
        except ImportError:
            pass
