"""保存当前步骤时保持选中行的回归测试。"""

import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import unittest

from PyQt5.QtWidgets import QApplication

from gui.step_item import StepItem
from gui.step_manager_core import StepManagerWidget


class StepSelectionSaveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    @staticmethod
    def mouse_step(description, pre_delay=0.0):
        return {
            "type": "mouse",
            "action": "左键单击",
            "x": 10,
            "y": 20,
            "click_count": 1,
            "scroll_distance": 0,
            "relative_move": False,
            "smooth_move": False,
            "move_speed": 0.0,
            "hold_duration": 0.0,
            "pre_delay": pre_delay,
            "post_delay": 0.0,
            "description": description,
            "enabled": True,
        }

    def make_manager(self):
        manager = StepManagerWidget(config_manager=None)
        manager.step_list.addItem(StepItem(self.mouse_step("第一步")))
        manager.step_list.addItem(StepItem(self.mouse_step("第二步")))
        manager.step_list.setCurrentRow(0)
        self.app.processEvents()
        return manager

    def test_apply_current_step_keeps_selected_row(self):
        manager = self.make_manager()
        try:
            manager.step_detail_panel.mouse_control.pre_delay_spin.setValue(2.5)
            manager.step_detail_panel.apply_changes()
            self.app.processEvents()

            self.assertEqual(manager.step_list.currentRow(), 0)
            self.assertEqual(manager.get_all_steps()[0]["pre_delay"], 2.5)
            self.assertEqual(manager.get_all_steps()[1]["description"], "第二步")
        finally:
            manager.deleteLater()

    def test_direct_step_update_keeps_selected_row_and_user_redo_still_works(self):
        manager = self.make_manager()
        try:
            updated = self.mouse_step("第一步已改", pre_delay=1.25)
            manager.on_step_data_changed(updated)
            self.assertEqual(manager.step_list.currentRow(), 0)
            self.assertEqual(manager.get_all_steps()[0]["description"], "第一步已改")

            manager.undo()
            self.assertEqual(manager.get_all_steps()[0]["description"], "第一步")
            manager.redo()
            self.assertEqual(manager.get_all_steps()[0]["description"], "第一步已改")
        finally:
            manager.deleteLater()


if __name__ == "__main__":
    unittest.main()
