"""
pytest 配置文件：将项目根目录加入 sys.path，
使 tests/ 下的测试文件可以直接 import core 和 gui 模块。
"""
import sys
import os

# 项目根目录 = tests/ 的上一级
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
