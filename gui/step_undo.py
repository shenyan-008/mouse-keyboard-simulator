"""步骤列表快照撤销命令。"""

from copy import deepcopy

from PyQt5.QtWidgets import QUndoCommand


class StepSnapshotCommand(QUndoCommand):
    def __init__(self, manager, before, after):
        super().__init__("步骤编辑")
        self.manager = manager
        self.before = deepcopy(before)
        self.after = deepcopy(after)
        self._initial_redo_pending = True

    def undo(self):
        self.manager._restore_steps_snapshot(self.before)

    def redo(self):
        if self._initial_redo_pending:
            self._initial_redo_pending = False
            return
        self.manager._restore_steps_snapshot(self.after)
