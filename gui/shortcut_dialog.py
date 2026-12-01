"""直接录入一个组合键；校验失败保留窗口和用户输入。"""
import sys
from PyQt5.QtCore import QEvent, Qt
from PyQt5.QtGui import QGuiApplication, QKeySequence
from PyQt5.QtWidgets import (
    QDialog, QDialogButtonBox, QFormLayout, QLabel, QKeySequenceEdit,
    QVBoxLayout, QPushButton,
)
from core.shortcut_manager import (
    SHORTCUT_ACTIONS,
    _MACOS_VK_TO_TOKEN,
    from_qt_portable_shortcut,
    qt_sequence_string,
)


def _is_cocoa_platform():
    return sys.platform == "darwin" and QGuiApplication.platformName() == "cocoa"


class SingleChordEdit(QKeySequenceEdit):
    def event(self, event):
        if event.type() == QEvent.ShortcutOverride:
            event.accept()
            return True
        return super().event(event)

    def keyPressEvent(self, event):
        if event.isAutoRepeat():
            return
        key_code = event.key()
        if key_code not in (Qt.Key_Control, Qt.Key_Alt, Qt.Key_Shift, Qt.Key_Meta):
            if sys.platform == "darwin" and key_code > 126 and key_code < 0x01000000:
                mapped = _MACOS_VK_TO_TOKEN.get(int(event.nativeVirtualKey()))
                if mapped and len(mapped) == 1:
                    key_code = ord(mapped)
            modifiers = event.modifiers() & (
                Qt.ControlModifier | Qt.AltModifier | Qt.ShiftModifier | Qt.MetaModifier)
            self.setKeySequence(QKeySequence(int(modifiers) | key_code))
        event.accept()

    def keyReleaseEvent(self, event):
        event.accept()


class ShortcutConfigDialog(QDialog):
    def __init__(self, shortcuts, parent=None, apply_callback=None, stop_callback=None):
        super().__init__(parent)
        self.setWindowTitle("自定义快捷键")
        self.setModal(True)
        self.edits = {}
        self.apply_callback = apply_callback
        layout = QVBoxLayout(self)
        form = QFormLayout()
        cocoa = _is_cocoa_platform()
        for action, label in SHORTCUT_ACTIONS.items():
            edit = SingleChordEdit(QKeySequence(qt_sequence_string(shortcuts[action], cocoa_platform=cocoa)))
            edit.setToolTip("点击后直接按下单键或 Ctrl / Alt / Shift 组合键")
            edit.setObjectName("shortcut_" + action)
            self.edits[action] = edit
            form.addRow(label + ":", edit)
        layout.addLayout(form)
        self.hint = QLabel("保存后立即生效，无需重启；冲突会显示具体步骤。")
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)
        self.stop_button = QPushButton("停止执行")
        self.stop_button.setObjectName("shortcut_stop")
        if stop_callback:
            self.stop_button.clicked.connect(stop_callback)
        self.stop_button.setVisible(stop_callback is not None)
        layout.addWidget(self.stop_button)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        self.buttons.button(QDialogButtonBox.Save).setText("保存并生效")
        self.buttons.button(QDialogButtonBox.Cancel).setText("取消")
        self.buttons.accepted.connect(self.save)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)

    def save(self):
        if self.apply_callback is None or self.apply_callback(self.get_shortcuts()):
            self.accept()

    def get_shortcuts(self):
        cocoa = _is_cocoa_platform()
        return {
            action: from_qt_portable_shortcut(
                edit.keySequence().toString(QKeySequence.PortableText),
                cocoa_platform=cocoa,
            )
            for action, edit in self.edits.items()
        }
