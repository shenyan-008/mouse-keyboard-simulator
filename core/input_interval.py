"""键盘与逐字符输入的间隔配置；固定间隔保留历史倍速语义。"""

from dataclasses import dataclass
import math
import random


@dataclass(frozen=True)
class RandomInterval:
    minimum: float
    maximum: float

    def __post_init__(self):
        if not (math.isfinite(self.minimum) and math.isfinite(self.maximum)):
            raise ValueError("随机间隔必须是有限的秒数")
        if not 0 <= self.minimum <= self.maximum:
            raise ValueError("随机间隔必须满足 0 ≤ 最小值 ≤ 最大值")


def interval_from_step(step, field):
    """旧步骤继续返回原数值，随机步骤返回区间而非单次抽样结果。"""
    mode = step.get(f"{field}_mode", "fixed")
    if mode == "fixed":
        return step.get(field, 0.0)
    if mode != "random":
        raise ValueError(f"未知间隔模式: {mode}")
    return RandomInterval(
        float(step.get(f"{field}_min", 0.5)),
        float(step.get(f"{field}_max", 2.0)),
    )


def interval_enabled(interval):
    # 0–0 随机模式也走逐字符路径，以免意外变为整段粘贴。
    return isinstance(interval, RandomInterval) or interval > 0


def interval_seconds(interval, speed_factor):
    """必须在每次输入后调用；随机秒数按原区间使用，不受倍速缩放。"""
    if isinstance(interval, RandomInterval):
        return random.uniform(interval.minimum, interval.maximum)
    effective_speed = speed_factor if (speed_factor is not None and speed_factor > 0) else 1.0
    return interval / effective_speed
