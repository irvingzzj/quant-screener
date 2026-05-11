"""量化选股系统 v4 — 用户配置区

日常使用只需修改这里，其余模块无需改动。
在 Streamlit 中可通过 Sidebar 交互式修改。
"""

from dataclasses import dataclass, field


@dataclass
class MarketConfig:
    """市场与数据范围配置"""
    market: str = "港股"                # 可选: 'A股' / '港股' / '美股'
    start_date: str = "2023-01-01"      # 日线历史数据起始日期
    weekly_start_date: str = "2020-01-01"  # 周线数据起始日期（保证笔结构数据充足）
    ma_periods: list[int] = field(default_factory=lambda: [5, 10, 20, 60])


@dataclass
class FilterConfig:
    """粗筛条件（None = 不启用）"""
    min_market_cap: float | None = 20.0     # 最小市值（亿）
    max_market_cap: float | None = None     # 最大市值（亿）
    min_avg_volume: float | None = 100.0    # 近20日均成交量下限（万股）
    min_close: float | None = 1.0           # 最低收盘价，过滤仙股


@dataclass
class ChanConfig:
    """缠论参数配置"""
    min_gap: int = 4                        # 笔最小K线数（含端点共 min_gap+1 根）
    min_stroke_pct: float = 0.02            # 笔最小涨跌幅（2%），过滤噪音笔
    fractal_max_rise: float = 0.20          # 底分型低点到当前价格的最大涨幅


@dataclass
class StrategyConfig:
    """策略开关"""
    ma_bullish: bool = False                # 策略1：均线多头排列
    weekly_fractal: bool = True             # 策略2：周线底分型（缠论）
    custom: bool = False                    # 自定义策略

    @property
    def active_names(self) -> list[str]:
        """返回所有启用的策略名称列表"""
        return [k for k, v in {
            "ma_bullish": self.ma_bullish,
            "weekly_fractal": self.weekly_fractal,
            "custom": self.custom,
        }.items() if v]


@dataclass
class AppConfig:
    """全局应用配置"""
    market: MarketConfig = field(default_factory=MarketConfig)
    filter: FilterConfig = field(default_factory=FilterConfig)
    chan: ChanConfig = field(default_factory=ChanConfig)
    strategy: StrategyConfig = field(default_factory=StrategyConfig)
    test_count: int | None = None           # 测试数量限制，None = 全市场
    batch_size: int = 100                   # 批量下载每批数量
    request_timeout: int = 15               # HTTP 请求超时（秒）
    max_retries: int = 3                    # 请求最大重试次数


# 默认配置实例
DEFAULT_CONFIG = AppConfig()
