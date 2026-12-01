#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文本步进增量引擎
负责智能检测文本内容类型并应用相应的增量逻辑
"""

import re
from typing import Tuple, Optional, List, Union

class TextIncrementEngine:
    """文本步进增量引擎"""
    
    def __init__(self):
        """初始化引擎"""
        pass
    
    def detect_text_type(self, text: str) -> dict:
        """
        智能检测文本内容类型
        
        Args:
            text: 要检测的文本内容
            
        Returns:
            dict: 检测结果，包含类型、模式等信息
        """
        if not text:
            return {"type": "unknown", "pattern": None}
            
        # 检测数字模式（支持前导零）
        digit_match = re.match(r'^(\d+)$', text)
        if digit_match:
            original_num = digit_match.group(1)
            # 保持前导零的格式
            width = len(original_num)
            value = int(original_num)
            return {
                "type": "number",
                "pattern": "digit",
                "value": value,
                "width": width,
                "original": text,
                "format": f"{{:0{width}d}}"  # 格式化字符串，如 {:03d}
            }
        
        # 检测单个字母（必须在多字母组合之前匹配，否则不可达）
        single_letter_match = re.match(r'^([A-Za-z])$', text)
        if single_letter_match:
            letter = single_letter_match.group(1)
            return {
                "type": "single_letter",
                "pattern": "letter",
                "letter": letter,
                "is_upper": letter.isupper(),
                "original": text
            }

        # 检测字母组合模式 (至少2个字母，如 Aa, Ab, Bc等)
        letter_combo_match = re.match(r'^([A-Za-z]{2,})$', text)
        if letter_combo_match:
            letters = letter_combo_match.group(1)
            return {
                "type": "letter_combo",
                "pattern": "letters",
                "letters": list(letters),
                "original": text,
                "length": len(letters)
            }
        
        # 检测混合模式（字母+数字，如A1, B2等）
        mixed_match = re.match(r'^([A-Za-z]+)(\d+)$', text)
        if mixed_match:
            letter_part = mixed_match.group(1)
            number_part = mixed_match.group(2)
            return {
                "type": "mixed",
                "pattern": "letter_number",
                "letter_part": letter_part,
                "number_part": number_part,
                "number_value": int(number_part),
                "number_width": len(number_part),
                "original": text
            }
            
        return {"type": "unknown", "pattern": None, "original": text}
    
    def increment_text(self, text: str, step: int = 1, loop_iteration: int = 0, 
                      range_config: Optional[dict] = None) -> str:
        """
        对文本应用增量
        
        Args:
            text: 原始文本
            step: 增量步长
            loop_iteration: 当前循环次数
            range_config: 范围配置 (可选)
            
        Returns:
            str: 增量后的文本
        """
        if loop_iteration == 0:
            return text
            
        detection_result = self.detect_text_type(text)
        text_type = detection_result.get("type")
        
        if text_type == "number":
            return self._increment_number(detection_result, step, loop_iteration, range_config)
        elif text_type == "letter_combo":
            return self._increment_letter_combo(detection_result, step, loop_iteration, range_config)
        elif text_type == "single_letter":
            return self._increment_single_letter(detection_result, step, loop_iteration, range_config)
        elif text_type == "mixed":
            return self._increment_mixed(detection_result, step, loop_iteration, range_config)
        else:
            return text
    
    def _increment_number(self, detection_result: dict, step: int, loop_iteration: int, 
                         range_config: Optional[dict] = None) -> str:
        """增量数字类型文本"""
        current_value = detection_result["value"]
        width = detection_result["width"]
        format_str = detection_result["format"]
        
        # 计算新值
        new_value = current_value + (step * loop_iteration)
        
        # 应用范围限制
        if range_config:
            range_min = range_config.get("min", 0)
            range_max = range_config.get("max", 999)
            new_value = self._apply_range_limit(new_value, range_min, range_max)
        
        # 保持原有的前导零格式
        return format_str.format(new_value)
    
    def _increment_letter_combo(self, detection_result: dict, step: int, loop_iteration: int,
                               range_config: Optional[dict] = None) -> str:
        """增量字母组合类型文本"""
        letters = detection_result["letters"].copy()
        total_increment = step * loop_iteration
        
        # 从最后一个字母开始处理进位
        for i in range(len(letters) - 1, -1, -1):
            if total_increment == 0:
                break
                
            current_letter = letters[i]
            is_upper = current_letter.isupper()
            
            # 转换为数值 (A/a=0, B/b=1, ...)
            if is_upper:
                current_value = ord(current_letter) - ord('A')
                base_char = 'A'
            else:
                current_value = ord(current_letter) - ord('a')
                base_char = 'a'
            
            # 应用增量
            new_value = current_value + total_increment
            
            # 处理进位和范围
            if new_value >= 26:
                # 需要进位
                carry = new_value // 26
                new_value = new_value % 26
                total_increment = carry  # 传递给下一位
            elif new_value < 0:
                # 需要借位
                borrow = (-new_value + 25) // 26
                new_value = new_value + (borrow * 26)
                total_increment = -borrow  # 传递给下一位
            else:
                total_increment = 0  # 不需要进位
            
            # 更新字母
            letters[i] = chr(ord(base_char) + new_value)
        
        return ''.join(letters)
    
    def _increment_single_letter(self, detection_result: dict, step: int, loop_iteration: int,
                                range_config: Optional[dict] = None) -> str:
        """增量单个字母类型文本"""
        letter = detection_result["letter"]
        is_upper = detection_result["is_upper"]
        
        # 转换为数值
        if is_upper:
            current_value = ord(letter) - ord('A')
            base_char = 'A'
        else:
            current_value = ord(letter) - ord('a')
            base_char = 'a'
        
        # 计算新值
        new_value = current_value + (step * loop_iteration)
        
        # 应用范围限制 (A-Z 或 a-z，索引夹紧在 0..25 防止越出字母表)
        if range_config:
            range_min = max(0, min(25, int(range_config.get("min", 0))))
            range_max = max(0, min(25, int(range_config.get("max", 25))))
        else:
            range_min, range_max = 0, 25
        if range_min > range_max:
            range_min, range_max = 0, 25

        new_value = self._apply_range_limit(new_value, range_min, range_max)
        
        return chr(ord(base_char) + new_value)
    
    def _increment_mixed(self, detection_result: dict, step: int, loop_iteration: int,
                        range_config: Optional[dict] = None) -> str:
        """增量混合类型文本 (字母+数字)"""
        letter_part = detection_result["letter_part"]
        number_part = detection_result["number_part"]
        number_value = detection_result["number_value"]
        number_width = detection_result["number_width"]
        
        # 对数字部分应用增量
        new_number = number_value + (step * loop_iteration)
        
        # 应用范围限制（同时兼容 number_min/number_max 与通用 min/max 键名）
        if range_config:
            range_min = range_config.get("number_min", range_config.get("min", 0))
            range_max = range_config.get("number_max", range_config.get("max", 999))
            new_number = self._apply_range_limit(new_number, range_min, range_max)
        
        # 保持数字部分的前导零格式
        format_str = f"{{:0{number_width}d}}"
        new_number_str = format_str.format(new_number)
        
        return letter_part + new_number_str
    
    def _apply_range_limit(self, value: int, range_min: int, range_max: int) -> int:
        """应用范围限制，超出范围时循环"""
        if range_min >= range_max:
            return value
            
        range_size = range_max - range_min + 1
        
        if value > range_max:
            # 超出上限，循环到下限
            return range_min + ((value - range_min) % range_size)
        elif value < range_min:
            # 低于下限，循环到上限
            return range_max - ((range_min - value - 1) % range_size)
        else:
            return value
    
    def get_suggested_range(self, text: str) -> dict:
        """
        根据文本内容建议合适的范围配置
        
        Args:
            text: 文本内容
            
        Returns:
            dict: 建议的范围配置
        """
        detection_result = self.detect_text_type(text)
        text_type = detection_result.get("type")
        
        if text_type == "number":
            # 数字类型：建议0到999的范围
            width = detection_result.get("width", 3)
            max_value = 10 ** width - 1
            return {
                "type": "number",
                "min": 0,
                "max": max_value,
                "description": f"数字范围：0 到 {max_value}"
            }
        elif text_type in ["letter_combo", "single_letter"]:
            # 字母类型：建议A-Z的范围
            return {
                "type": "letter",
                "min": 0,  # A = 0
                "max": 25, # Z = 25
                "description": "字母范围：A 到 Z"
            }
        elif text_type == "mixed":
            # 混合类型：对数字部分建议范围
            number_width = detection_result.get("number_width", 2)
            max_value = 10 ** number_width - 1
            return {
                "type": "mixed",
                "number_min": 0,
                "number_max": max_value,
                "description": f"数字部分范围：0 到 {max_value}"
            }
        
        return {
            "type": "unknown",
            "description": "无法识别文本类型"
        }
    
    def preview_increment_sequence(self, text: str, step: int = 1, count: int = 5,
                                  range_config: Optional[dict] = None) -> List[str]:
        """
        预览增量序列
        
        Args:
            text: 起始文本
            step: 步长
            count: 预览数量
            range_config: 范围配置
            
        Returns:
            List[str]: 增量序列预览
        """
        sequence = []
        for i in range(count):
            incremented = self.increment_text(text, step, i, range_config)
            sequence.append(incremented)
        return sequence

# 创建全局实例
text_increment_engine = TextIncrementEngine()
