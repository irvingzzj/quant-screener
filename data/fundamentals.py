"""基本面数据模块

通过 yfinance 获取市值、PE/PB、营收、利润、毛利率等。
"""

from __future__ import annotations

import logging

import yfinance as yf

from data.prices import to_yfinance_code

logger = logging.getLogger(__name__)


def _fmt_large(v: float | int | None) -> str:
    """格式化大数字。"""
    if not v or not isinstance(v, (int, float)):
        return "N/A"
    v = float(v)
    if v >= 1e12:
        return f"{v / 1e12:.2f} T"
    if v >= 1e8:
        return f"{v / 1e8:.2f} 亿"
    if v >= 1e6:
        return f"{v / 1e6:.2f} M"
    return f"{v:,.0f}"


def _fmt_pct(v: float | None) -> str:
    """格式化百分比。"""
    if not v or not isinstance(v, (int, float)):
        return "N/A"
    return f"{v * 100:.2f}%"


def get_fundamentals(code: str, market: str) -> dict:
    """
    获取单只股票的基本面数据。

    Parameters
    ----------
    code : str
        本地股票代码。
    market : str
        'A股' / '港股' / '美股'。

    Returns
    -------
    dict
        基本面数据字典。
    """
    try:
        info = yf.Ticker(to_yfinance_code(code, market)).info

        return {
            "公司全称": info.get("longName", "N/A"),
            "所属行业": info.get("industry", "N/A"),
            "所属板块": info.get("sector", "N/A"),
            "市值": _fmt_large(info.get("marketCap")),
            "市盈率 TTM": round(info.get("trailingPE") or 0, 2) or "N/A",
            "预期市盈率": round(info.get("forwardPE") or 0, 2) or "N/A",
            "市净率 PB": round(info.get("priceToBook") or 0, 2) or "N/A",
            "股息率": _fmt_pct(info.get("dividendYield")),
            "总营收": _fmt_large(info.get("totalRevenue")),
            "净利润": _fmt_large(info.get("netIncomeToCommon")),
            "毛利率": _fmt_pct(info.get("grossMargins")),
            "净利率": _fmt_pct(info.get("profitMargins")),
            "52周最高": info.get("fiftyTwoWeekHigh", "N/A"),
            "52周最低": info.get("fiftyTwoWeekLow", "N/A"),
            "分析师目标价": info.get("targetMeanPrice", "N/A"),
            "公司简介": info.get("longBusinessSummary", "N/A"),
        }
    except Exception as e:
        logger.warning("获取 %s 基本面失败: %s", code, e)
        return {"错误": str(e)}
