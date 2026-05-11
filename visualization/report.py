"""HTML 报告生成模块

将扫描结果生成自包含的 HTML 报告文件。
"""

from __future__ import annotations

import base64
import logging
from datetime import datetime
from io import BytesIO

import pandas as pd
import plotly.graph_objects as go
from plotly.io import to_image

from config import AppConfig

logger = logging.getLogger(__name__)


def _fig_to_base64(fig: go.Figure, width: int = 1200, height: int = 700) -> str:
    """将 Plotly 图表转为 base64 编码的 PNG。"""
    img_bytes = to_image(fig, format="png", width=width, height=height, scale=2)
    return base64.b64encode(img_bytes).decode("utf-8")


def generate_html_report(
    stocks: list,
    config: AppConfig,
    output_path: str,
) -> str:
    """
    生成 HTML 报告。

    Parameters
    ----------
    stocks : list
        筛选结果列表（StockSignal 对象）。
    config : AppConfig
        全局配置。
    output_path : str
        输出文件路径。

    Returns
    -------
    str
        输出文件路径。
    """
    from visualization.kline import build_kline_figure

    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    # 生成表格行
    table_rows = ""
    for i, s in enumerate(stocks, 1):
        strategy_descs = "<br>".join(
            f"[{r.strategy}] {r.desc}" if hasattr(r, "strategy") else r.desc
            for r in s.strategy_results
        )
        table_rows += f"""
        <tr>
            <td>{i}</td>
            <td><strong>{s.code}</strong></td>
            <td>{s.name}</td>
            <td>{s.close:.2f}</td>
            <td class="strategy">{strategy_descs}</td>
        </tr>"""

    # 生成每只股票的详细图表
    stock_details = ""
    for i, s in enumerate(stocks, 1):
        fractal_info = None
        for r in s.strategy_results:
            if r.extra:
                fractal_info = r.extra
                break

        fig = build_kline_figure(
            s.df, s.code, s.name,
            ma_periods=config.market.ma_periods,
            fractal_info=fractal_info,
        )
        img_b64 = _fig_to_base64(fig)

        stock_details += f"""
        <div class="stock-detail">
            <h3>{i}. {s.code}  {s.name}</h3>
            <img src="data:image/png;base64,{img_b64}" style="width:100%;max-width:1200px;">
        </div>"""

    active_strategies = ", ".join(config.strategy.active_names)

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <title>量化选股报告 — {config.market.market} | {now}</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Hiragino Sans GB", sans-serif;
            background: #0e1117; color: #e0e0e0; padding: 40px; max-width: 1280px; margin: 0 auto;
        }}
        h1 {{ color: #fbbf24; font-size: 28px; margin-bottom: 8px; }}
        .subtitle {{ color: #888; margin-bottom: 32px; }}
        .summary {{ display: flex; gap: 24px; margin-bottom: 32px; }}
        .summary-card {{
            background: #1a1d23; border-radius: 12px; padding: 20px;
            flex: 1; border: 1px solid #2a2d33;
        }}
        .summary-card .label {{ color: #888; font-size: 13px; }}
        .summary-card .value {{ color: #fbbf24; font-size: 24px; font-weight: bold; margin-top: 4px; }}
        table {{
            width: 100%; border-collapse: collapse; margin-bottom: 40px;
            background: #1a1d23; border-radius: 12px; overflow: hidden;
        }}
        th {{
            background: #252830; padding: 14px 16px; text-align: left;
            font-weight: 600; font-size: 14px; color: #ccc;
        }}
        td {{ padding: 12px 16px; border-bottom: 1px solid #2a2d33; font-size: 14px; }}
        td.strategy {{ font-size: 12px; color: #aaa; line-height: 1.6; }}
        tr:hover {{ background: #22252b; }}
        .stock-detail {{ margin-bottom: 48px; }}
        .stock-detail h3 {{ color: #fbbf24; margin-bottom: 12px; font-size: 20px; }}
        .stock-detail img {{ border-radius: 8px; border: 1px solid #2a2d33; }}
        .footer {{ text-align: center; color: #555; margin-top: 40px; font-size: 12px; }}
    </style>
</head>
<body>
    <h1>📊 量化选股系统 v4 报告</h1>
    <p class="subtitle">市场: {config.market.market} | 策略: {active_strategies} | 生成时间: {now}</p>

    <div class="summary">
        <div class="summary-card">
            <div class="label">扫描市场</div>
            <div class="value">{config.market.market}</div>
        </div>
        <div class="summary-card">
            <div class="label">选中股票</div>
            <div class="value">{len(stocks)} 只</div>
        </div>
        <div class="summary-card">
            <div class="label">启用策略</div>
            <div class="value" style="font-size:16px;">{active_strategies}</div>
        </div>
    </div>

    <h2 style="color:#ccc;margin-bottom:16px;">选股结果</h2>
    <table>
        <thead>
            <tr><th>#</th><th>代码</th><th>名称</th><th>收盘价</th><th>策略说明</th></tr>
        </thead>
        <tbody>{table_rows}</tbody>
    </table>

    <h2 style="color:#ccc;margin-bottom:16px;">K线图表</h2>
    {stock_details}

    <div class="footer">
        量化选股系统 v4 | 缠论笔结构分析 | Plotly 可视化
    </div>
</body>
</html>"""

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)

    logger.info("HTML 报告已生成: %s", output_path)
    return output_path
