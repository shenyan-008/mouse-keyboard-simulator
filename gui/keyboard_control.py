#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
键盘控制GUI组件 - 增强版
支持任意长度组合键和完整按键映射
"""

from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGroupBox, 
                           QComboBox, QSpinBox, QDoubleSpinBox, QLabel, 
                           QFormLayout, QCheckBox, QPushButton, QGridLayout,
                           QLineEdit, QTextEdit, QTabWidget, QListWidget,
                           QListWidgetItem, QSplitter, QAbstractItemView,
                           QMessageBox, QScrollArea, QFrame)
from PyQt5.QtCore import Qt, pyqtSignal, QEvent, QMimeData, QTimer
from PyQt5.QtGui import QFont, QKeySequence, QDrag, QPainter

from gui.button_styles import apply_button_style
from gui.interval_control import IntervalControl

class KeySequenceItem(QListWidgetItem):
    """按键序列项目"""
    
    def __init__(self, key_name, key_display=None):
        super().__init__()
        self.key_name = key_name
        self.key_display = key_display or key_name
        self.setText(self.key_display)
        self.setToolTip(f"按键: {key_name}")

class KeySequenceListWidget(QListWidget):
    """支持拖拽排序的按键序列列表"""
    
    sequence_changed = pyqtSignal()
    
    def __init__(self):
        super().__init__()
        self.setDragDropMode(QAbstractItemView.InternalMove)
        self.setDefaultDropAction(Qt.MoveAction)
        self.model().rowsMoved.connect(self.sequence_changed.emit)
        
    def get_key_sequence(self):
        """获取当前按键序列"""
        sequence = []
        for i in range(self.count()):
            item = self.item(i)
            if isinstance(item, KeySequenceItem):
                sequence.append(item.key_name)
        return sequence
        
    def set_key_sequence(self, keys):
        """设置按键序列"""
        self.clear()
        for key in keys:
            self.add_key(key)
            
    def add_key(self, key_name, key_display=None):
        """添加按键 - 优化版本"""
        item = KeySequenceItem(key_name, key_display)
        self.addItem(item)
        # 优化：使用QTimer延迟发送信号，避免频繁更新
        if not hasattr(self, '_signal_timer'):
            from PyQt5.QtCore import QTimer
            self._signal_timer = QTimer(self)
            self._signal_timer.setSingleShot(True)
            self._signal_timer.timeout.connect(self.sequence_changed.emit)
        self._signal_timer.start(50)  # 50ms延迟
        
    def remove_selected_key(self):
        """删除选中的按键 - 优化版本"""
        current_row = self.currentRow()
        if current_row >= 0:
            self.takeItem(current_row)
            # 优化：使用延迟信号
            if not hasattr(self, '_signal_timer'):
                from PyQt5.QtCore import QTimer
                self._signal_timer = QTimer(self)
                self._signal_timer.setSingleShot(True)
                self._signal_timer.timeout.connect(self.sequence_changed.emit)
            self._signal_timer.start(50)  # 50ms延迟

class KeyboardControlWidget(QWidget):
    """键盘控制组件 - 增强版"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_subtype = "sequence"  # 记录当前编辑的步骤类型
        self.key_buttons_cache = {}  # 缓存按键按钮，避免重复创建
        self._updating_sequence = False  # 防止序列更新时的递归调用
        
        # 自适应布局相关属性
        self.current_category = ""  # 当前选择的分类
        self.resize_timer = QTimer(self)  # 防抖定时器
        self.resize_timer.setSingleShot(True)
        self.resize_timer.timeout.connect(self.update_grid_layout)
        
        # 连接主题管理器信号（销毁时自动断开，防止跨测试崩溃）
        try:
            from gui.theme_manager import safe_connect_theme
            safe_connect_theme(self, lambda _theme=None: self.update_theme_styles(), apply_immediately=False)
        except (ImportError, RuntimeError, AttributeError):
            pass
        
        self.init_ui()
    
    # 完整的按键映射 - 重新整理后的分类
    ALL_KEYS = {
        # 字母键 - 大小写统一（按字母顺序排列）
        "字母键": {
            "A": "A", "a": "a", "B": "B", "b": "b", "C": "C", "c": "c", "D": "D", "d": "d", 
            "E": "E", "e": "e", "F": "F", "f": "f", "G": "G", "g": "g", "H": "H", "h": "h", 
            "I": "I", "i": "i", "J": "J", "j": "j", "K": "K", "k": "k", "L": "L", "l": "l", 
            "M": "M", "m": "m", "N": "N", "n": "n", "O": "O", "o": "o", "P": "P", "p": "p", 
            "Q": "Q", "q": "q", "R": "R", "r": "r", "S": "S", "s": "s", "T": "T", "t": "t", 
            "U": "U", "u": "u", "V": "V", "v": "v", "W": "W", "w": "w", "X": "X", "x": "x", 
            "Y": "Y", "y": "y", "Z": "Z", "z": "z"
        },
        
        # 数字键和小键盘合并
        "数字键": {
            # 主键盘数字键
            "0": "0", "1": "1", "2": "2", "3": "3", "4": "4", 
            "5": "5", "6": "6", "7": "7", "8": "8", "9": "9",
            # 小键盘数字键
            "Num0": "小键盘 0", "Num1": "小键盘 1", "Num2": "小键盘 2", "Num3": "小键盘 3", 
            "Num4": "小键盘 4", "Num5": "小键盘 5", "Num6": "小键盘 6", "Num7": "小键盘 7", 
            "Num8": "小键盘 8", "Num9": "小键盘 9", "NumDecimal": "小键盘 .",
            "NumPlus": "小键盘 +", "NumMinus": "小键盘 -", "NumMultiply": "小键盘 *", 
            "NumDivide": "小键盘 /", "NumEnter": "小键盘 Enter"
        },
        
        # 功能键和方向键合并
        "功能键和方向键": {
            # 功能键
            "F1": "F1", "F2": "F2", "F3": "F3", "F4": "F4", "F5": "F5", "F6": "F6",
            "F7": "F7", "F8": "F8", "F9": "F9", "F10": "F10", "F11": "F11", "F12": "F12",
            # 方向键
            "Up": "↑ (Up)", "Down": "↓ (Down)", "Left": "← (Left)", "Right": "→ (Right)"
        },
        
        # 修饰键
        "修饰键": {
            "Ctrl": "Ctrl", "LCtrl": "左Ctrl", "RCtrl": "右Ctrl",
            "Shift": "Shift", "LShift": "左Shift", "RShift": "右Shift", 
            "Alt": "Alt", "LAlt": "左Alt", "RAlt": "右Alt",
            "Win": "Win", "LWin": "左Win", "RWin": "右Win",
            "Menu": "Menu"
        },
        
        # 标点符号
        "标点符号": {
            ";": "; (分号)", "=": "= (等号)", ",": ", (逗号)", "-": "- (减号)", 
            ".": ". (句号)", "/": "/ (斜杠)", "`": "` (反引号)", "[": "[ (左方括号)", 
            "\\": "\\ (反斜杠)", "]": "] (右方括号)", "'": "' (单引号)", "\"": "\" (双引号)",
            "~": "~ (波浪号)", "!": "! (感叹号)", "@": "@ (at符号)", "#": "# (井号)",
            "$": "$ (美元符号)", "%": "% (百分号)", "^": "^ (脱字符)", "&": "& (and符号)",
            "*": "* (星号)", "(": "( (左括号)", ")": ") (右括号)", "_": "_ (下划线)",
            "+": "+ (加号)", "{": "{ (左花括号)", "}": "} (右花括号)", "|": "| (竖线)",
            ":": ": (冒号)", "<": "< (小于号)", ">": "> (大于号)", "?": "? (问号)"
        },
        
        # 特殊键
        "特殊键": {
            # 编辑键
            "Enter": "Enter", "Return": "Return", "Backspace": "Backspace", "Delete": "Delete",
            "Insert": "Insert", "Home": "Home", "End": "End", 
            "PageUp": "Page Up", "PageDown": "Page Down",
            # 特殊功能键
            "Space": "Space (空格)", "Tab": "Tab", "Escape": "Esc",
            "CapsLock": "Caps Lock", "NumLock": "Num Lock", "ScrollLock": "Scroll Lock",
            "PrintScreen": "Print Screen", "Pause": "Pause", "Break": "Break"
        }
    }
    
    # 删除重复的 __init__ 方法，保留上面的完整版本
        
    def init_ui(self):
        """初始化用户界面"""
        layout = QVBoxLayout(self)
        
        # 直接创建按键控制界面，不再使用标签页
        # 文本输入功能已经分离到独立的文本操作中
        combo_key_widget = self.create_combo_key_tab()
        layout.addWidget(combo_key_widget)
        
        # 延迟设置组
        self.delay_group = QGroupBox("延迟设置")
        delay_layout = QFormLayout(self.delay_group)
        
        # 按键前延迟
        self.pre_delay_spin = QDoubleSpinBox()
        self.pre_delay_spin.setRange(0.0, 999999.0)
        self.pre_delay_spin.setValue(0.5)  # 默认设置为0.5秒
        self.pre_delay_spin.setSuffix(" 秒")
        delay_layout.addRow("按键前延迟:", self.pre_delay_spin)
        
        # 按键后延迟
        self.post_delay_spin = QDoubleSpinBox()
        self.post_delay_spin.setRange(0.0, 999999.0)
        self.post_delay_spin.setValue(0.5)  # 默认设置为0.5秒
        self.post_delay_spin.setSuffix(" 秒")
        delay_layout.addRow("按键后延迟:", self.post_delay_spin)
        
        # 顺序按下/切换按键的固定或随机间隔
        self.key_interval_spin = QDoubleSpinBox()
        self.key_interval_spin.setRange(0.0, 5.0)
        self.key_interval_spin.setValue(0.1)  # 默认设置为0.1秒
        self.key_interval_spin.setSuffix(" 秒")
        self.key_interval_control = IntervalControl(self.key_interval_spin)
        self.key_interval_control.setToolTip("适用于顺序按下和切换按键；每个按键后等待一次。")
        delay_layout.addRow("按键间隔:", self.key_interval_control)
        self.update_action_mode_hint()
        
        # 长按时间
        self.hold_duration_spin = QDoubleSpinBox()
        self.hold_duration_spin.setRange(0.1, 10.0)
        self.hold_duration_spin.setValue(0.1)  # 默认设置为0.1秒
        self.hold_duration_spin.setSuffix(" 秒")
        delay_layout.addRow("长按时间:", self.hold_duration_spin)
        
        layout.addWidget(self.delay_group)
        
    def create_combo_key_tab(self):
        """创建组合键标签页"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # 创建水平分割器
        splitter = QSplitter(Qt.Horizontal)
        layout.addWidget(splitter)
        
        # 左侧：按键选择区域
        left_widget = self.create_key_selection_area()
        splitter.addWidget(left_widget)
        
        # 右侧：按键序列管理区域
        right_widget = self.create_key_sequence_area()
        splitter.addWidget(right_widget)
        
        # 设置分割器比例 - 4K分辨率下最大化按键选择区域
        splitter.setSizes([800, 300])
        
        # 底部：操作模式选择
        self.mode_group = QGroupBox("操作模式")
        mode_layout = QHBoxLayout(self.mode_group)
        
        self.key_action_combo = QComboBox()
        self.key_action_combo.addItems(["同时按下", "顺序按下", "长按", "切换按键"])
        self.key_action_combo.setCurrentText("顺序按下")
        self.key_action_combo.currentTextChanged.connect(self.update_action_mode_hint)
        mode_layout.addWidget(QLabel("执行方式:"))
        mode_layout.addWidget(self.key_action_combo)
        self.action_mode_hint = QLabel()
        self.action_mode_hint.setWordWrap(True)
        mode_layout.addWidget(self.action_mode_hint, 1)
        mode_layout.addStretch()
        self.update_action_mode_hint()
        
        layout.addWidget(self.mode_group)
        
        return widget

    def update_action_mode_hint(self, action_mode=None):
        """明确组合键与顺序输入的区别，避免普通序列误设为组合键。"""
        action_mode = action_mode or self.key_action_combo.currentText()
        hints = {
            "同时按下": "组合键：所有按键同时按住，不会逐个输入文字。",
            "顺序按下": "顺序输入：按键逐个发送，按键间隔在每个按键后生效。",
            "长按": "长按：只对第一个按键保持按住指定时间。",
            "切换按键": "切换：逐个发送按键，每个按键后等待一次。",
        }
        hint = hints.get(action_mode, "")
        interval_enabled = action_mode in ("顺序按下", "切换按键")
        if hasattr(self, "key_interval_control"):
            self.key_interval_control.setEnabled(interval_enabled)
        if not interval_enabled:
            hint += " 按键间隔在此模式下不生效。"
        self.action_mode_hint.setText(hint)
        
    def create_key_selection_area(self):
        """创建按键选择区域"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # 标题
        title_label = QLabel("按键选择")
        title_label.setFont(QFont("Arial", 12, QFont.Bold))
        layout.addWidget(title_label)
        
        # 按键分类选择
        category_layout = QHBoxLayout()
        category_layout.addWidget(QLabel("分类:"))
        self.key_category_combo = QComboBox()
        self.key_category_combo.addItems(list(self.ALL_KEYS.keys()))
        self.key_category_combo.currentTextChanged.connect(self.on_key_category_changed)
        category_layout.addWidget(self.key_category_combo)
        layout.addLayout(category_layout)
        
        # 按键网格显示 - 自适应显示区域
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll_area.setMinimumHeight(260)  # 兼顾 1080p 笔记本与高分屏
        scroll_area.setMaximumHeight(640)  # 避免过度拉伸挤占延迟配置区
        
        self.key_grid_widget = QWidget()
        self.key_grid_layout = QGridLayout(self.key_grid_widget)
        self.key_grid_layout.setSpacing(3)  # 减小间距，适应高分辨率
        self.key_grid_layout.setContentsMargins(8, 8, 8, 8)  # 增加边距，适应高分辨率
        # 设置网格布局的对齐方式，确保按钮不会超出容器宽度
        self.key_grid_layout.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        
        scroll_area.setWidget(self.key_grid_widget)
        layout.addWidget(scroll_area)
        
        # 存储滚动区域引用，用于自适应布局
        self.scroll_area = scroll_area
        
        # 创建自适应布局监听器
        self.adaptive_layout_timer = QTimer(self)
        self.adaptive_layout_timer.setSingleShot(True)
        self.adaptive_layout_timer.timeout.connect(self.adaptive_relayout)
        
        # 监听滚动区域的大小变化事件
        scroll_area.viewport().installEventFilter(self)
        
        # 自定义按键输入
        self.custom_group = QGroupBox("自定义按键")
        custom_layout = QVBoxLayout(self.custom_group)
        
        input_layout = QHBoxLayout()
        self.custom_key_edit = QLineEdit()
        self.custom_key_edit.setPlaceholderText("输入任意按键名称...")
        add_custom_btn = QPushButton("添加")
        apply_button_style(add_custom_btn, 'add', 'small')
        add_custom_btn.clicked.connect(self.add_custom_key)
        
        input_layout.addWidget(self.custom_key_edit)
        input_layout.addWidget(add_custom_btn)
        custom_layout.addLayout(input_layout)
        
        
        layout.addWidget(self.custom_group)
        
        # 优化：延迟初始化按键网格，避免启动时卡顿，增加安全检查
        # 增加更长的延迟，确保所有组件都已创建
        QTimer.singleShot(200, self._safe_initial_category_load)
        
        return widget
    
    def _safe_initial_category_load(self):
        """安全的初始分类加载"""
        try:
            # 确保所有必要的组件都已初始化
            required_components = [
                'key_category_combo', 'key_grid_layout', 'key_grid_widget', 
                'key_sequence_list', 'sequence_count_label'
            ]
            
            all_ready = all(hasattr(self, comp) and getattr(self, comp) is not None 
                           for comp in required_components)
            
            if all_ready:
                print("所有键盘组件已初始化，开始加载按键")
                self.on_key_category_changed()
            else:
                missing_components = [comp for comp in required_components 
                                    if not hasattr(self, comp) or getattr(self, comp) is None]
                print(f"⏳ 等待组件初始化完成，缺少: {missing_components}")
                # 如果组件还没准备好，再延迟一点
                QTimer.singleShot(300, self._safe_initial_category_load)
        except Exception as e:
            print(f"初始分类加载失败: {e}")
            import traceback
            traceback.print_exc()
    
    def eventFilter(self, obj, event):
        """事件过滤器 - 监听滚动区域的大小变化"""
        if obj == self.scroll_area.viewport() and event.type() == QEvent.Resize:
            # 滚动区域大小发生变化时，触发自适应布局
            if hasattr(self, 'adaptive_layout_timer'):
                self.adaptive_layout_timer.start(200)  # 200ms后重新布局
        return super().eventFilter(obj, event)
    
    def resizeEvent(self, event):
        """窗口大小变化时自适应调整布局"""
        super().resizeEvent(event)
        # 使用防抖定时器，避免频繁重绘
        if hasattr(self, 'resize_timer'):
            self.resize_timer.start(300)  # 300ms后重新布局
    
    def get_accurate_available_width(self):
        """获取准确的可用宽度"""
        if not hasattr(self, 'scroll_area'):
            return 1200  # 默认宽度
        
        # 获取滚动区域视口的实际宽度
        viewport_width = self.scroll_area.viewport().width()
        
        # 考虑垂直滚动条的宽度（如果存在）
        scrollbar_width = 0
        if self.scroll_area.verticalScrollBar().isVisible():
            scrollbar_width = self.scroll_area.verticalScrollBar().width()
        
        return max(200, viewport_width - scrollbar_width)  # 确保最小宽度
    
    def calculate_optimal_columns(self, category, available_width=None, button_width=None):
        """根据可用宽度计算最优列数 - 完全自适应版本"""
        if available_width is None:
            available_width = self.get_accurate_available_width()
        
        if available_width <= 0:
            return 1
        
        keys = self.ALL_KEYS.get(category, {})
        key_count = len(keys)
        
        if key_count == 0:
            return 1
        
        # 如果没有提供按钮宽度，使用当前分类计算
        if button_width is None:
            button_width = self._estimate_button_width_for_category(category, keys)
            
        # 考虑按键间距和边距
        spacing = self.key_grid_layout.spacing()
        margins = self.key_grid_layout.contentsMargins()
        usable_width = available_width - margins.left() - margins.right()
        
        # 计算理论上能容纳的最大列数
        max_cols = max(1, (usable_width + spacing) // (button_width + spacing))
        
        # 根据分类和按键数量智能调整列数
        optimal_cols = self._calculate_smart_columns(category, key_count, max_cols)
        
        return min(optimal_cols, max_cols, key_count)  # 不超过按键总数
    
    def _estimate_button_width_for_category(self, category, keys):
        """为特定分类估算按钮宽度"""
        if not keys:
            return 100
        
        # 分析文本长度分布
        text_lengths = [len(display) for display in keys.values()]
        avg_length = sum(text_lengths) / len(text_lengths)
        max_length = max(text_lengths)
        
        # 根据文本长度动态计算宽度
        if avg_length <= 2 and max_length <= 3:
            return 75   # 单字符/短字符按键
        elif avg_length <= 4 and max_length <= 6:
            return 105  # 短文本按键
        elif avg_length <= 8 and max_length <= 12:
            return 150  # 中等长度文本
        else:
            return 225  # 长文本按键
    
    def _calculate_smart_columns(self, category, key_count, max_cols):
        """智能计算最佳列数"""
        # 对于小数量的按键，尝试一行显示
        if key_count <= 4:
            return min(max_cols, key_count)
        elif key_count <= 12:
            # 尝试均匀分布，优先选择能整除或接近整除的列数
            possible_cols = [4, 6, 3, 2, 1]
            for cols in possible_cols:
                if cols <= max_cols and key_count % cols <= 2:  # 允许少量余数
                    return cols
            return min(max_cols, 6)
        elif key_count <= 26:
            # 中等数量的按键，尝试合理的行列分布
            possible_cols = [13, 10, 8, 6, 5, 4]
            for cols in possible_cols:
                if cols <= max_cols:
                    rows = (key_count + cols - 1) // cols  # 向上取整
                    if rows <= 4:  # 不超过4行
                        return cols
            return min(max_cols, 10)
        else:
            # 大量按键，优先利用可用空间
            possible_cols = [20, 15, 12, 10, 8]
            for cols in possible_cols:
                if cols <= max_cols:
                    return cols
            return min(max_cols, 8)
            
    def update_grid_layout(self):
        """更新网格布局以适应当前窗口大小"""
        if hasattr(self, 'scroll_area') and hasattr(self, 'current_category') and self.current_category:
            self.on_key_category_changed()
    
    def adaptive_relayout(self):
        """自适应重新布局 - 专门响应滚动区域大小变化"""
        if not hasattr(self, 'current_category') or not self.current_category:
            return
            
        # 检查是否有按键需要重新布局
        if self.key_grid_layout.count() == 0:
            return
            
        current_category = self.current_category
        keys = self.ALL_KEYS.get(current_category, {})
        
        if not keys:
            return
        
        # 获取当前可用宽度
        available_width = self.get_accurate_available_width()
        
        # 重新计算最优列数
        new_optimal_cols = self.calculate_optimal_columns(current_category, available_width)
        
        # 检查当前布局的列数
        current_cols = self._get_current_grid_columns()
        
        # 如果列数发生显著变化，重新布局
        if abs(new_optimal_cols - current_cols) >= 2 or new_optimal_cols != current_cols:
            self._relayout_existing_buttons(keys, new_optimal_cols)
    
    def _get_current_grid_columns(self):
        """获取当前网格布局的列数"""
        if self.key_grid_layout.count() == 0:
            return 1
        
        # 查找第一行有多少个按钮
        cols = 0
        for i in range(self.key_grid_layout.count()):
            item = self.key_grid_layout.itemAt(i)
            if item:
                row, col, _, _ = self.key_grid_layout.getItemPosition(i)
                if row == 0:
                    cols = max(cols, col + 1)
                else:
                    break
        return max(cols, 1)
    
    def _relayout_existing_buttons(self, keys, new_cols):
        """重新排列现有的按键按钮"""
        # 收集所有现有的按钮
        buttons = []
        for i in range(self.key_grid_layout.count()):
            item = self.key_grid_layout.itemAt(i)
            if item and item.widget():
                btn = item.widget()
                if isinstance(btn, QPushButton):
                    buttons.append(btn)
        
        # 从布局中移除所有按钮（但不删除）
        for btn in buttons:
            self.key_grid_layout.removeWidget(btn)
        
        # 按照新的列数重新添加按钮
        row = 0
        col = 0
        for btn in buttons:
            self.key_grid_layout.addWidget(btn, row, col)
            col += 1
            if col >= new_cols:
                col = 0
                row += 1
        
    def create_key_sequence_area(self):
        """创建按键序列管理区域"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # 标题和统计
        header_layout = QHBoxLayout()
        title_label = QLabel("按键序列")
        title_label.setFont(QFont("Arial", 12, QFont.Bold))
        self.sequence_count_label = QLabel("(0 个按键)")
        
        header_layout.addWidget(title_label)
        header_layout.addWidget(self.sequence_count_label)
        header_layout.addStretch()
        layout.addLayout(header_layout)
        
        # 按键序列列表（支持拖拽排序）
        self.key_sequence_list = KeySequenceListWidget()
        self.key_sequence_list.sequence_changed.connect(self.update_sequence_display)
        layout.addWidget(self.key_sequence_list)
        
        # 序列操作按钮
        button_layout = QHBoxLayout()
        
        self.remove_key_btn = QPushButton("删除选中")
        apply_button_style(self.remove_key_btn, 'delete', 'small')
        
        self.clear_sequence_btn = QPushButton("清空序列")
        apply_button_style(self.clear_sequence_btn, 'clear', 'small')
        
        self.move_up_btn = QPushButton("上移选中")
        apply_button_style(self.move_up_btn, 'move', 'small')
        
        self.move_down_btn = QPushButton("下移选中")
        apply_button_style(self.move_down_btn, 'move', 'small')
        
        self.remove_key_btn.clicked.connect(self.remove_selected_key)
        self.clear_sequence_btn.clicked.connect(self.clear_key_sequence)
        self.move_up_btn.clicked.connect(self.move_key_up)
        self.move_down_btn.clicked.connect(self.move_key_down)
        
        button_layout.addWidget(self.remove_key_btn)
        button_layout.addWidget(self.clear_sequence_btn)
        button_layout.addWidget(self.move_up_btn)
        button_layout.addWidget(self.move_down_btn)
        
        layout.addLayout(button_layout)
        
        return widget
        
    def on_key_category_changed(self):
        """按键分类改变 - 4K分辨率自适应版本"""
        try:
            # 添加安全检查，确保UI组件已经初始化
            if not hasattr(self, 'key_category_combo') or not hasattr(self, 'key_grid_layout'):
                return
                
            category = self.key_category_combo.currentText()
            if not category:  # 防止空字符串
                return
                
            self.current_category = category
            keys = self.ALL_KEYS.get(category, {})
            
            # 优化：快速清除现有按钮，避免逐个删除
            self._clear_key_grid_fast()
            
            # 优化：批量创建按键按钮，使用自适应布局
            self._create_key_buttons_batch(keys, category)
        except Exception as e:
            print(f"按键分类切换时发生错误: {e}")
            import traceback
            traceback.print_exc()
        
    def _clear_key_grid_fast(self):
        """快速清除按键网格中的所有按钮"""
        try:
            # 安全检查
            if not hasattr(self, 'key_grid_layout') or not self.key_grid_layout:
                return
                
            # 使用更安全的方式清除所有子控件
            items_to_remove = []
            for i in range(self.key_grid_layout.count()):
                item = self.key_grid_layout.itemAt(i)
                if item:
                    items_to_remove.append(item)
            
            # 从布局中移除并删除控件
            for item in items_to_remove:
                self.key_grid_layout.removeItem(item)
                if item.widget():
                    item.widget().deleteLater()
        except Exception as e:
            print(f"清除按键网格时发生错误: {e}")
                
    def _create_key_buttons_batch(self, keys, category):
        """批量创建按键按钮 - 自适应优化版本"""
        if not keys:
            return
            
        # 使用新的自适应列数计算
        optimal_cols = self.calculate_optimal_columns(category)
        
        # 判断是否有长文本
        has_long_text = any(len(key_display) > 8 for key_display in keys.values())
        
        # 批量创建按钮，减少单独的布局操作
        buttons_to_add = []
        row = 0
        col = 0
        
        for key_name, key_display in keys.items():
            btn = self._create_single_key_button(key_name, key_display, has_long_text)
            buttons_to_add.append((btn, row, col))
            
            col += 1
            if col >= optimal_cols:
                col = 0
                row += 1
        
        # 批量添加到布局中
        for btn, btn_row, btn_col in buttons_to_add:
            self.key_grid_layout.addWidget(btn, btn_row, btn_col)
            
    def _create_single_key_button(self, key_name, key_display, has_long_text):
        """创建单个按键按钮 - 4K分辨率优化，支持主题切换，1.5倍大小"""
        btn = QPushButton(key_display)
        # 使用更安全的连接方式，避免lambda引起的问题
        btn.clicked.connect(lambda: self.add_key_to_sequence(key_name, key_display))
        
        # 1.5倍大小优化 - 按钮高度放大到1.5倍
        btn.setMinimumHeight(48)  # 32 * 1.5 = 48
        btn.setMaximumHeight(60)  # 40 * 1.5 = 60
        
        # 根据文本长度动态设置按钮宽度 - 1.5倍大小优化
        text_length = len(key_display)
        if text_length <= 2:
            btn.setMinimumWidth(68)   # 45 * 1.5 = 67.5
            btn.setMaximumWidth(83)   # 55 * 1.5 = 82.5
        elif text_length <= 4:
            btn.setMinimumWidth(90)   # 60 * 1.5 = 90
            btn.setMaximumWidth(113)  # 75 * 1.5 = 112.5
        elif text_length <= 8:
            btn.setMinimumWidth(120)  # 80 * 1.5 = 120
            btn.setMaximumWidth(165)  # 110 * 1.5 = 165
        else:
            # 长文本按键，1.5倍大小
            btn.setMinimumWidth(180)  # 120 * 1.5 = 180
            btn.setMaximumWidth(270)  # 180 * 1.5 = 270
        
        # 设置按钮尺寸策略 - 4K优化
        if has_long_text:
            # 长文本时，适度扩展以填充空间
            btn.setSizePolicy(btn.sizePolicy().Preferred, btn.sizePolicy().Fixed)
        else:
            # 短文本时，使用固定尺寸，更紧凑
            btn.setSizePolicy(btn.sizePolicy().Fixed, btn.sizePolicy().Fixed)
        
        btn.setToolTip(f"点击添加 {key_name} 到序列")
        
        # 根据主题设置按钮样式 - 支持主题切换和黑夜模式优化
        self._apply_key_button_theme_style(btn)
        
        return btn
    


    def _apply_key_button_theme_style(self, btn):
        """根据当前主题设置按键按钮样式"""
        try:
            from gui.theme_manager import theme_manager
            border = theme_manager.get_color("border")
            border_strong = theme_manager.get_color("border_strong")
            surface_alt = theme_manager.get_color("surface_alt")
            surface = theme_manager.get_color("surface")
            text_color = theme_manager.get_color("text")
            accent = theme_manager.get_color("accent")
            style = f"""
                QPushButton {{
                    text-align: center;
                    padding: 7px 10px;
                    font-size: 13pt;
                    font-weight: 600;
                    border: 1px solid {border};
                    border-radius: 10px;
                    background-color: {surface_alt};
                    color: {text_color};
                }}
                QPushButton:hover {{
                    background-color: {surface};
                    border-color: {border_strong};
                }}
                QPushButton:pressed {{
                    background-color: {surface};
                    border-color: {accent};
                    color: {accent};
                }}
            """
        except Exception:
            style = """
                QPushButton {
                    text-align: center;
                    padding: 7px 10px;
                    font-size: 13pt;
                    font-weight: 600;
                    border: 1px solid #dbe1ea;
                    border-radius: 10px;
                    background-color: #f8fafc;
                    color: #162033;
                }
                QPushButton:hover {
                    background-color: #ffffff;
                    border-color: #b8c3d1;
                }
                QPushButton:pressed {
                    background-color: #ffffff;
                    border-color: #2f6fed;
                    color: #2f6fed;
                }
            """
        btn.setStyleSheet(style)

    def update_theme_styles(self):
        for group in (getattr(self, "delay_group", None), getattr(self, "mode_group", None), getattr(self, "custom_group", None)):
            if group is not None:
                group.setStyleSheet("")
        if hasattr(self, "key_sequence_list"):
            self.key_sequence_list.setStyleSheet("")
        if hasattr(self, "sequence_count_label"):
            self.sequence_count_label.style().unpolish(self.sequence_count_label)
            self.sequence_count_label.style().polish(self.sequence_count_label)

        """更新所有按键按钮的主题样式"""
        # 重新应用所有按键按钮的样式
        for i in range(self.key_grid_layout.count()):
            item = self.key_grid_layout.itemAt(i)
            if item and item.widget():
                btn = item.widget()
                if isinstance(btn, QPushButton):
                    self._apply_key_button_theme_style(btn)
                
    def add_key_to_sequence(self, key_name, key_display=None, retry_count=0):
        """添加按键到序列 - 优化版本，防止无限递归"""
        try:
            if self._updating_sequence:
                print(f"正在更新序列，跳过添加: {key_name}")
                return  # 防止递归调用
                
            # 防止无限重试
            max_retries = 3  # 减少重试次数
            if retry_count >= max_retries:
                print(f"达到最大重试次数({max_retries})，放弃添加按键: {key_name}")
                return
                
            # 详细的调试信息
            print(f"尝试添加按键: {key_name} (第{retry_count+1}次)")
            
            # 安全检查 - 更严格的初始化检查
            if not hasattr(self, 'key_sequence_list'):
                print(f"⏳ 按键序列列表属性不存在，延迟添加按键: {key_name}")
                QTimer.singleShot(300, lambda: self.add_key_to_sequence(key_name, key_display, retry_count + 1))
                return
                
            if self.key_sequence_list is None:
                print(f"⏳ 按键序列列表为None，延迟添加按键: {key_name}")
                QTimer.singleShot(300, lambda: self.add_key_to_sequence(key_name, key_display, retry_count + 1))
                return
                
            # 检查序列列表是否可用
            try:
                # 测试序列列表是否可以使用
                current_count = self.key_sequence_list.count()
                print(f"序列列表当前有 {current_count} 个项目")
            except Exception as test_e:
                print(f"序列列表测试失败: {test_e}，延迟重试")
                QTimer.singleShot(300, lambda: self.add_key_to_sequence(key_name, key_display, retry_count + 1))
                return
                
            # 如果到这里，说明组件已经存在，可以正常添加
            self._updating_sequence = True
            self.key_sequence_list.add_key(key_name, key_display)
            self.update_sequence_display()
            print(f"成功添加按键到序列: {key_name}")
        except Exception as e:
            print(f"添加按键到序列时发生错误: {e}")
            import traceback
            traceback.print_exc()
        finally:
            self._updating_sequence = False
        
    def add_custom_key(self):
        """添加自定义按键"""
        key_name = self.custom_key_edit.text().strip()
        if key_name:
            self.add_key_to_sequence(key_name)
            self.custom_key_edit.clear()
        else:
            QMessageBox.warning(self, "输入错误", "请输入按键名称")
            
            
    def remove_selected_key(self):
        """删除选中的按键"""
        self.key_sequence_list.remove_selected_key()
        self.update_sequence_display()
        
    def clear_key_sequence(self):
        """清空按键序列"""
        had_items = self.key_sequence_list.count() > 0
        self.key_sequence_list.clear()
        self.update_sequence_display()
        if had_items:
            self.key_sequence_list.sequence_changed.emit()
        
    def move_key_up(self):
        """上移选中的按键"""
        current_row = self.key_sequence_list.currentRow()
        if current_row > 0:
            # 获取当前项
            current_item = self.key_sequence_list.takeItem(current_row)
            # 在上一行插入
            self.key_sequence_list.insertItem(current_row - 1, current_item)
            # 保持选中状态
            self.key_sequence_list.setCurrentRow(current_row - 1)
            self.update_sequence_display()
            self.key_sequence_list.sequence_changed.emit()
            
    def move_key_down(self):
        """下移选中的按键"""
        current_row = self.key_sequence_list.currentRow()
        if current_row >= 0 and current_row < self.key_sequence_list.count() - 1:
            # 获取当前项
            current_item = self.key_sequence_list.takeItem(current_row)
            # 在下一行插入
            self.key_sequence_list.insertItem(current_row + 1, current_item)
            # 保持选中状态
            self.key_sequence_list.setCurrentRow(current_row + 1)
            self.update_sequence_display()
            self.key_sequence_list.sequence_changed.emit()
            
    def update_sequence_display(self):
        """更新序列显示 - 优化版本"""
        if self._updating_sequence:
            return  # 防止递归调用
            
        keys = self.key_sequence_list.get_key_sequence()
        count = len(keys)
        self.sequence_count_label.setText(f"({count} 个按键)")
        
        
    def get_step_data(self):
        """获取步骤数据"""
        # 键盘控制组件现在只处理按键操作，不再处理文本输入
        # 文本输入已经分离到独立的文本操作中
        return self.get_combo_key_data()
            
    def get_combo_key_data(self):
        """获取组合键数据"""
        keys = self.key_sequence_list.get_key_sequence()
        action_mode = self.key_action_combo.currentText()
        
        if not keys:
            # 如果没有按键，返回空操作
            return {
                "type": "keyboard",
                "subtype": "empty",
                "key_interval": self.key_interval_spin.value(),
                **self.key_interval_control.settings("key_interval"),
                "pre_delay": self.pre_delay_spin.value(),
                "post_delay": self.post_delay_spin.value(),
                "description": "空按键操作",
                "enabled": True  # 默认启用步骤
            }
        
        # 生成描述
        if len(keys) == 1:
            description = f"按键: {keys[0]}"
        else:
            if action_mode == "同时按下":
                description = f"组合键: {' + '.join(keys)}"
            elif action_mode == "顺序按下":
                description = f"顺序按键: {' → '.join(keys)}"
            elif action_mode == "长按":
                description = f"长按: {' + '.join(keys)}"
            else:  # 切换按键
                description = f"切换: {' ↔ '.join(keys)}"
        
        step_data = {
            "type": "keyboard",
            "subtype": "sequence",
            "keys": keys,
            "action_mode": action_mode,
            "key_interval": self.key_interval_spin.value(),
            **self.key_interval_control.settings("key_interval"),
            "hold_duration": self.hold_duration_spin.value() if action_mode == "长按" else 0,
            "pre_delay": self.pre_delay_spin.value(),
            "post_delay": self.post_delay_spin.value(),
            "description": description,
            "enabled": True  # 默认启用步骤
        }
        
        return step_data
        
        
    def set_step_data(self, step_data):
        """设置步骤数据（用于编辑） - 优化版本"""
        if step_data.get("type") != "keyboard":
            return
            
        # 优化：阻止信号避免频繁更新
        self._updating_sequence = True
        try:
            subtype = step_data.get("subtype", "sequence")
            self.current_subtype = subtype  # 记录当前步骤类型
            self.key_interval_spin.blockSignals(True)
            self.key_interval_spin.setValue(step_data.get("key_interval", 0.1))
            self.key_interval_spin.blockSignals(False)
            self.key_interval_control.load_settings(step_data, "key_interval")
            
            if subtype == "sequence":
                # 设置按键序列
                keys = step_data.get("keys", [])
                # 优化：直接设置而不触发信号
                self.key_sequence_list.blockSignals(True)
                self.key_sequence_list.clear()
                for key in keys:
                    item = KeySequenceItem(key)
                    self.key_sequence_list.addItem(item)
                self.key_sequence_list.blockSignals(False)
                
                # 设置操作模式
                action_mode = step_data.get("action_mode", "同时按下")
                self.key_action_combo.blockSignals(True)
                index = self.key_action_combo.findText(action_mode)
                if index >= 0:
                    self.key_action_combo.setCurrentIndex(index)
                self.key_action_combo.blockSignals(False)
                self.update_action_mode_hint(action_mode)
                    
                self.hold_duration_spin.blockSignals(True)
                self.hold_duration_spin.setValue(step_data.get("hold_duration", 0.1))
                self.hold_duration_spin.blockSignals(False)
                
            # 设置延迟
            self.pre_delay_spin.blockSignals(True)
            self.pre_delay_spin.setValue(step_data.get("pre_delay", 0.5))
            self.pre_delay_spin.blockSignals(False)
            
            self.post_delay_spin.blockSignals(True)
            self.post_delay_spin.setValue(step_data.get("post_delay", 0.5))
            self.post_delay_spin.blockSignals(False)
            
            # 最后更新显示
            self._updating_sequence = False
            self.update_sequence_display()
        finally:
            self._updating_sequence = False




