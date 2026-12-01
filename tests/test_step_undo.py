"""步骤撤销/重做专项；不连接配置管理器。"""

from copy import deepcopy

import pytest
from PyQt5.QtWidgets import QApplication

from gui.step_manager_core import StepManagerWidget


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def manager(app):
    widget = StepManagerWidget(config_manager=None)
    yield widget
    widget.close()
    widget.deleteLater()


def step(description="步骤"):
    return {
        "type": "keyboard",
        "keys": ["a"],
        "description": description,
        "enabled": True,
        "increment_config": {
            "enabled": True,
            "keyboard": {"key_0": {"repeat_enabled": True, "repeat_step": 2}},
        },
    }


def test_add_undo_redo_restores_nested_snapshot(manager):
    original = step()
    manager.add_step(original)
    assert manager.get_all_steps() == [original]
    manager.undo()
    assert manager.get_all_steps() == []
    manager.redo()
    restored = manager.get_all_steps()
    assert restored == [original]
    assert restored[0]["increment_config"] is not original["increment_config"]


def test_edit_undo_redo(manager):
    manager.add_step(step("旧"))
    manager.on_step_data_changed({**step("新"), "keys": ["b"]})
    assert manager.get_all_steps()[0]["description"] == "新"
    manager.undo()
    assert manager.get_all_steps()[0]["description"] == "旧"
    manager.redo()
    assert manager.get_all_steps()[0]["keys"] == ["b"]


def test_move_and_delete_are_undoable(manager):
    manager.add_step(step("一"))
    manager.add_step(step("二"))
    manager.step_list.setCurrentRow(1)
    manager.move_step_up()
    assert [item["description"] for item in manager.get_all_steps()] == ["二", "一"]
    manager.undo()
    assert [item["description"] for item in manager.get_all_steps()] == ["一", "二"]
    manager.step_list.setCurrentRow(0)
    manager.remove_step(0)
    assert [item["description"] for item in manager.get_all_steps()] == ["二"]
    manager.undo()
    assert [item["description"] for item in manager.get_all_steps()] == ["一", "二"]


def test_clipboard_uses_deepcopy(manager):
    manager.add_step(step())
    manager.step_list.setCurrentRow(0)
    manager.copy_selected_steps()
    manager._clipboard_steps[0]["increment_config"]["keyboard"]["key_0"]["repeat_step"] = 99
    manager.paste_steps()
    assert manager.get_all_steps()[1]["increment_config"]["keyboard"]["key_0"]["repeat_step"] == 99
    assert manager.get_all_steps()[0]["increment_config"]["keyboard"]["key_0"]["repeat_step"] == 2
