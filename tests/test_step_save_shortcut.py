"""Ctrl+S 当前步骤保存和未保存切换提醒的离屏 Qt 验证。"""

import os
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QMessageBox

from core.global_hotkey_listener import GlobalHotkeyListener
from gui.main_window import MainWindow
from gui.step_item import StepItem
from gui.step_manager_core import StepManagerWidget
from gui.theme_manager import theme_manager


class StepSaveShortcutTests(unittest.TestCase):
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
            "pre_delay": pre_delay,
            "post_delay": 0.0,
            "description": description,
            "enabled": True,
        }

    def test_ctrl_s_commits_focused_spin_text_via_existing_apply_flow(self):
        manager = StepManagerWidget()
        item = StepItem(self.mouse_step("步骤一"))
        manager.step_list.addItem(item)
        manager.step_list.setCurrentItem(item)
        self.app.processEvents()

        spin = manager.step_detail_panel.mouse_control.pre_delay_spin
        spin.lineEdit().setFocus()
        spin.lineEdit().setText("1.75")
        manager.step_detail_panel.on_control_changed()

        changed = []
        manager.step_detail_panel.step_data_changed.connect(changed.append)
        self.assertTrue(manager.apply_current_step_changes())

        self.assertEqual(changed[-1]["pre_delay"], 1.75)
        self.assertEqual(item.step_data["pre_delay"], 1.75)
        self.assertFalse(manager.step_detail_panel.has_unsaved_changes())
        manager.deleteLater()

    def test_manual_apply_button_still_saves(self):
        manager = StepManagerWidget()
        item = StepItem(self.mouse_step("步骤一"))
        manager.step_list.addItem(item)
        manager.step_list.setCurrentItem(item)
        self.app.processEvents()

        manager.step_detail_panel.mouse_control.pre_delay_spin.setValue(0.8)
        manager.step_detail_panel.apply_btn.click()
        self.assertEqual(item.step_data["pre_delay"], 0.8)
        self.assertFalse(manager.step_detail_panel.has_unsaved_changes())
        manager.deleteLater()

    def test_save_choice_applies_current_changes(self):
        manager = StepManagerWidget()
        first = StepItem(self.mouse_step("步骤一"))
        manager.step_list.addItem(first)
        manager.step_list.setCurrentItem(first)
        self.app.processEvents()

        manager.step_detail_panel.mouse_control.pre_delay_spin.setValue(9.0)
        self.assertTrue(manager.step_detail_panel.has_unsaved_changes())

        with patch.object(manager, "_ask_unsaved_changes", return_value="save") as prompt:
            decision = manager.resolve_unsaved_changes_before_leaving()

        prompt.assert_called_once_with()
        self.assertEqual(decision, "save")
        self.assertEqual(first.step_data["pre_delay"], 9.0)
        self.assertFalse(manager.step_detail_panel.has_unsaved_changes())
        manager.deleteLater()

    def test_dont_save_choice_discards_without_saving(self):
        manager = StepManagerWidget()
        first = StepItem(self.mouse_step("步骤一"))
        manager.step_list.addItem(first)
        manager.step_list.setCurrentItem(first)
        self.app.processEvents()
        manager.step_detail_panel.mouse_control.pre_delay_spin.setValue(9.0)

        with (patch.object(manager, "_ask_unsaved_changes", return_value="dont_save") as prompt,
              patch.object(manager, "apply_current_step_changes", wraps=manager.apply_current_step_changes) as apply):
            decision = manager.resolve_unsaved_changes_before_leaving()

        prompt.assert_called_once_with()
        apply.assert_not_called()
        self.assertEqual(decision, "dont_save")
        self.assertEqual(first.step_data["pre_delay"], 0.0)
        self.assertEqual(manager.step_detail_panel.mouse_control.pre_delay_spin.value(), 0.0)
        self.assertFalse(manager.step_detail_panel.has_unsaved_changes())
        manager.deleteLater()

    def test_prompt_has_only_save_and_dont_save_buttons(self):
        manager = StepManagerWidget()
        item = StepItem(self.mouse_step("步骤一"))
        manager.step_list.addItem(item)
        manager.step_list.setCurrentItem(item)
        self.app.processEvents()
        message_box, save_button, dont_save_button = manager._create_unsaved_changes_dialog()
        self.assertEqual(
            {button.text() for button in message_box.buttons()}, {"保存", "不保存"}
        )
        self.assertEqual(save_button.text(), "保存")
        self.assertEqual(dont_save_button.text(), "不保存")
        message_box.deleteLater()
        manager.deleteLater()

    def test_main_window_ctrl_s_route_applies_then_keeps_original_save(self):
        status_bar = SimpleNamespace(showMessage=Mock())
        fake = SimpleNamespace(
            step_manager=SimpleNamespace(apply_current_step_changes=Mock(return_value=True)),
            save_config=Mock(),
            statusBar=lambda: status_bar,
        )

        MainWindow.save_project(fake)

        fake.step_manager.apply_current_step_changes.assert_called_once_with()
        fake.save_config.assert_called_once_with()
        status_bar.showMessage.assert_called_once_with("当前步骤修改和配置已保存", 3000)

    def test_real_ctrl_s_shortcut_commits_unfocused_spin_text(self):
        with (patch.object(MainWindow, "load_config"),
              patch.object(GlobalHotkeyListener, "start_listening"),
              patch.object(theme_manager, "apply_theme")):
            window = MainWindow()
        window.auto_save_action.setChecked(False)
        window.step_manager.config_manager = None
        window.save_config = Mock()
        item = StepItem(self.mouse_step("快捷键步骤"))
        window.step_manager.step_list.addItem(item)
        window.step_manager.step_list.setCurrentItem(item)
        window.show()
        self.app.processEvents()

        spin = window.step_manager.step_detail_panel.mouse_control.pre_delay_spin
        spin.lineEdit().setFocus()
        spin.lineEdit().selectAll()
        QTest.keyClicks(spin.lineEdit(), "2.25")
        QTest.keyClick(spin.lineEdit(), Qt.Key_S, Qt.ControlModifier)
        self.app.processEvents()

        self.assertEqual(window.save_action.shortcut().toString(), "Ctrl+S")
        self.assertEqual(item.step_data["pre_delay"], 2.25)
        window.save_config.assert_called_once_with()
        window.deleteLater()

    def test_click_outside_detail_prompts_and_dont_save_continues(self):
        with (patch.object(MainWindow, "load_config"),
              patch.object(GlobalHotkeyListener, "start_listening"),
              patch.object(theme_manager, "apply_theme")):
            window = MainWindow()
        window.auto_save_action.setChecked(False)
        window.step_manager.config_manager = None
        item = StepItem(self.mouse_step("点击外部步骤"))
        window.step_manager.step_list.addItem(item)
        window.step_manager.step_list.setCurrentItem(item)
        window.show()
        self.app.processEvents()
        panel = window.step_manager.step_detail_panel
        panel.mouse_control.pre_delay_spin.setValue(7.0)

        with patch.object(
            window.step_manager, "_ask_unsaved_changes", return_value="dont_save"
        ) as prompt:
            QTest.mouseClick(window.control_panel.execution_status_label, Qt.LeftButton)
            self.app.processEvents()

        prompt.assert_called_once_with()
        self.assertEqual(item.step_data["pre_delay"], 0.0)
        self.assertFalse(panel.has_unsaved_changes())
        window.deleteLater()

    def test_click_inside_detail_does_not_prompt(self):
        with (patch.object(MainWindow, "load_config"),
              patch.object(GlobalHotkeyListener, "start_listening"),
              patch.object(theme_manager, "apply_theme")):
            window = MainWindow()
        window.auto_save_action.setChecked(False)
        window.step_manager.config_manager = None
        item = StepItem(self.mouse_step("详情内点击"))
        window.step_manager.step_list.addItem(item)
        window.step_manager.step_list.setCurrentItem(item)
        window.show()
        self.app.processEvents()
        panel = window.step_manager.step_detail_panel
        panel.mouse_control.pre_delay_spin.setValue(7.0)

        with patch.object(
            window.step_manager, "_ask_unsaved_changes", return_value="dont_save"
        ) as prompt:
            QTest.mouseClick(panel.title_label, Qt.LeftButton)
            self.app.processEvents()

        prompt.assert_not_called()
        self.assertTrue(panel.has_unsaved_changes())
        window.deleteLater()

    def test_click_outside_without_changes_does_not_prompt(self):
        with (patch.object(MainWindow, "load_config"),
              patch.object(GlobalHotkeyListener, "start_listening"),
              patch.object(theme_manager, "apply_theme")):
            window = MainWindow()
        window.auto_save_action.setChecked(False)
        window.step_manager.config_manager = None
        item = StepItem(self.mouse_step("无修改步骤"))
        window.step_manager.step_list.addItem(item)
        window.step_manager.step_list.setCurrentItem(item)
        window.show()
        self.app.processEvents()

        with patch.object(
            window.step_manager, "_ask_unsaved_changes", return_value="dont_save"
        ) as prompt:
            QTest.mouseClick(window.control_panel.execution_status_label, Qt.LeftButton)
            self.app.processEvents()

        prompt.assert_not_called()
        window.deleteLater()


if __name__ == "__main__":
    unittest.main()
