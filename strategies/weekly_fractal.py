"""策略2：周线底分型（缠论完整笔结构验证）

选股条件：
1. 对周线数据做包含处理
2. 识别有效分型并构建笔
3. 最新有效分型是底分型
4. 往前能找到：前一个顶分型（本笔起点）+ 再前一个底分型（上一笔起点）
   → 确认当前下降笔之前存在完整的上升笔
5. 底分型低点到当前价格涨幅 ≤ fractal_max_rise

改进（vs v3）：
- 使用重写的笔构建逻辑（回溯替换 + 幅度过滤）
- 用类型安全的 dataclass 替代裸 dict
- 笔幅度检查更严格
"""

from __future__ import annotations

import logging
from datetime import datetime

import pandas as pd

from strategies.base import StrategyResult
from config import AppConfig
from data.prices import get_price_data
from chan.inclusion import process_inclusion
from chan.fractal import find_fractals
from chan.stroke import get_stroke_points

logger = logging.getLogger(__name__)


def strategy_weekly_fractal(
    code: str,
    market: str,
    df_daily: pd.DataFrame,
    config: AppConfig,
    **kwargs,
) -> StrategyResult:
    """
    周线底分型策略（缠论笔结构）。

    Parameters
    ----------
    code : str
        股票代码。
    market : str
        市场标识。
    df_daily : pd.DataFrame
        日线数据（用于获取最新收盘价）。
    config : AppConfig
        全局配置。

    Returns
    -------
    StrategyResult
        extra 包含：
        - current_bottom: StrokePoint
        - prev_top: StrokePoint
        - prev_bottom: StrokePoint
        - all_points: list[StrokePoint]  （所有笔节点，用于可视化）
    """
    chan_cfg = config.chan
    weekly_start = config.market.weekly_start_date

    # 获取周线数据
    df_w = get_price_data(code, market, weekly_start, interval="1wk")
    if df_w is None or len(df_w) < 20:
        return StrategyResult(False, "周线数据不足")

    # 步骤1：包含处理
    bars = process_inclusion(df_w)
    if len(bars) < 10:
        return StrategyResult(False, "包含处理后K线不足")

    # 步骤2：识别分型
    fractals = find_fractals(bars)
    if len(fractals) < 3:
        return StrategyResult(False, f"有效分型不足（{len(fractals)}个）")

    # 步骤3：构建有效笔节点
    points = get_stroke_points(
        fractals,
        min_gap=chan_cfg.min_gap,
        min_stroke_pct=chan_cfg.min_stroke_pct,
    )
    if len(points) < 3:
        return StrategyResult(False, f"有效笔节点不足（{len(points)}个）")

    # 步骤4：最新节点必须是底分型
    latest = points[-1]
    if latest.type != "bottom":
        date_str = latest.date.strftime("%Y-%m-%d") if isinstance(latest.date, datetime) else str(latest.date)
        return StrategyResult(False, f"最新分型为顶分型（{date_str}），非底分型")

    # 步骤5：往前确认结构 bottom[-1] ← top[-2] ← bottom[-3]
    prev_top = points[-2]
    prev_bottom = points[-3]

    if prev_top.type != "top":
        return StrategyResult(False, "结构异常：前一节点非顶分型")
    if prev_bottom.type != "bottom":
        return StrategyResult(False, "结构异常：前前节点非底分型")

    # 步骤6：涨幅检查
    current_close = float(df_w["Close"].iloc[-1])
    rise = (current_close - latest.price) / latest.price
    if rise > chan_cfg.fractal_max_rise:
        return StrategyResult(
            False,
            f"底分型后已涨 {rise * 100:.1f}%，超过上限 {chan_cfg.fractal_max_rise * 100:.0f}%",
        )

    # 格式化日期
    def fmt_date(d):
        return d.strftime("%Y-%m-%d") if isinstance(d, datetime) else str(d)

    desc = (
        f"周线底分型 ✓  "
        f"底:{fmt_date(latest.date)} ({latest.price:.3f})  "
        f"前顶:{fmt_date(prev_top.date)} ({prev_top.price:.3f})  "
        f"前底:{fmt_date(prev_bottom.date)} ({prev_bottom.price:.3f})  "
        f"距底+{rise * 100:.1f}%"
    )

    extra = {
        "current_bottom": latest,
        "prev_top": prev_top,
        "prev_bottom": prev_bottom,
        "all_points": points,
    }

    return StrategyResult(True, desc, extra)
