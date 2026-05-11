"""策略1：均线多头排列

条件：最新 K 线上 MA5 > MA10 > MA20 > MA60，
短期均线依次高于长期均线。
"""

from __future__ import annotations

import pandas as pd

from strategies.base import StrategyResult, calculate_ma
from config import MarketConfig


def strategy_ma_bullish(
    code: str,
    market: str,
    df_daily: pd.DataFrame,
    config: MarketConfig,
    **kwargs,
) -> StrategyResult:
    """
    均线多头排列策略。

    Parameters
    ----------
    code : str
        股票代码。
    market : str
        市场标识。
    df_daily : pd.DataFrame
        日线数据。
    config : MarketConfig
        市场配置（含 ma_periods）。

    Returns
    -------
    StrategyResult
    """
    periods = sorted(config.ma_periods)
    df = calculate_ma(df_daily, periods)
    last = df.iloc[-1]

    for i in range(len(periods) - 1):
        a = last[f"MA{periods[i]}"]
        b = last[f"MA{periods[i + 1]}"]
        if pd.isna(a) or pd.isna(b):
            return StrategyResult(False, "均线数据不足")
        if a <= b:
            return StrategyResult(
                False,
                f"MA{periods[i]}({a:.2f}) ≤ MA{periods[i + 1]}({b:.2f})",
            )

    desc = " > ".join(f"MA{p}({last[f'MA{p}']:.2f})" for p in periods)
    return StrategyResult(True, f"多头排列 ✓  {desc}")
