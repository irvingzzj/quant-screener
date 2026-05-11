"""Excel 导出模块

将选股结果导出为格式化的 Excel 文件。
"""

from __future__ import annotations

import io
import logging
from datetime import datetime

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter

from config import AppConfig

logger = logging.getLogger(__name__)


def export_to_excel(stocks: list, config: AppConfig) -> io.BytesIO:
    """
    将选股结果导出为 Excel 文件（BytesIO）。

    Parameters
    ----------
    stocks : list
        StockSignal 对象列表。
    config : AppConfig
        全局配置。

    Returns
    -------
    io.BytesIO
        Excel 文件的字节流。
    """
    wb = Workbook()

    # ── Sheet 1: 选股结果 ──────────────────────────────────────
    ws1 = wb.active
    ws1.title = "选股结果"

    # 样式定义
    header_font = Font(bold=True, color="FFFFFF", size=11)
    header_fill = PatternFill(start_color="2F5496", end_color="2F5496", fill_type="solid")
    thin_border = Border(
        left=Side(style="thin", color="D0D0D0"),
        right=Side(style="thin", color="D0D0D0"),
        top=Side(style="thin", color="D0D0D0"),
        bottom=Side(style="thin", color="D0D0D0"),
    )

    # 标题行
    headers = ["#", "代码", "名称", "收盘价"]
    for p in sorted(stocks[0].ma_values.keys()) if stocks else []:
        headers.append(f"MA{p}")
    headers.append("策略说明")

    for col_idx, header in enumerate(headers, 1):
        cell = ws1.cell(row=1, column=col_idx, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center")
        cell.border = thin_border

    # 数据行
    for row_idx, s in enumerate(stocks, 2):
        data = [row_idx - 1, s.code, s.name, round(s.close, 2)]
        for p in sorted(s.ma_values.keys()):
            val = s.ma_values[p]
            data.append(round(val, 2) if val and val == val else "")
        data.append(" | ".join(r.desc for r in s.strategy_results))

        for col_idx, value in enumerate(data, 1):
            cell = ws1.cell(row=row_idx, column=col_idx, value=value)
            cell.border = thin_border
            if col_idx in (1, 4):
                cell.alignment = Alignment(horizontal="center")
            if col_idx == 4:
                cell.number_format = "0.00"

    # 自适应列宽
    col_widths = [6, 12, 16, 12] + [12] * len([p for p in sorted(stocks[0].ma_values.keys()) if stocks]) + [60]
    for i, width in enumerate(col_widths[:len(headers)], 1):
        ws1.column_dimensions[get_column_letter(i)].width = width

    # ── Sheet 2: 扫描配置 ─────────────────────────────────────
    ws2 = wb.create_sheet("扫描配置")
    ws2.cell(row=1, column=1, value="配置项").font = Font(bold=True)
    ws2.cell(row=1, column=2, value="值").font = Font(bold=True)

    config_items = [
        ("市场", config.market.market),
        ("数据起始日期", config.market.start_date),
        ("启用策略", ", ".join(config.strategy.active_names)),
        ("最小市值（亿）", config.filter.min_market_cap or "不限"),
        ("最大市值（亿）", config.filter.max_market_cap or "不限"),
        ("最小日均成交量（万股）", config.filter.min_avg_volume or "不限"),
        ("最低收盘价", config.filter.min_close or "不限"),
        ("缠论笔最小K线间隔", config.chan.min_gap),
        ("缠论笔最小幅度", f"{config.chan.min_stroke_pct * 100:.1f}%"),
        ("底分型最大涨幅", f"{config.chan.fractal_max_rise * 100:.1f}%"),
        ("扫描时间", datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
        ("选中数量", f"{len(stocks)} 只"),
    ]

    for row_idx, (key, value) in enumerate(config_items, 2):
        ws2.cell(row=row_idx, column=1, value=key).border = thin_border
        ws2.cell(row=row_idx, column=2, value=str(value)).border = thin_border

    ws2.column_dimensions["A"].width = 22
    ws2.column_dimensions["B"].width = 30

    # ── 保存到 BytesIO ───────────────────────────────────────
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    logger.info("Excel 导出完成，%d 只股票", len(stocks))
    return buf
