"""字母选择器组件"""
from PyQt5.QtWidgets import QComboBox


class LetterSelector(QComboBox):
    """字母选择器"""

    def __init__(self, case="upper", parent=None):
        super().__init__(parent)
        self.case = case
        if case == "lower":
            for i in range(26):
                letter = chr(ord('a') + i)
                self.addItem(letter, 97 + i)
        else:
            for i in range(26):
                letter = chr(ord('A') + i)
                self.addItem(letter, 65 + i)

    def setValue(self, ascii_value):
        """设置ASCII值"""
        if self.case == "lower" and 97 <= ascii_value <= 122:
            index = ascii_value - 97
            self.setCurrentIndex(index)
        elif self.case == "upper" and 65 <= ascii_value <= 90:
            index = ascii_value - 65
            self.setCurrentIndex(index)

    def value(self):
        """获取ASCII值"""
        return self.currentData()
