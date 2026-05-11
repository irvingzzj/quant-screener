"""缠论数据类型定义

用 dataclass 替代裸 dict，提供类型安全和更好的可读性。
"""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Bar:
    """K 线数据（经过包含处理后变为独立 K 线）"""
    date: datetime
    high: float
    low: float
    open: float
    close: float
    index: int = 0  # 在独立 K 线序列中的位置索引


@dataclass(frozen=True)
class Fractal:
    """分型（顶分型或底分型）"""
    type: str           # 'top' or 'bottom'
    price: float        # 分型极值价格（顶分型=High, 底分型=Low）
    date: datetime      # 分型所在K线的日期
    index: int          # 在独立K线序列中的位置
    bar: Bar            # 对应的独立K线


@dataclass(frozen=True)
class StrokePoint:
    """有效笔节点（经过距离和方向验证的分型点）"""
    type: str           # 'top' or 'bottom'
    price: float
    date: datetime
    index: int          # 在独立K线序列中的位置
    bar: Bar


@dataclass(frozen=True)
class Stroke:
    """一笔（从一个分型点到下一个分型点）"""
    start: StrokePoint
    end: StrokePoint

    @property
    def direction(self) -> str:
        return "up" if self.end.price > self.start.price else "down"

    @property
    def amplitude_pct(self) -> float:
        """笔的涨跌幅（百分比）"""
        if self.start.price == 0:
            return 0.0
        return (self.end.price - self.start.price) / abs(self.start.price)
