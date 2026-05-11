"""日K线图可视化模块

改进：
- 3行子图：K线+均线+缠论标注 / MACD / 成交量
- 缠论笔结构标注：方向箭头、分型标签、笔连线
- 自动聚焦底分型区域（可选）
- 配色优化
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from strategies.base import calculate_ma, calculate_macd
from chan.types import StrokePoint

logger = logging.getLogger(__name__)

# ── 配色方案 ────────────────────────────────────────────────────

COLORS = {
    "bg": "#0e1117",
    "grid": "rgba(255,255,255,0.06)",
    "up": "#ef4444",        # 涨（中国红）
    "down": "#22c55e",      # 跌（中国绿）
    "ma5": "#f87171",
    "ma10": "#fbbf24",
    "ma20": "#34d399",
    "ma60": "#60a5fa",
    "ma120": "#a78bfa",
    "stroke_line": "#fbbf24",
    "top_marker": "#ef4444",
    "bottom_marker": "#3b82f6",
    "macd_positive": "#ef4444",
    "macd_negative": "#22c55e",
    "macd_dif": "#fbbf24",
    "macd_dea": "#60a5fa",
}

MA_COLORS = {5: COLORS["ma5"], 10: COLORS["ma10"], 20: COLORS["ma20"],
             60: COLORS["ma60"], 120: COLORS["ma120"]}


def build_kline_figure(
    df: pd.DataFrame,
    code: str,
    name: str,
    ma_periods: list[int] = None,
    fractal_info: dict = None,
    focus_fractal: bool = False,
) -> go.Figure:
    """
    构建日K线图（含均线、MACD、成交量、缠论标注）。

    Parameters
    ----------
    df : pd.DataFrame
        日线数据。
    code : str
        股票代码。
    name : str
        股票名称。
    ma_periods : list[int]
        均线周期列表。
    fractal_info : dict | None
        缠论笔结构信息，来自策略的 extra 字段。
        需包含 all_points, current_bottom 等。
    focus_fractal : bool
        是否自动聚焦到底分型区域。

    Returns
    -------
    go.Figure
    """
    if ma_periods is None:
        ma_periods = [5, 10, 20, 60]

    # 计算指标
    df = calculate_ma(df, ma_periods)
    df = calculate_macd(df)

    # 创建子图
    fig = make_subplots(
        rows=3, cols=1, shared_xaxes=True,
        vertical_spacing=0.03,
        row_heights=[0.55, 0.18, 0.18],
        subplot_titles=[
            f"{code}  {name}  日K线",
            "MACD (12, 26, 9)",
            "成交量",
        ],
    )

    # ── Row 1: K线 + 均线 ──────────────────────────────────────

    # 蜡烛图
    fig.add_trace(go.Candlestick(
        x=df.index, open=df["Open"], high=df["High"],
        low=df["Low"], close=df["Close"], name="K线",
        increasing_line_color=COLORS["up"],
        decreasing_line_color=COLORS["down"],
        increasing_fillcolor=COLORS["up"],
        decreasing_fillcolor=COLORS["down"],
    ), row=1, col=1)

    # 均线
    for p in sorted(ma_periods):
        col = f"MA{p}"
        if col not in df.columns:
            continue
        fig.add_trace(go.Scatter(
            x=df.index, y=df[col], name=col,
            line=dict(color=MA_COLORS.get(p, "#888"), width=1.3),
            hovertemplate=f"{col}: %{{y:.2f}}<extra></extra>",
        ), row=1, col=1)

    # ── Row 2: MACD ────────────────────────────────────────────

    # MACD 柱状图
    macd_colors = [
        COLORS["macd_positive"] if v >= 0 else COLORS["macd_negative"]
        for v in df["MACD"]
    ]
    fig.add_trace(go.Bar(
        x=df.index, y=df["MACD"],
        marker_color=macd_colors, opacity=0.7,
        name="MACD", showlegend=False,
    ), row=2, col=1)

    # DIF 线
    fig.add_trace(go.Scatter(
        x=df.index, y=df["DIF"], name="DIF",
        line=dict(color=COLORS["macd_dif"], width=1.2),
    ), row=2, col=1)

    # DEA 线
    fig.add_trace(go.Scatter(
        x=df.index, y=df["DEA"], name="DEA",
        line=dict(color=COLORS["macd_dea"], width=1.2),
    ), row=2, col=1)

    # ── Row 3: 成交量 ──────────────────────────────────────────

    bar_colors = [
        COLORS["up"] if c >= o else COLORS["down"]
        for c, o in zip(df["Close"], df["Open"])
    ]
    fig.add_trace(go.Bar(
        x=df.index, y=df["Volume"],
        marker_color=bar_colors, opacity=0.65,
        name="成交量", showlegend=False,
    ), row=3, col=1)

    # ── 缠论笔结构标注 ─────────────────────────────────────────

    annotations = []
    focus_start = None

    if fractal_info and "all_points" in fractal_info:
        points: list[StrokePoint] = fractal_info["all_points"]

        if len(points) >= 2:
            # 笔连线
            stroke_x = [p.date for p in points]
            stroke_y = [p.price for p in points]
            fig.add_trace(go.Scatter(
                x=stroke_x, y=stroke_y,
                mode="lines+markers",
                name="笔结构",
                line=dict(color=COLORS["stroke_line"], width=2, dash="dash"),
                marker=dict(
                    size=10,
                    symbol=[
                        "triangle-up" if p.type == "top" else "triangle-down"
                        for p in points
                    ],
                    color=[
                        COLORS["top_marker"] if p.type == "top" else COLORS["bottom_marker"]
                        for p in points
                    ],
                    line=dict(width=1.5, color="white"),
                ),
                hovertemplate="%{x|%Y-%m-%d}  %{y:.2f}<extra></extra>",
            ), row=1, col=1)

            # 标注文字（只标注关键点）
            for i, p in enumerate(points):
                # 标注最后5个点，避免太拥挤
                if i < len(points) - 5:
                    continue
                label = f"{'顶' if p.type == 'top' else '底'}<br>{p.price:.2f}"
                arrow_color = COLORS["top_marker"] if p.type == "top" else COLORS["bottom_marker"]
                ay = -40 if p.type == "top" else 40
                annotations.append(dict(
                    x=p.date, y=p.price, text=label,
                    showarrow=True, arrowhead=2, arrowcolor=arrow_color,
                    font=dict(color=arrow_color, size=10), ay=ay,
                ))

        # 聚焦底分型区域
        if focus_fractal and "current_bottom" in fractal_info:
            cb = fractal_info["current_bottom"]
            focus_start = cb.date - timedelta(days=180)

    # ── 布局和样式 ─────────────────────────────────────────────

    fig.update_layout(
        title=dict(
            text=f"📊  {code}  {name}",
            font=dict(size=16, color="white"),
        ),
        template="plotly_dark",
        height=780,
        xaxis_rangeslider_visible=False,
        legend=dict(orientation="h", y=1.02, x=0.02, font=dict(size=10)),
        margin=dict(t=80, b=20, l=50, r=30),
        hovermode="x unified",
        annotations=annotations,
        plot_bgcolor=COLORS["bg"],
        paper_bgcolor=COLORS["bg"],
    )

    # 网格线
    for row in range(1, 4):
        fig.update_xaxes(
            showgrid=True, gridcolor=COLORS["grid"],
            row=row, col=1,
        )
        fig.update_yaxes(
            showgrid=True, gridcolor=COLORS["grid"],
            row=row, col=1,
        )

    # 聚焦底分型区域
    if focus_start:
        fig.update_xaxes(range=[focus_start, df.index[-1]], row=1, col=1)

    return fig
