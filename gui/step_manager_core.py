"""步骤管理面板核心。"""

from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QListWidget, QPushButton, QLabel, QMenu, QAction, QSplitter, QAbstractItemView, QComboBox, QToolButton, QShortcut, QMessageBox, QDialog, QFrame
from copy import deepcopy

from PyQt5.QtCore import QItemSelectionModel, Qt, pyqtSignal
from PyQt5.QtGui import QKeySequence

from gui.step_item import StepItem
from gui.step_editor import StepEditorDialog
from gui.step_detail_panel import StepDetailPanel
from gui.button_styles import apply_button_style, apply_icon_button_style
from gui.step_manager_styles import StepManagerStylesMixin
from gui.step_manager_lists import StepManagerListsMixin
from gui.step_undo import StepSnapshotCommand


class StepManagerWidget(StepManagerStylesMixin, StepManagerListsMixin, QWidget):
    """步骤管理组件。"""

    step_selected = pyqtSignal(dict)
    step_modified = pyqtSignal()
    step_list_changed = pyqtSignal(str)
    _clipboard_steps = []

    def __init__(self, config_manager=None, parent=None):
        super().__init__(parent)
        self.config_manager = config_manager
        self.current_step_index = -1
        self.current_step_list_name = "我的步骤1"
        self.user_adjusted_splitter = False
        self.multi_select_mode = False
        self.selected_indices = set()
        self._steps_have_been_modified = False
        from PyQt5.QtWidgets import QUndoStack
        self.undo_stack = QUndoStack(self)
        self.undo_stack.setUndoLimit(100)
        self._restoring_snapshot = False
        self._drag_snapshot = None
        self._suspend_config_writes = False
        self._highlighted_step_row = -1
        self.init_ui()
        self.connect_theme_signals()
        self.setup_shortcuts()
        self.step_modified.connect(self._on_steps_modified)

    def _on_steps_modified(self):
        self._steps_have_been_modified = True

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(10)
        self.step_splitter = QSplitter(Qt.Horizontal)
        self.step_splitter.setHandleWidth(8)
        layout.addWidget(self.step_splitter)
        self.create_step_list(self.step_splitter)
        self.create_step_details(self.step_splitter)
        self.step_splitter.setSizes([500, 760])
        self.step_splitter.splitterMoved.connect(self.on_step_splitter_moved)

    def create_step_list(self, parent):
        list_widget = QFrame()
        list_widget.setObjectName("SubtleCard")
        list_layout = QVBoxLayout(list_widget)
        list_layout.setContentsMargins(12, 12, 12, 12)
        list_layout.setSpacing(10)

        toolbar = QFrame()
        toolbar.setObjectName("ToolbarCard")
        toolbar_layout = QHBoxLayout(toolbar)
        toolbar_layout.setContentsMargins(12, 10, 12, 10)
        toolbar_layout.setSpacing(8)
        toolbar_label = QLabel("步骤列表")
        toolbar_label.setProperty("role", "sectionMeta")
        self.step_list_selector = QComboBox()
        self.step_list_selector.setMinimumWidth(180)
        self.step_list_selector_widget = self.step_list_selector
        self.step_list_selector.currentTextChanged.connect(self.on_step_list_changed)
        self.new_list_btn = QToolButton(); self.new_list_btn.setText("+"); apply_icon_button_style(self.new_list_btn, 'add'); self.new_list_btn.clicked.connect(self.create_new_step_list)
        self.rename_list_btn = QToolButton(); self.rename_list_btn.setText("重"); apply_icon_button_style(self.rename_list_btn, 'default'); self.rename_list_btn.clicked.connect(self.rename_current_step_list)
        self.delete_list_btn = QToolButton(); self.delete_list_btn.setText("删"); apply_icon_button_style(self.delete_list_btn, 'delete'); self.delete_list_btn.clicked.connect(self.delete_current_step_list)
        toolbar_layout.addWidget(toolbar_label)
        toolbar_layout.addWidget(self.step_list_selector)
        toolbar_layout.addWidget(self.new_list_btn)
        toolbar_layout.addWidget(self.rename_list_btn)
        toolbar_layout.addWidget(self.delete_list_btn)
        toolbar_layout.addStretch()
        list_layout.addWidget(toolbar)

        header_layout = QHBoxLayout()
        self.title_label = QLabel("当前步骤")
        self.title_label_widget = self.title_label
        self.count_label = QLabel("0 个步骤")
        self.count_label_widget = self.count_label
        header_layout.addWidget(self.title_label)
        header_layout.addStretch()
        header_layout.addWidget(self.count_label)
        list_layout.addLayout(header_layout)

        self.step_list = QListWidget()
        self.step_list.setDragDropMode(QAbstractItemView.InternalMove)
        self.step_list.setDefaultDropAction(Qt.MoveAction)
        self.step_list.setWordWrap(True)
        self.step_list.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.step_list_widget = self.step_list
        self.step_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.step_list.customContextMenuRequested.connect(self.show_context_menu)
        self.step_list.currentItemChanged.connect(self.on_step_selected)
        self.step_list.itemChanged.connect(self.on_step_modified)
        self.step_list.itemSelectionChanged.connect(self.update_button_states)
        self.step_list.model().rowsMoved.connect(self.on_rows_moved)
        self.step_list.model().rowsAboutToBeMoved.connect(self.on_rows_about_to_move)
        list_layout.addWidget(self.step_list)

        primary_actions = QHBoxLayout(); primary_actions.setSpacing(8)
        self.add_step_btn = QPushButton("新增步骤"); apply_button_style(self.add_step_btn, 'add', 'normal')
        self.edit_btn = QPushButton("编辑"); apply_button_style(self.edit_btn, 'default', 'normal')
        self.batch_edit_btn = QPushButton("批量编辑"); apply_button_style(self.batch_edit_btn, 'default', 'normal')
        primary_actions.addWidget(self.add_step_btn)
        primary_actions.addWidget(self.edit_btn)
        primary_actions.addWidget(self.batch_edit_btn)
        list_layout.addLayout(primary_actions)

        secondary_actions = QHBoxLayout(); secondary_actions.setSpacing(8)
        self.move_up_btn = QPushButton("上移"); apply_button_style(self.move_up_btn, 'move', 'normal')
        self.move_down_btn = QPushButton("下移"); apply_button_style(self.move_down_btn, 'move', 'normal')
        self.copy_btn = QPushButton("复制选中"); apply_button_style(self.copy_btn, 'copy', 'normal')
        self.paste_btn = QPushButton("粘贴"); apply_button_style(self.paste_btn, 'paste', 'normal')
        self.duplicate_btn = QPushButton("复制一份"); apply_button_style(self.duplicate_btn, 'duplicate', 'normal')
        secondary_actions.addWidget(self.move_up_btn)
        secondary_actions.addWidget(self.move_down_btn)
        secondary_actions.addWidget(self.copy_btn)
        secondary_actions.addWidget(self.paste_btn)
        secondary_actions.addWidget(self.duplicate_btn)
        list_layout.addLayout(secondary_actions)

        danger_actions = QHBoxLayout(); danger_actions.setSpacing(8); danger_actions.addStretch()
        self.delete_btn = QPushButton("删除"); apply_button_style(self.delete_btn, 'delete', 'normal')
        self.clear_btn = QPushButton("清空"); apply_button_style(self.clear_btn, 'clear', 'normal')
        danger_actions.addWidget(self.delete_btn)
        danger_actions.addWidget(self.clear_btn)
        list_layout.addLayout(danger_actions)

        self.add_step_btn.clicked.connect(self.add_new_step)
        self.move_up_btn.clicked.connect(self.move_step_up)
        self.move_down_btn.clicked.connect(self.move_step_down)
        self.edit_btn.clicked.connect(self.edit_step)
        self.delete_btn.clicked.connect(self.delete_step)
        self.clear_btn.clicked.connect(self.clear_steps)
        self.duplicate_btn.clicked.connect(self.duplicate_step)
        self.copy_btn.clicked.connect(self.copy_selected_steps)
        self.paste_btn.clicked.connect(self.paste_steps)
        self.batch_edit_btn.clicked.connect(self.batch_edit_steps)
        parent.addWidget(list_widget)
        self.update_button_states()

    def create_step_details(self, parent):
        self.step_detail_panel = StepDetailPanel()
        self.step_detail_panel.step_data_changed.connect(self.on_step_data_changed)
        parent.addWidget(self.step_detail_panel)

    def show_context_menu(self, position):
        item = self.step_list.itemAt(position)
        selected_items = self.step_list.selectedItems()
        menu = QMenu(self)
        try:
            add_action = QAction("新增步骤", menu)
            add_action.triggered.connect(self.add_new_step)
            menu.addAction(add_action)
            if self._clipboard_steps:
                paste_action = QAction(f"粘贴 ({len(self._clipboard_steps)} 个步骤)", menu)
                paste_action.triggered.connect(self.paste_steps)
                menu.addAction(paste_action)
            if item:
                menu.addSeparator()
                insert_action = QAction("在此处插入步骤", menu)
                insert_action.triggered.connect(lambda: self.insert_new_step_at_current())
                menu.addAction(insert_action)
                edit_action = QAction("编辑", menu)
                edit_action.triggered.connect(self.edit_step)
                menu.addAction(edit_action)
                menu.addSeparator()
                if len(selected_items) > 1:
                    enabled_count = sum(1 for item in selected_items if isinstance(item, StepItem) and item.step_data.get("enabled", True))
                    disabled_count = len(selected_items) - enabled_count
                    if disabled_count > 0:
                        menu.addAction(f"启用选中的步骤 ({disabled_count}个已禁用)", lambda: self.toggle_steps_enabled(True))
                    if enabled_count > 0:
                        menu.addAction(f"禁用选中的步骤 ({enabled_count}个已启用)", lambda: self.toggle_steps_enabled(False))
                else:
                    current_item = self.step_list.currentItem()
                    if isinstance(current_item, StepItem):
                        is_enabled = current_item.step_data.get("enabled", True)
                        label = "禁用此步骤" if is_enabled else "启用此步骤"
                        menu.addAction(label, lambda: self.toggle_step_enabled(current_item, not is_enabled))
                menu.addSeparator()
                if len(selected_items) > 1:
                    menu.addAction(f"复制选中的 {len(selected_items)} 个步骤", self.copy_selected_steps)
                else:
                    menu.addAction("复制一份", self.duplicate_step)
                    menu.addAction("复制到剪贴板", self.copy_selected_steps)
                menu.addSeparator()
                move_up_action = QAction("上移", menu)
                move_up_action.triggered.connect(self.move_step_up)
                move_up_action.setEnabled(self.step_list.currentRow() > 0 and len(selected_items) == 1)
                menu.addAction(move_up_action)
                move_down_action = QAction("下移", menu)
                move_down_action.triggered.connect(self.move_step_down)
                move_down_action.setEnabled(self.step_list.currentRow() < self.step_list.count() - 1 and len(selected_items) == 1)
                menu.addAction(move_down_action)
                menu.addSeparator()
                if len(selected_items) > 1:
                    menu.addAction(f"删除选中的 {len(selected_items)} 个步骤", self.delete_selected_steps)
                else:
                    menu.addAction("删除", self.delete_step)
            menu.exec_(self.step_list.mapToGlobal(position))
        finally:
            menu.close()
            menu.deleteLater()

    def add_step(self, step_data):
        before = self.get_all_steps()
        item = StepItem(step_data)
        self.step_list.addItem(item)
        item.set_background_color_by_type(step_data.get("type", "unknown"), step_data.get("enabled", True))
        self.update_count_label()
        self.update_all_step_displays()
        self.step_list.setCurrentItem(item, QItemSelectionModel.ClearAndSelect)
        self.update_button_states()
        self._record_step_change(before)

    def insert_step(self, index, step_data):
        before = self.get_all_steps()
        item = StepItem(step_data)
        self.step_list.insertItem(index, item)
        item.set_background_color_by_type(step_data.get("type", "unknown"), step_data.get("enabled", True))
        self.update_count_label(); self.update_all_step_displays(); self.update_button_states(); self._record_step_change(before)

    def remove_step(self, index):
        if 0 <= index < self.step_list.count():
            before = self.get_all_steps()
            self.step_list.takeItem(index)
            self.update_count_label(); self.update_all_step_displays(); self.update_button_states(); self._record_step_change(before)

    def move_step_up(self):
        current_row = self.step_list.currentRow()
        if current_row > 0:
            before = self.get_all_steps()
            item = self.step_list.takeItem(current_row)
            self.step_list.insertItem(current_row - 1, item)
            self.step_list.setCurrentRow(current_row - 1, QItemSelectionModel.ClearAndSelect)
            self.update_all_step_displays(); self.update_button_states(); self._record_step_change(before)

    def move_step_down(self):
        current_row = self.step_list.currentRow()
        if current_row < self.step_list.count() - 1:
            before = self.get_all_steps()
            item = self.step_list.takeItem(current_row)
            self.step_list.insertItem(current_row + 1, item)
            self.step_list.setCurrentRow(current_row + 1, QItemSelectionModel.ClearAndSelect)
            self.update_all_step_displays(); self.update_button_states(); self._record_step_change(before)

    def add_new_step(self):
        step_data = self._create_default_mouse_step()
        current_row = self.step_list.currentRow()
        if current_row >= 0:
            self.insert_step(current_row + 1, step_data)
            self.step_list.setCurrentRow(current_row + 1, QItemSelectionModel.ClearAndSelect)
            self.update_button_states()
        else:
            self.add_step(step_data)

    def insert_new_step_at_current(self):
        self.add_new_step()

    def _create_default_mouse_step(self):
        step_count = self.step_list.count() + 1
        return {"type": "mouse", "action": "左键单击", "click_count": 1, "scroll_distance": 0, "relative_move": False, "smooth_move": False, "move_speed": 0.0, "hold_duration": 0.0, "modifiers": [], "pre_delay": 1.0, "post_delay": 1.0, "description": f"鼠标左键单击 {step_count}", "x": 0, "y": 0, "relative_mode": "绝对坐标", "offset_x": 0, "offset_y": 0, "enabled": True, "increment_config": {"enabled": False, "mouse": {"x_offset": 0, "y_offset": 0}, "keyboard": {}, "text": {"enabled": False, "type": "number", "step": 1, "range_min": 0, "range_max": 100}}}

    def edit_step(self):
        current_item = self.step_list.currentItem()
        if not isinstance(current_item, StepItem):
            return
        dialog = StepEditorDialog(current_item.get_step_data(), parent=self)
        try:
            if dialog.exec_() == QDialog.Accepted:
                before = self.get_all_steps()
                current_item.set_step_data(dialog.get_step_data())
                self._record_step_change(before); self.on_step_selected(current_item, None)
        finally:
            dialog.deleteLater()

    def duplicate_step(self):
        current_item = self.step_list.currentItem()
        if not isinstance(current_item, StepItem):
            return
        step_data = deepcopy(current_item.get_step_data()); step_data["description"] = f"{step_data['description']} (副本)"
        target_row = self.step_list.currentRow() + 1
        self.insert_step(target_row, step_data)
        self.step_list.setCurrentRow(target_row, QItemSelectionModel.ClearAndSelect)
        self.update_button_states()

    def delete_step(self):
        current_row = self.step_list.currentRow()
        if current_row >= 0 and QMessageBox.question(self, "确认删除", "确定要删除选中的步骤吗？", QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes:
            self.remove_step(current_row)

    def clear_steps(self):
        if self.step_list.count() == 0:
            return
        if QMessageBox.question(self, "确认清空", "确定要清空所有步骤吗？", QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes:
            before = self.get_all_steps()
            self.step_list.clear(); self.update_count_label(); self.update_button_states(); self.step_detail_panel.show_empty_state(); self._record_step_change(before)

    def batch_edit_steps(self):
        if self.step_list.count() == 0:
            QMessageBox.information(self, "批量编辑", "当前没有可编辑的步骤。")
            return
        selected = [item for item in self.step_list.selectedItems() if isinstance(item, StepItem)]
        if len(selected) > 1:
            targets, scope_text = selected, "选中步骤"
        else:
            targets = [self.step_list.item(i) for i in range(self.step_list.count()) if isinstance(self.step_list.item(i), StepItem)]
            scope_text = "步骤"

        from gui.batch_edit_dialog import BatchEditDialog
        dialog = BatchEditDialog(len(targets), scope_text=scope_text, parent=self)
        try:
            if dialog.exec_() != QDialog.Accepted:
                return
            patch = dialog.get_patch()
        finally:
            dialog.deleteLater()
        if not patch:
            return
        self.apply_batch_patch(targets, patch)

    def apply_batch_patch(self, target_items, patch):
        """对指定步骤批量应用字段更新并记入单条撤销命令。"""
        if not target_items or not patch:
            return False
        before = self.get_all_steps()
        for item in target_items:
            if isinstance(item, StepItem):
                for key, value in patch.items():
                    item.step_data[key] = value
                item.update_display()
        self._record_step_change(before)
        current_item = self.step_list.currentItem()
        if isinstance(current_item, StepItem):
            self.step_detail_panel.show_step_details(current_item.get_step_data())
        return True

    def on_step_selected(self, current, previous):
        if isinstance(current, StepItem):
            self.current_step_index = self.step_list.row(current)
            step_data = current.get_step_data()
            self.step_detail_panel.show_step_details(step_data)
            self.step_selected.emit(step_data)
        else:
            self.current_step_index = -1
            self.step_detail_panel.show_empty_state()
        self.update_button_states()

    def on_step_modified(self, item):
        self.step_modified.emit()

    def on_rows_moved(self, parent, start, end, destination, row):
        before = self._drag_snapshot or self.get_all_steps()
        self._drag_snapshot = None
        self.update_all_step_displays(); self._record_step_change(before)

    def on_rows_about_to_move(self, parent, start, end, destination, row):
        self._drag_snapshot = self.get_all_steps()

    def on_step_data_changed(self, new_step_data):
        current_item = self.step_list.currentItem()
        if isinstance(current_item, StepItem):
            before = self.get_all_steps()
            current_item.set_step_data(new_step_data)
            self._record_step_change(before)

    def apply_current_step_changes(self):
        """保存当前详情修改；实际字段收集仍由原 apply_changes 负责。"""
        return self.step_detail_panel.apply_changes_from_shortcut()

    def discard_current_step_changes(self):
        """丢弃详情中的未保存编辑，恢复当前步骤已保存的数据。"""
        current_item = self.step_list.currentItem()
        if isinstance(current_item, StepItem):
            self.step_detail_panel.show_step_details(current_item.get_step_data())
        else:
            self.step_detail_panel.show_empty_state()

    def _create_unsaved_changes_dialog(self):
        """构造且仅构造“保存 / 不保存”两个选项的提醒。"""
        current_item = self.step_list.currentItem()
        description = (
            current_item.step_data.get("description", "当前步骤")
            if isinstance(current_item, StepItem)
            else "当前步骤"
        )
        message_box = QMessageBox(self)
        message_box.setIcon(QMessageBox.Warning)
        message_box.setWindowTitle("未保存修改")
        message_box.setText(f"“{description}”有未保存的修改。")
        message_box.setInformativeText("保存当前修改，还是不保存并继续本次操作？")
        save_button = message_box.addButton("保存", QMessageBox.AcceptRole)
        dont_save_button = message_box.addButton("不保存", QMessageBox.DestructiveRole)
        message_box.setDefaultButton(dont_save_button)
        message_box.setEscapeButton(dont_save_button)
        message_box.setWindowFlag(Qt.WindowCloseButtonHint, False)
        return message_box, save_button, dont_save_button

    def _ask_unsaved_changes(self):
        """显示提醒并返回用户选择。"""
        message_box, save_button, _ = self._create_unsaved_changes_dialog()
        self._active_unsaved_dialog = message_box
        try:
            message_box.exec_()
            return "save" if message_box.clickedButton() is save_button else "dont_save"
        finally:
            self._active_unsaved_dialog = None
            message_box.deleteLater()

    def resolve_unsaved_changes_before_leaving(self):
        """按用户选择保存或丢弃，但不阻止之后的原始点击。"""
        if not self.step_detail_panel.has_unsaved_changes():
            return None
        decision = self._ask_unsaved_changes()
        if decision == "save":
            self.apply_current_step_changes()
        else:
            self.discard_current_step_changes()
        return decision

    def update_count_label(self):
        self.count_label.setText(f"{self.step_list.count()} 个步骤")

    def update_all_step_displays(self):
        for i in range(self.step_list.count()):
            item = self.step_list.item(i)
            if isinstance(item, StepItem):
                item.update_display()
                item.set_background_color_by_type(item.step_data.get("type", "unknown"), item.step_data.get("enabled", True))

    def update_button_states(self):
        has_items = self.step_list.count() > 0
        has_selection = self.step_list.currentItem() is not None
        selected_items = self.step_list.selectedItems()
        has_multiple = len(selected_items) > 1
        current_row = self.step_list.currentRow()
        self.edit_btn.setEnabled(has_selection and not has_multiple)
        self.delete_btn.setEnabled(has_selection)
        self.duplicate_btn.setEnabled(has_selection and not has_multiple)
        self.clear_btn.setEnabled(has_items)
        self.move_up_btn.setEnabled(has_selection and not has_multiple and current_row > 0)
        self.move_down_btn.setEnabled(has_selection and not has_multiple and current_row < self.step_list.count() - 1)
        self.copy_btn.setEnabled(has_selection)
        self.paste_btn.setEnabled(len(self._clipboard_steps) > 0)
        self.batch_edit_btn.setEnabled(has_items)

    def get_all_steps(self):
        steps = []
        for i in range(self.step_list.count()):
            item = self.step_list.item(i)
            if isinstance(item, StepItem):
                steps.append(deepcopy(item.get_step_data()))
        return steps

    def load_steps(self, steps):
        """载入步骤；批量填充期间屏蔽 itemChanged，避免误触发自动保存。"""
        self.step_list.blockSignals(True)
        try:
            self.step_list.clear()
            for step_data in steps:
                item = StepItem(step_data)
                self.step_list.addItem(item)
                item.set_background_color_by_type(step_data.get("type", "unknown"), step_data.get("enabled", True))
        finally:
            self.step_list.blockSignals(False)
        self._steps_have_been_modified = False
        self.update_count_label(); self.update_all_step_displays(); self.update_button_states()

    def _restore_steps_snapshot(self, steps):
        self._restoring_snapshot = True
        try:
            self.load_steps(deepcopy(steps))
            if self.step_list.count() > 0:
                self.step_list.setCurrentRow(self.step_list.count() - 1, QItemSelectionModel.ClearAndSelect)
            self._steps_have_been_modified = True
            self.step_modified.emit()
        finally:
            self._restoring_snapshot = False

    def _record_step_change(self, before):
        after = self.get_all_steps()
        if self._restoring_snapshot or before == after:
            if before != after:
                self.step_modified.emit()
            return
        self.undo_stack.push(StepSnapshotCommand(self, before, after))

    def undo(self):
        if self.undo_stack.canUndo():
            self.undo_stack.undo()

    def redo(self):
        if self.undo_stack.canRedo():
            self.undo_stack.redo()

    def reset_undo_history(self):
        self.undo_stack.clear()
        self._steps_have_been_modified = False

    def on_step_splitter_moved(self, pos, index):
        self.user_adjusted_splitter = True

    def update_splitter_proportions(self):
        if not hasattr(self, 'step_splitter'):
            return
        total_width = self.step_splitter.width()
        if total_width <= 0:
            return
        if not self.user_adjusted_splitter:
            list_width = total_width * 38 // 100
            self.step_splitter.setSizes([list_width, total_width - list_width])

    def copy_selected_steps(self):
        selected_items = self.step_list.selectedItems()
        if not selected_items:
            QMessageBox.information(self, "提示", "请先选择要复制的步骤")
            return
        StepManagerWidget._clipboard_steps = [deepcopy(item.get_step_data()) for item in selected_items if isinstance(item, StepItem)]
        self.update_button_states()
        if self.statusBar():
            self.statusBar().showMessage(f"已复制 {len(self._clipboard_steps)} 个步骤到剪贴板")

    def paste_steps(self):
        if not self._clipboard_steps:
            QMessageBox.information(self, "提示", "剪贴板中没有步骤数据")
            return
        insert_position = self.step_list.count() if self.step_list.currentRow() < 0 else self.step_list.currentRow() + 1
        for i, step_data in enumerate(self._clipboard_steps):
            new_step_data = deepcopy(step_data)
            original = new_step_data.get("description", "步骤")
            if not original.endswith("(副本)"):
                new_step_data["description"] = f"{original} (副本)"
            self.insert_step(insert_position + i, new_step_data)
        self.step_list.setCurrentRow(
            insert_position + len(self._clipboard_steps) - 1,
            QItemSelectionModel.ClearAndSelect,
        )
        self.update_button_states()
        if self.statusBar():
            self.statusBar().showMessage(f"已粘贴 {len(self._clipboard_steps)} 个步骤")

    def delete_selected_steps(self):
        selected_items = self.step_list.selectedItems()
        if not selected_items:
            return
        if QMessageBox.question(self, "确认删除", f"确定要删除选中的 {len(selected_items)} 个步骤吗？", QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes:
            rows = sorted((self.step_list.row(item) for item in selected_items), reverse=True)
            for row in rows:
                self.remove_step(row)

    def statusBar(self):
        parent = self.parent()
        while parent:
            if hasattr(parent, 'statusBar'):
                return parent.statusBar()
            parent = parent.parent()
        return None

    def setup_shortcuts(self):
        QShortcut(QKeySequence("Ctrl+C"), self).activated.connect(self.copy_selected_steps)
        QShortcut(QKeySequence("Ctrl+V"), self).activated.connect(self.paste_steps)
        QShortcut(QKeySequence("Delete"), self).activated.connect(self.delete_selected_or_current_step)
        QShortcut(QKeySequence("Ctrl+D"), self).activated.connect(self.duplicate_step)
        QShortcut(QKeySequence("Ctrl+A"), self).activated.connect(self.select_all_steps)

    def delete_selected_or_current_step(self):
        self.delete_selected_steps() if len(self.step_list.selectedItems()) > 1 else self.delete_step()

    def select_all_steps(self):
        self.step_list.selectAll()

    def highlight_executing_step(self, step_index):
        if self._highlighted_step_row == step_index and 0 <= step_index < self.step_list.count():
            cur_item = self.step_list.item(step_index)
            if isinstance(cur_item, StepItem) and getattr(cur_item, "is_executing", False):
                return
        if 0 <= self._highlighted_step_row < self.step_list.count():
            prev_item = self.step_list.item(self._highlighted_step_row)
            if isinstance(prev_item, StepItem):
                prev_item.set_execution_highlight(False)
        self._highlighted_step_row = -1
        if 0 <= step_index < self.step_list.count():
            item = self.step_list.item(step_index)
            if isinstance(item, StepItem):
                item.set_execution_highlight(True)
                self._highlighted_step_row = step_index

    def clear_execution_highlight(self):
        if 0 <= self._highlighted_step_row < self.step_list.count():
            prev_item = self.step_list.item(self._highlighted_step_row)
            if isinstance(prev_item, StepItem):
                prev_item.set_execution_highlight(False)
        self._highlighted_step_row = -1
        for i in range(self.step_list.count()):
            item = self.step_list.item(i)
            if isinstance(item, StepItem) and getattr(item, "is_executing", False):
                item.set_execution_highlight(False)

    def refresh_all_step_colors(self):
        for i in range(self.step_list.count()):
            item = self.step_list.item(i)
            if isinstance(item, StepItem):
                item.set_background_color_by_type(item.step_data.get("type", "unknown"), item.step_data.get("enabled", True))

    def toggle_step_enabled(self, step_item, enabled):
        if not isinstance(step_item, StepItem):
            return
        before = self.get_all_steps()
        step_item.step_data["enabled"] = enabled
        step_item.update_display(); self._record_step_change(before)

    def toggle_steps_enabled(self, enabled):
        for item in self.step_list.selectedItems():
            if isinstance(item, StepItem):
                self.toggle_step_enabled(item, enabled)
