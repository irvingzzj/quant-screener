"""策略基类和工具函数

所有策略函数遵循统一签名：
    def strategy_xxx(code, market, df_daily, config, **kwargs) -> StrategyResult

StrategyResult 是一个 dataclass，包含 passed/desc/extra。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pandas as pd


@dataclass
class StrategyResult:
    """策略执行结果"""
    passed: bool
    desc: str
    extra: dict[str, Any] = field(default_factory=dict)


def calculate_ma(df: pd.DataFrame, periods: list[int]) -> pd.DataFrame:
    """
    计算移动均线。

    Parameters
    ----------
    df : pd.DataFrame
        必须包含 Close 列。
    periods : list[int]
        均线周期列表，如 [5, 10, 20, 60]。

    Returns
    -------
    pd.DataFrame
        在原 DataFrame 基础上添加 MA5, MA10, ... 列。
    """
    df = df.copy()
    for p in periods:
        df[f"MA{p}"] = df["Close"].rolling(window=p).mean()
    return df


def calculate_macd(
    df: pd.DataFrame,
    fast: int = 12,
    slow: int = 26,
    signal: int = 9,
) -> pd.DataFrame:
    """
    计算 MACD 指标。

    Parameters
    ----------
    df : pd.DataFrame
        必须包含 Close 列。

    Returns
    -------
    pd.DataFrame
        在原 DataFrame 基础上添加 DIF, DEA, MACD 列。
    """
    df = df.copy()
    exp1 = df["Close"].ewm(span=fast, adjust=False).mean()
    exp2 = df["Close"].ewm(span=slow, adjust=False).mean()
    df["DIF"] = exp1 - exp2
    df["DEA"] = df["DIF"].ewm(span=signal, adjust=False).mean()
    df["MACD"] = 2 * (df["DIF"] - df["DEA"])
    return df
