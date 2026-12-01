"""循环步进配置对话框（门面模块）

此文件为兼容性门面，实际实现已拆分至：
- gui/letter_selector.py           (字母选择器)
- gui/increment_mouse_tab.py       (鼠标配置tab)
- gui/increment_keyboard_tab.py    (键盘配置tab)
- gui/increment_text_tab.py        (文本配置tab)
- gui/increment_config_core.py     (核心组装)
"""
from gui.increment_config_core import IncrementConfigWidget
from gui.letter_selector import LetterSelector

__all__ = ['IncrementConfigWidget', 'LetterSelector']
