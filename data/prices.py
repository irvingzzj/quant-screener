"""批量价格下载 + 粗筛模块

优化点：
- 批量下载替代逐只请求
- 市值检查移到批量下载后统一处理
- 分批下载带进度报告
"""

from __future__ import annotations

import logging
from typing import Callable

import pandas as pd
import yfinance as yf

logger = logging.getLogger(__name__)


def to_yfinance_code(code: str, market: str) -> str:
    """将本地代码转换为 yfinance 格式。"""
    if market == "A股":
        return code + ".SS" if code.startswith("6") else code + ".SZ"
    elif market == "港股":
        return code.lstrip("0").zfill(4) + ".HK"
    return code


def get_price_data(
    code: str,
    market: str,
    start_date: str,
    interval: str = "1d",
) -> pd.DataFrame | None:
    """
    获取单只股票价格数据。

    Parameters
    ----------
    code : str
        本地股票代码。
    market : str
        'A股' / '港股' / '美股'。
    start_date : str
        数据起始日期，如 '2023-01-01'。
    interval : str
        '1d' = 日线, '1wk' = 周线。

    Returns
    -------
    pd.DataFrame | None
        包含 Open, High, Low, Close, Volume 的 DataFrame，失败返回 None。
    """
    try:
        df = yf.Ticker(to_yfinance_code(code, market)).history(
            start=start_date, interval=interval, auto_adjust=True,
        )
        if df.empty or len(df) < 10:
            return None
        df.index = pd.to_datetime(df.index).tz_localize(None)
        return df[["Open", "High", "Low", "Close", "Volume"]].dropna()
    except Exception as e:
        logger.debug("获取 %s 价格失败: %s", code, e)
        return None


def batch_download_prices(
    codes: list[str],
    market: str,
    start_date: str,
    batch_size: int = 100,
    progress_callback: Callable | None = None,
) -> dict[str, pd.DataFrame]:
    """
    分批批量下载日线数据。

    Parameters
    ----------
    codes : list[str]
        股票代码列表。
    market : str
        市场标识。
    start_date : str
        数据起始日期。
    batch_size : int
        每批下载数量。
    progress_callback : Callable | None
        进度回调函数，参数为 (current_batch, total_batches, valid_count)。

    Returns
    -------
    dict[str, pd.DataFrame]
        {代码: DataFrame}
    """
    yf_codes = [to_yfinance_code(c, market) for c in codes]
    code_map = dict(zip(yf_codes, codes))
    all_data: dict[str, pd.DataFrame] = {}
    n_batches = (len(yf_codes) + batch_size - 1) // batch_size

    logger.info("分 %d 批下载（每批 %d 只）...", n_batches, batch_size)

    for i in range(n_batches):
        batch = yf_codes[i * batch_size : (i + 1) * batch_size]
        batch_num = i + 1

        try:
            raw = yf.download(
                tickers=batch, start=start_date,
                auto_adjust=True, progress=False, group_by="ticker",
            )
            for yf_code in batch:
                try:
                    if len(batch) == 1:
                        df = raw.copy()
                    else:
                        df = raw[yf_code].copy()
                    df = df[["Open", "High", "Low", "Close", "Volume"]].dropna()
                    df.index = pd.to_datetime(df.index).tz_localize(None)
                    if len(df) >= 70:  # 足够计算 MA60 + 余量
                        all_data[code_map[yf_code]] = df
                except Exception:
                    continue
        except Exception as e:
            logger.warning("第 %d 批下载失败: %s", batch_num, e)

        if progress_callback:
            progress_callback(batch_num, n_batches, len(all_data))
        elif batch_num % 5 == 0 or batch_num == n_batches:
            logger.info("进度: %d/%d 批 | 有效: %d 只", batch_num, n_batches, len(all_data))

    return all_data


def prefilter_stocks(
    price_data: dict[str, pd.DataFrame],
    codes: list[str],
    market: str,
    min_close: float | None = 1.0,
    min_avg_volume: float | None = 100.0,
    min_market_cap: float | None = 20.0,
    max_market_cap: float | None = None,
) -> tuple[list[str], dict[str, dict]]:
    """
    粗筛：价格、成交量、市值。

    Parameters
    ----------
    price_data : dict
        {代码: DataFrame}
    codes : list[str]
        待筛选代码列表。
    market : str
        市场标识。

    Returns
    -------
    tuple[list[str], dict[str, dict]]
        (通过筛选的代码列表, 所有代码的市值信息)
    """
    passed: list[str] = []
    failed_reasons: dict[str, str] = {}
    cap_info: dict[str, float] = {}  # {code: market_cap_in_yi}

    for code in codes:
        df = price_data.get(code)
        if df is None:
            failed_reasons[code] = "无价格数据"
            continue

        latest_close = df["Close"].iloc[-1]

        # 价格过滤
        if min_close and latest_close < min_close:
            failed_reasons[code] = f"价格 {latest_close:.2f} < {min_close}"
            continue

        # 成交量过滤
        if min_avg_volume:
            avg_vol = df["Volume"].tail(20).mean() / 10000  # 万股
            if avg_vol < min_avg_volume:
                failed_reasons[code] = f"日均量 {avg_vol:.0f}万股 < {min_avg_volume}万股"
                continue

        # 市值过滤（需要逐只获取，但只有通过了价格/成交量检查的才需要）
        if min_market_cap or max_market_cap:
            try:
                ticker = yf.Ticker(to_yfinance_code(code, market))
                cap = ticker.fast_info.market_cap
                if cap:
                    cap_yi = cap / 1e8
                    cap_info[code] = cap_yi
                    if min_market_cap and cap_yi < min_market_cap:
                        failed_reasons[code] = f"市值 {cap_yi:.0f}亿 < {min_market_cap}亿"
                        continue
                    if max_market_cap and cap_yi > max_market_cap:
                        failed_reasons[code] = f"市值 {cap_yi:.0f}亿 > {max_market_cap}亿"
                        continue
            except Exception:
                pass  # 市值获取失败不作为淘汰条件

        passed.append(code)

    logger.info(
        "粗筛完成: 通过 %d | 淘汰 %d (价格/量 %d, 市值 %d)",
        len(passed), len(codes) - len(passed),
        sum(1 for v in failed_reasons.values() if "价格" in v or "日均量" in v),
        sum(1 for v in failed_reasons.values() if "市值" in v),
    )

    return passed, cap_info
