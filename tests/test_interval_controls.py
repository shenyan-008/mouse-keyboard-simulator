"""真实 Qt 控件的离屏测试，不启动主窗口、不自动保存配置。"""

import json
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication
from gui.keyboard_control import KeyboardControlWidget
from gui.text_control import TextControlWidget
from gui.step_detail_panel import StepDetailPanel
from gui.step_item import StepItem


class IntervalControlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def cases(self):
        return (
            (KeyboardControlWidget, "key_interval", dict(type="keyboard", subtype="sequence",
                                                        keys=["a", "b"], action_mode="顺序按下")),
            (TextControlWidget, "text_interval", dict(type="text", text="ab", simulate_typing=True)),
        )

    def test_defaults_mode_switch_and_json_roundtrip(self):
        for widget_type, field, base in self.cases():
            with self.subTest(field=field):
                widget = widget_type()
                widget.set_step_data(dict(base, **{field: 0.3}))
                interval = getattr(widget, field + "_control")
                self.assertEqual(interval.mode_combo.currentData(), "fixed")
                self.assertEqual(getattr(widget, field + "_spin").value(), 0.3)
                self.assertTrue(interval.range_widget.isHidden())
                interval.mode_combo.setCurrentIndex(1)
                interval.min_spin.setValue(0.5)
                interval.max_spin.setValue(2)
                self.assertTrue(interval.fixed_spin.isHidden())
                self.assertFalse(interval.range_widget.isHidden())
                data = json.loads(json.dumps(widget.get_step_data(), ensure_ascii=False))
                self.assertEqual(data[field + "_mode"], "random")
                self.assertEqual((data[field + "_min"], data[field + "_max"]), (0.5, 2))
                restored = widget_type()
                restored.set_step_data(data)
                self.assertEqual(restored.get_step_data(), data)
                restored.set_step_data(dict(base, **{field: 0.7}))
                reset = restored.get_step_data()
                self.assertEqual(reset[field + "_mode"], "fixed")
                self.assertEqual(reset[field], 0.7)
                widget.deleteLater()
                restored.deleteLater()

    def test_bounds_remain_visible_and_ordered(self):
        for widget_type, field, _ in self.cases():
            widget = widget_type()
            interval = getattr(widget, field + "_control")
            interval.min_spin.setValue(3)
            self.assertEqual(interval.max_spin.value(), 3)
            interval.max_spin.setValue(0.4)
            self.assertEqual(interval.min_spin.value(), 0.4)
            interval.min_spin.setValue(0)
            self.assertEqual(interval.min_spin.value(), 0)
            interval.max_spin.setValue(12.5)
            self.assertEqual(interval.max_spin.value(), 12.5)
            widget.deleteLater()

    def test_detail_panel_marks_all_new_fields_and_applies_them(self):
        for _, field, base in self.cases():
            panel = StepDetailPanel()
            data = dict(base, **{field: 0.1, field + "_mode": "random",
                               field + "_min": 0.5, field + "_max": 2.0})
            panel.show_step_details(data)
            self.assertFalse(panel.apply_btn.isEnabled())
            control = panel.keyboard_control if field == "key_interval" else panel.text_control
            interval = getattr(control, field + "_control")
            received = []
            panel.step_data_changed.connect(received.append)
            for change in (
                lambda: interval.min_spin.setValue(0.6),
                lambda: interval.max_spin.setValue(1.9),
                lambda: interval.mode_combo.setCurrentIndex(0),
                lambda: interval.mode_combo.setCurrentIndex(1),
            ):
                change()
                self.assertTrue(panel.apply_btn.isEnabled())
                panel.apply_changes()
                self.assertFalse(panel.apply_btn.isEnabled())
            self.assertEqual(received[-1][field + "_mode"], "random")
            self.assertEqual(received[-1][field + "_min"], 0.6)
            self.assertEqual(received[-1][field + "_max"], 1.9)
            panel.show_step_details(dict(base, **{field: 0.3}))
            self.assertFalse(panel.apply_btn.isEnabled())
            self.assertEqual(interval.mode_combo.currentData(), "fixed")
            self.assertFalse(interval.fixed_spin.isHidden())
            panel.deleteLater()

    def test_text_interval_enabled_state_follows_typing_even_during_load(self):
        panel = StepDetailPanel()
        for enabled in (False, True, False):
            panel.show_step_details(dict(type="text", text="abc", simulate_typing=enabled,
                                         text_interval_mode="random", text_interval_min=0.5, text_interval_max=2))
            self.assertEqual(panel.text_control.text_interval_control.isEnabled(), enabled)
            self.assertFalse(panel.apply_btn.isEnabled())
        panel.text_control.simulate_typing_check.setChecked(True)
        self.assertTrue(panel.text_control.text_interval_control.isEnabled())
        panel.deleteLater()

    def test_empty_keyboard_keeps_random_settings(self):
        widget = KeyboardControlWidget()
        widget.key_interval_spin.setValue(0.7)
        interval = widget.key_interval_control
        interval.mode_combo.setCurrentIndex(1)
        interval.min_spin.setValue(0.5)
        interval.max_spin.setValue(2)
        data = widget.get_step_data()
        self.assertEqual(data["subtype"], "empty")
        loaded = KeyboardControlWidget()
        loaded.set_step_data(data)
        self.assertEqual(loaded.get_step_data(), data)
        widget.deleteLater()
        loaded.deleteLater()

    def test_new_keyboard_defaults_to_sequential_and_step_summary_shows_interval(self):
        widget = KeyboardControlWidget()
        self.assertEqual(widget.key_action_combo.currentText(), "顺序按下")
        item = StepItem({
            "type": "keyboard", "keys": ["A", "b"],
            "action_mode": "顺序按下", "key_interval": 0.1,
            "key_interval_mode": "random", "key_interval_min": 0.5,
            "key_interval_max": 2.0, "pre_delay": 0.5, "post_delay": 0.5,
            "description": "顺序按键: A → b",
        })
        self.assertIn("顺序按下", item.text())
        self.assertIn("间隔随机 0.50s–2.00s", item.text())
        widget.deleteLater()


if __name__ == "__main__":
    unittest.main()
