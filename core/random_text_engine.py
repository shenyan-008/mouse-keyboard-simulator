#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
随机文本生成引擎
负责生成各种类型的随机文本内容
"""

import random
import string
from typing import List, Dict, Optional, Union
from enum import Enum

class RandomTextType(Enum):
    """随机文本类型枚举"""
    NUMBER = "number"           # 纯数字
    LETTER = "letter"           # 纯字母
    MIXED = "mixed"            # 字母+数字混合
    CHINESE = "chinese"        # 中文字符
    SYMBOL = "symbol"          # 符号字符
    CUSTOM = "custom"          # 自定义字符集
    WORD = "word"              # 随机单词
    SENTENCE = "sentence"      # 随机句子
    CHINESE_NAME = "chinese_name"    # 中文人名
    ENGLISH_NAME = "english_name"    # 英文人名

class RandomTextEngine:
    """随机文本生成引擎"""
    
    def __init__(self):
        """初始化引擎"""
        # 预定义字符集
        self.digits = string.digits
        self.lowercase = string.ascii_lowercase
        self.uppercase = string.ascii_uppercase
        self.letters = string.ascii_letters
        self.symbols = "!@#$%^&*()_+-=[]{}|;':\",./<>?"
        self.chinese_chars = "的一是了我不人在他有这个上们来到时大地为子中你说生国年着就那和要她出也得里后自以会家可下而过天去能对小多然于心学么之都好看起发当没成只如事把还用第样道想作种开美总从无情面最女但现前些所同日手又行意动方期它头经长儿回位分爱老因很给名法间斯知世什两次使身者被高已理其当点明问力理尔点文几即第什意"
        
        # 预定义单词库
        self.words = [
            "hello", "world", "test", "random", "text", "generation", "python", "automation",
            "mouse", "keyboard", "simulation", "control", "input", "output", "system", "program",
            "computer", "software", "hardware", "network", "internet", "database", "application",
            "development", "programming", "coding", "scripting", "testing", "debugging", "optimization"
        ]
        
        # 预定义句子模板
        self.sentence_templates = [
            "这是一个随机生成的测试文本。",
            "当前时间是 {time}，正在执行自动化任务。",
            "随机数字：{number}，随机字母：{letter}。",
            "系统正在处理第 {count} 个任务。",
            "自动化程序运行正常，所有功能正常。",
            "随机文本生成器正在工作，请稍候。",
            "测试数据：{data}，验证结果：{result}。",
            "程序执行完成，共处理了 {total} 个项目。"
        ]
        
        # 中文人名数据库
        self.chinese_surnames = [
            "王", "李", "张", "刘", "陈", "杨", "赵", "黄", "周", "吴",
            "徐", "孙", "胡", "朱", "高", "林", "何", "郭", "马", "罗",
            "梁", "宋", "郑", "谢", "韩", "唐", "冯", "于", "董", "萧",
            "程", "曹", "袁", "邓", "许", "傅", "沈", "曾", "彭", "吕",
            "苏", "卢", "蒋", "蔡", "贾", "丁", "魏", "薛", "叶", "阎"
        ]
        
        self.chinese_given_names = [
            "伟", "芳", "娜", "秀英", "敏", "静", "丽", "强", "磊", "军",
            "洋", "勇", "艳", "杰", "娟", "涛", "明", "超", "秀兰", "霞",
            "平", "刚", "桂英", "华", "文", "红", "金凤", "玉兰", "建国", "建军",
            "志强", "志明", "志华", "志军", "志伟", "志勇", "志刚", "志华", "志明", "志强",
            "美丽", "美华", "美玲", "美芳", "美英", "美兰", "美霞", "美红", "美艳", "美娜",
            "建华", "建国", "建军", "建民", "建平", "建强", "建明", "建伟", "建勇", "建刚",
            "春花", "春华", "春兰", "春梅", "春霞", "春红", "春艳", "春娜", "春芳", "春英",
            "秋菊", "秋华", "秋兰", "秋梅", "秋霞", "秋红", "秋艳", "秋娜", "秋芳", "秋英"
        ]
        
        # 英文人名数据库
        self.english_first_names = [
            "James", "Mary", "John", "Patricia", "Robert", "Jennifer", "Michael", "Linda",
            "William", "Elizabeth", "David", "Barbara", "Richard", "Susan", "Joseph", "Jessica",
            "Thomas", "Sarah", "Christopher", "Karen", "Charles", "Nancy", "Daniel", "Lisa",
            "Matthew", "Betty", "Anthony", "Helen", "Mark", "Sandra", "Donald", "Donna",
            "Steven", "Carol", "Paul", "Ruth", "Andrew", "Sharon", "Joshua", "Michelle",
            "Kenneth", "Laura", "Kevin", "Sarah", "Brian", "Kimberly", "George", "Deborah",
            "Timothy", "Dorothy", "Ronald", "Lisa", "Jason", "Nancy", "Edward", "Karen",
            "Jeffrey", "Betty", "Ryan", "Helen", "Jacob", "Sandra", "Gary", "Donna",
            "Nicholas", "Carol", "Eric", "Ruth", "Jonathan", "Sharon", "Stephen", "Michelle",
            "Larry", "Laura", "Justin", "Sarah", "Scott", "Kimberly", "Brandon", "Deborah"
        ]
        
        self.english_last_names = [
            "Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis",
            "Rodriguez", "Martinez", "Hernandez", "Lopez", "Gonzalez", "Wilson", "Anderson", "Thomas",
            "Taylor", "Moore", "Jackson", "Martin", "Lee", "Perez", "Thompson", "White",
            "Harris", "Sanchez", "Clark", "Ramirez", "Lewis", "Robinson", "Walker", "Young",
            "Allen", "King", "Wright", "Scott", "Torres", "Nguyen", "Hill", "Flores",
            "Green", "Adams", "Nelson", "Baker", "Hall", "Rivera", "Campbell", "Mitchell",
            "Carter", "Roberts", "Gomez", "Phillips", "Evans", "Turner", "Diaz", "Parker",
            "Cruz", "Edwards", "Collins", "Reyes", "Stewart", "Morris", "Morales", "Murphy",
            "Cook", "Rogers", "Gutierrez", "Ortiz", "Morgan", "Cooper", "Peterson", "Bailey",
            "Reed", "Kelly", "Howard", "Ramos", "Kim", "Cox", "Ward", "Richardson"
        ]
    
    def generate_random_text(self, text_type: RandomTextType, length: int = 10, 
                           config: Optional[Dict] = None) -> str:
        """
        生成随机文本
        
        Args:
            text_type: 文本类型
            length: 文本长度
            config: 配置参数
            
        Returns:
            str: 生成的随机文本
        """
        if config is None:
            config = {}
            
        if text_type == RandomTextType.NUMBER:
            return self._generate_numbers(length, config)
        elif text_type == RandomTextType.LETTER:
            return self._generate_letters(length, config)
        elif text_type == RandomTextType.MIXED:
            return self._generate_mixed(length, config)
        elif text_type == RandomTextType.CHINESE:
            return self._generate_chinese(length, config)
        elif text_type == RandomTextType.SYMBOL:
            return self._generate_symbols(length, config)
        elif text_type == RandomTextType.CUSTOM:
            return self._generate_custom(length, config)
        elif text_type == RandomTextType.WORD:
            return self._generate_words(length, config)
        elif text_type == RandomTextType.SENTENCE:
            return self._generate_sentences(length, config)
        elif text_type == RandomTextType.CHINESE_NAME:
            return self._generate_chinese_names(length, config)
        elif text_type == RandomTextType.ENGLISH_NAME:
            return self._generate_english_names(length, config)
        else:
            return ""
    
    def _generate_numbers(self, length: int, config: Dict) -> str:
        """生成随机数字"""
        min_value = config.get("min_value", 0)
        max_value = config.get("max_value", 9)
        
        if length == 1:
            return str(random.randint(min_value, max_value))
        
        # 生成指定长度的数字字符串
        result = ""
        for _ in range(length):
            result += str(random.randint(min_value, max_value))
        return result
    
    def _generate_letters(self, length: int, config: Dict) -> str:
        """生成随机字母"""
        use_uppercase = config.get("use_uppercase", True)
        use_lowercase = config.get("use_lowercase", True)
        
        if use_uppercase and use_lowercase:
            charset = self.letters
        elif use_uppercase:
            charset = self.uppercase
        elif use_lowercase:
            charset = self.lowercase
        else:
            charset = self.letters
        
        return ''.join(random.choices(charset, k=length))
    
    def _generate_mixed(self, length: int, config: Dict) -> str:
        """生成混合字符（字母+数字）"""
        letter_ratio = config.get("letter_ratio", 0.7)  # 字母占比
        number_ratio = 1 - letter_ratio
        
        result = ""
        for _ in range(length):
            if random.random() < letter_ratio:
                # 生成字母
                if config.get("use_uppercase", True) and config.get("use_lowercase", True):
                    result += random.choice(self.letters)
                elif config.get("use_uppercase", True):
                    result += random.choice(self.uppercase)
                else:
                    result += random.choice(self.lowercase)
            else:
                # 生成数字
                result += random.choice(self.digits)
        
        return result
    
    def _generate_chinese(self, length: int, config: Dict) -> str:
        """生成随机中文字符"""
        return ''.join(random.choices(self.chinese_chars, k=length))
    
    def _generate_symbols(self, length: int, config: Dict) -> str:
        """生成随机符号"""
        custom_symbols = config.get("custom_symbols", self.symbols)
        return ''.join(random.choices(custom_symbols, k=length))
    
    def _generate_custom(self, length: int, config: Dict) -> str:
        """生成自定义字符集文本"""
        charset = config.get("charset", self.letters + self.digits)
        return ''.join(random.choices(charset, k=length))
    
    def _generate_words(self, count: int, config: Dict) -> str:
        """生成随机单词"""
        word_list = config.get("word_list", self.words)
        separator = config.get("separator", " ")
        
        selected_words = random.choices(word_list, k=count)
        return separator.join(selected_words)
    
    def _generate_sentences(self, count: int, config: Dict) -> str:
        """生成随机句子"""
        templates = config.get("templates", self.sentence_templates)
        separator = config.get("separator", " ")
        
        sentences = []
        for _ in range(count):
            template = random.choice(templates)
            # 替换模板中的占位符
            sentence = self._fill_template(template, config)
            sentences.append(sentence)
        
        return separator.join(sentences)
    
    def _fill_template(self, template: str, config: Dict) -> str:
        """填充句子模板"""
        import time
        
        # 替换时间占位符
        if "{time}" in template:
            time_format = config.get("time_format", "%H:%M:%S")
            template = template.replace("{time}", time.strftime(time_format))
        
        # 替换数字占位符
        if "{number}" in template:
            min_val = config.get("number_min", 1)
            max_val = config.get("number_max", 100)
            template = template.replace("{number}", str(random.randint(min_val, max_val)))
        
        # 替换字母占位符
        if "{letter}" in template:
            template = template.replace("{letter}", random.choice(self.letters))
        
        # 替换计数占位符
        if "{count}" in template:
            min_val = config.get("count_min", 1)
            max_val = config.get("count_max", 10)
            template = template.replace("{count}", str(random.randint(min_val, max_val)))
        
        # 替换数据占位符
        if "{data}" in template:
            data_length = config.get("data_length", 5)
            template = template.replace("{data}", self._generate_mixed(data_length, config))
        
        # 替换结果占位符
        if "{result}" in template:
            results = config.get("result_options", ["成功", "失败", "进行中"])
            template = template.replace("{result}", random.choice(results))
        
        # 替换总数占位符
        if "{total}" in template:
            min_val = config.get("total_min", 1)
            max_val = config.get("total_max", 100)
            template = template.replace("{total}", str(random.randint(min_val, max_val)))
        
        return template
    
    def _generate_chinese_names(self, count: int, config: Dict) -> str:
        """生成中文人名"""
        separator = config.get("separator", " ")
        
        names = []
        for _ in range(count):
            name = self._generate_chinese_name()
            names.append(name)
        
        return separator.join(names)
    
    def _generate_english_names(self, count: int, config: Dict) -> str:
        """生成英文人名"""
        separator = config.get("separator", " ")
        
        names = []
        for _ in range(count):
            name = self._generate_english_name()
            names.append(name)
        
        return separator.join(names)
    
    def _generate_chinese_name(self) -> str:
        """生成中文人名"""
        surname = random.choice(self.chinese_surnames)
        # 随机选择1-2个字的名字
        name_length = random.choice([1, 2])
        if name_length == 1:
            # 选择单字名
            given_name = random.choice([name for name in self.chinese_given_names if len(name) == 1])
        else:
            # 两个字的名字，从单字名中组合
            single_chars = [name for name in self.chinese_given_names if len(name) == 1]
            given_name = random.choice(single_chars) + random.choice(single_chars)
        return surname + given_name
    
    def _generate_english_name(self) -> str:
        """生成英文人名"""
        first_name = random.choice(self.english_first_names)
        last_name = random.choice(self.english_last_names)
        return f"{first_name} {last_name}"
    
    def get_available_types(self) -> List[Dict]:
        """获取可用的文本类型列表"""
        return [
            {"type": RandomTextType.NUMBER, "name": "纯数字", "description": "生成随机数字"},
            {"type": RandomTextType.LETTER, "name": "纯字母", "description": "生成随机字母"},
            {"type": RandomTextType.MIXED, "name": "混合字符", "description": "生成字母数字混合"},
            {"type": RandomTextType.CHINESE, "name": "中文字符", "description": "生成随机中文字符"},
            {"type": RandomTextType.SYMBOL, "name": "符号字符", "description": "生成特殊符号"},
            {"type": RandomTextType.CUSTOM, "name": "自定义字符", "description": "使用自定义字符集"},
            {"type": RandomTextType.WORD, "name": "随机单词", "description": "生成随机单词组合"},
            {"type": RandomTextType.SENTENCE, "name": "随机句子", "description": "生成随机句子"},
            {"type": RandomTextType.CHINESE_NAME, "name": "中文人名", "description": "生成随机中文人名"},
            {"type": RandomTextType.ENGLISH_NAME, "name": "英文人名", "description": "生成随机英文人名"}
        ]
    
    def get_default_config(self, text_type: RandomTextType) -> Dict:
        """获取指定类型的默认配置"""
        configs = {
            RandomTextType.NUMBER: {
                "min_value": 0,
                "max_value": 9
            },
            RandomTextType.LETTER: {
                "use_uppercase": True,
                "use_lowercase": True
            },
            RandomTextType.MIXED: {
                "letter_ratio": 0.7,
                "use_uppercase": True,
                "use_lowercase": True
            },
            RandomTextType.CHINESE: {},
            RandomTextType.SYMBOL: {
                "custom_symbols": self.symbols
            },
            RandomTextType.CUSTOM: {
                "charset": self.letters + self.digits
            },
            RandomTextType.WORD: {
                "word_list": self.words,
                "separator": " "
            },
            RandomTextType.SENTENCE: {
                "templates": self.sentence_templates,
                "separator": " ",
                "time_format": "%H:%M:%S",
                "number_min": 1,
                "number_max": 100,
                "count_min": 1,
                "count_max": 10,
                "data_length": 5,
                "result_options": ["成功", "失败", "进行中"],
                "total_min": 1,
                "total_max": 100
            },
            RandomTextType.CHINESE_NAME: {
                "separator": " "
            },
            RandomTextType.ENGLISH_NAME: {
                "separator": " "
            }
        }
        return configs.get(text_type, {})

# 创建全局实例
random_text_engine = RandomTextEngine()
