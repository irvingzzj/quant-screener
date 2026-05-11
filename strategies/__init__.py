"""策略注册表

管理所有已注册的策略，提供统一调用接口。
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from strategies.base import StrategyResult
from strategies.ma_bullish import strategy_ma_bullish
from strategies.weekly_fractal import strategy_weekly_fractal
from config import AppConfig


# ── 策略注册表 ──────────────────────────────────────────────────

STRATEGY_REGISTRY: dict[str, callable] = {
    "ma_bullish": strategy_ma_bullish,
    "weekly_fractal": strategy_weekly_fractal,
}


@dataclass
class StockSignal:
    """单只股票的筛选结果"""
    code: str
    name: str
    close: float
    ma_values: dict[int, float]
    strategy_results: list[StrategyResult]
    df: pd.DataFrame  # 日线数据（已计算均线）


def run_strategies(
    code: str,
    market: str,
    df_daily: pd.DataFrame,
    config: AppConfig,
) -> tuple[bool, list[StrategyResult]]:
    """
    对单只股票执行所有启用的策略。

    Parameters
    ----------
    code : str
        股票代码。
    market : str
        市场标识。
    df_daily : pd.DataFrame
        日线数据。
    config : AppConfig
        全局配置。

    Returns
    -------
    tuple[bool, list[StrategyResult]]
        (全部通过?, 策略结果列表)
    """
    results: list[StrategyResult] = []
    active_names = config.strategy.active_names

    for name in active_names:
        fn = STRATEGY_REGISTRY.get(name)
        if fn is None:
            results.append(StrategyResult(False, f"策略 {name} 未注册"))
            return False, results

        result = fn(code=code, market=market, df_daily=df_daily, config=config)
        results.append(result)

        if not result.passed:
            return False, results

    return True, results
