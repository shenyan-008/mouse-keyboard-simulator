"""自动化执行引擎（门面模块）

此文件为兼容性门面，实际实现已拆分至：
- core/engine_core.py          (核心引擎)
- core/engine_increment.py     (递增逻辑)
- core/backends/               (库后端实现)
"""
from core.engine_core import AutomationEngine

__all__ = ['AutomationEngine']
