"""步骤列表管理 mixin"""

from PyQt5.QtWidgets import QInputDialog, QMessageBox


class StepManagerListsMixin:
    """StepManagerWidget 的多步骤列表管理和持久化方法。"""

    def refresh_step_list_selector(self, suspend_signals=False):
        """刷新步骤列表选择器；加载阶段可屏蔽信号，避免触发保存。"""
        if not self.config_manager:
            return

        if suspend_signals:
            self.step_list_selector.blockSignals(True)
        try:
            current_selection = self.step_list_selector.currentText()
            self.step_list_selector.clear()
            step_lists = self.config_manager.get_step_lists()

            if not step_lists:
                new_list_name = self.config_manager.create_new_step_list()
                if new_list_name:
                    step_lists = self.config_manager.get_step_lists()
                else:
                    step_lists = {"我的步骤1": []}

            for list_name in sorted(step_lists.keys()):
                self.step_list_selector.addItem(list_name)

            if current_selection and current_selection in step_lists:
                self.step_list_selector.setCurrentText(current_selection)
            else:
                current_list = self.config_manager.get_current_step_list_name()
                if current_list in step_lists:
                    self.step_list_selector.setCurrentText(current_list)
                elif step_lists:
                    first_list = list(step_lists.keys())[0]
                    self.step_list_selector.setCurrentText(first_list)
        finally:
            if suspend_signals:
                self.step_list_selector.blockSignals(False)

    def on_step_list_changed(self, list_name):
        """步骤列表切换事件"""
        if getattr(self, "_suspend_config_writes", False):
            return
        if not self.config_manager or not list_name:
            return

        if (self.current_step_list_name and
            self.current_step_list_name != list_name and
            hasattr(self, '_steps_have_been_modified') and
            self._steps_have_been_modified):
            current_steps = self.get_all_steps()
            if not self.config_manager.save_step_list(self.current_step_list_name, current_steps):
                QMessageBox.warning(
                    self, "保存失败",
                    f"步骤列表 '{self.current_step_list_name}' 保存失败，已取消切换以防丢失修改。"
                )
                self.step_list_selector.blockSignals(True)
                try:
                    self.step_list_selector.setCurrentText(self.current_step_list_name)
                finally:
                    self.step_list_selector.blockSignals(False)
                return

        self.current_step_list_name = list_name
        self.config_manager.set_current_step_list(list_name)
        steps = self.config_manager.get_step_list(list_name)
        self.load_steps(steps)
        self.reset_undo_history()
        self._steps_have_been_modified = False

        step_lists = self.config_manager.get_step_lists()
        self.delete_list_btn.setEnabled(len(step_lists) > 1)
        self.step_list_changed.emit(list_name)

    def create_new_step_list(self):
        """创建新的步骤列表"""
        if not self.config_manager:
            return

        new_name = self.config_manager.create_new_step_list()
        if new_name:
            self.refresh_step_list_selector()
            self.step_list_selector.setCurrentText(new_name)

    def rename_current_step_list(self):
        """重命名当前步骤列表"""
        if not self.config_manager:
            return

        current_name = self.current_step_list_name
        if not current_name:
            return

        new_name, ok = QInputDialog.getText(
            self, "重命名步骤列表",
            f"请输入新名称:",
            text=current_name
        )

        if ok and new_name and new_name != current_name:
            step_lists = self.config_manager.get_step_lists()
            if new_name in step_lists:
                QMessageBox.warning(self, "重命名失败", f"名称 '{new_name}' 已存在，请选择其他名称。")
                return

            if self.config_manager.rename_step_list(current_name, new_name):
                self.current_step_list_name = new_name
                self.refresh_step_list_selector()
                self.step_list_selector.setCurrentText(new_name)
                QMessageBox.information(self, "重命名成功", f"步骤列表已重命名为 '{new_name}'")
            else:
                QMessageBox.warning(self, "重命名失败", "重命名操作失败，请重试。")

    def delete_current_step_list(self):
        """删除当前步骤列表"""
        if not self.config_manager:
            return

        current_name = self.current_step_list_name
        if not current_name:
            return

        step_lists = self.config_manager.get_step_lists()
        if len(step_lists) <= 1:
            QMessageBox.warning(self, "删除失败", "至少需要保留一个步骤列表。")
            return

        reply = QMessageBox.question(
            self, "确认删除",
            f"确定要删除步骤列表 '{current_name}' 吗？\n\n此操作将永久删除该列表中的所有步骤。",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            if self.config_manager.delete_step_list(current_name):
                self.refresh_step_list_selector()
                QMessageBox.information(self, "删除成功", f"步骤列表 '{current_name}' 已删除。")
            else:
                QMessageBox.warning(self, "删除失败", "删除操作失败，请重试。")

    def set_config_manager(self, config_manager):
        """设置配置管理器"""
        self.config_manager = config_manager
        if config_manager:
            self.current_step_list_name = config_manager.get_current_step_list_name()
            self.refresh_step_list_selector()

    def save_current_steps(self):
        """保存当前步骤到配置"""
        if self.config_manager and self.current_step_list_name:
            current_steps = self.get_all_steps()
            return self.config_manager.save_step_list(self.current_step_list_name, current_steps)
        return True

    def _auto_save_current_list(self):
        """通知上层处理自动保存；组件不再隐式写入配置。"""
        return True
