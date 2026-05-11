"""股票列表获取模块

支持 A股（baostock）、港股（港交所官方 Excel）、美股（GitHub JSON）。
"""

from __future__ import annotations

import json
import logging

import pandas as pd
import requests

logger = logging.getLogger(__name__)

# ── 兜底股票池 ──────────────────────────────────────────────────

HK_FALLBACK: list[tuple[str, str]] = [
    ("00700", "腾讯控股"), ("09988", "阿里巴巴"), ("03690", "美团"), ("01024", "快手"),
    ("09618", "京东"), ("09888", "百度"), ("09999", "网易"), ("01810", "小米集团"),
    ("02015", "理想汽车"), ("09868", "小鹏汽车"), ("00175", "吉利汽车"), ("02238", "广汽集团"),
    ("02020", "安踏体育"), ("06862", "海底捞"), ("02319", "蒙牛乳业"), ("00291", "华润啤酒"),
    ("09961", "携程集团"), ("01929", "周大福"), ("02313", "申洲国际"), ("01368", "特步国际"),
    ("02318", "中国平安"), ("01299", "友邦保险"), ("02628", "中国人寿"), ("03968", "招商银行"),
    ("06030", "中信证券"), ("00939", "建设银行"), ("01398", "工商银行"), ("03988", "中国银行"),
    ("01288", "农业银行"), ("00005", "汇丰控股"), ("02388", "中银香港"), ("00011", "恒生银行"),
    ("00388", "香港交易所"), ("00941", "中国移动"), ("00728", "中国电信"), ("00762", "中国联通"),
    ("00883", "中国海洋石油"), ("00857", "中国石油股份"), ("00386", "中国石化"),
    ("00916", "龙源电力"), ("00836", "华润电力"), ("01816", "中广核电力"),
    ("01109", "华润置地"), ("00016", "新鸿基地产"), ("00012", "恒基地产"),
    ("01972", "太古地产"), ("00823", "领展房产基金"),
    ("02382", "舜宇光学"), ("00669", "创科实业"), ("00992", "联想集团"),
    ("01093", "石药集团"), ("02269", "药明生物"), ("06160", "百济神州"), ("01801", "信达生物"),
    ("01928", "金沙中国"), ("00027", "银河娱乐"), ("00020", "澳博控股"),
    ("01919", "中远海控"), ("00144", "招商局港口"), ("00316", "东方航空"),
]

US_FALLBACK: list[tuple[str, str]] = [
    ("AAPL", "Apple"), ("MSFT", "Microsoft"), ("NVDA", "NVIDIA"), ("GOOGL", "Alphabet"),
    ("AMZN", "Amazon"), ("META", "Meta"), ("TSLA", "Tesla"), ("AVGO", "Broadcom"),
    ("ORCL", "Oracle"), ("NFLX", "Netflix"), ("AMD", "AMD"), ("QCOM", "Qualcomm"),
    ("CRM", "Salesforce"), ("ADBE", "Adobe"), ("INTC", "Intel"), ("TXN", "Texas Instruments"),
    ("AMAT", "Applied Materials"), ("MU", "Micron"), ("NOW", "ServiceNow"), ("PLTR", "Palantir"),
    ("JPM", "JPMorgan"), ("BAC", "BofA"), ("GS", "Goldman"), ("WFC", "Wells Fargo"),
    ("MS", "Morgan Stanley"), ("V", "Visa"), ("MA", "Mastercard"), ("PYPL", "PayPal"),
    ("UNH", "UnitedHealth"), ("LLY", "Eli Lilly"), ("JNJ", "J&J"),
    ("PFE", "Pfizer"), ("ABBV", "AbbVie"), ("MRK", "Merck"),
    ("WMT", "Walmart"), ("COST", "Costco"), ("HD", "Home Depot"),
    ("MCD", "McDonald's"), ("SBUX", "Starbucks"), ("NKE", "Nike"),
    ("XOM", "Exxon"), ("CVX", "Chevron"), ("BA", "Boeing"), ("CAT", "Caterpillar"),
    ("TSM", "TSMC"), ("BABA", "Alibaba"), ("PDD", "Temu"),
    ("JD", "JD.com"), ("BIDU", "Baidu"), ("NIO", "NIO"), ("XPEV", "XPeng"), ("LI", "Li Auto"),
]


def _fetch_with_retry(url: str, timeout: int = 15, retries: int = 3) -> requests.Response:
    """带重试的 HTTP GET 请求。"""
    for attempt in range(retries):
        try:
            resp = requests.get(url, timeout=timeout)
            resp.raise_for_status()
            return resp
        except Exception as e:
            if attempt == retries - 1:
                raise
            logger.warning("请求失败（第 %d 次），重试中: %s", attempt + 1, e)
    raise RuntimeError("请求失败")


def get_stock_list(market: str, timeout: int = 15) -> list[tuple[str, str]]:
    """
    获取指定市场的全市场股票列表。

    Parameters
    ----------
    market : str
        'A股' / '港股' / '美股'
    timeout : int
        HTTP 请求超时秒数。

    Returns
    -------
    list[tuple[str, str]]
        [(代码, 名称), ...]
    """
    logger.info("获取 [%s] 全市场列表...", market)

    if market == "美股":
        return _get_us_list(timeout)
    elif market == "港股":
        return _get_hk_list(timeout)
    elif market == "A股":
        return _get_a_list()
    else:
        raise ValueError(f"不支持的市场: {market}")


def _get_us_list(timeout: int) -> list[tuple[str, str]]:
    """从 GitHub 获取美股列表（NASDAQ + NYSE）。"""
    try:
        nasdaq_url = "https://raw.githubusercontent.com/rreichel3/US-Stock-Symbols/main/nasdaq/nasdaq_full_tickers.json"
        nyse_url = "https://raw.githubusercontent.com/rreichel3/US-Stock-Symbols/main/nyse/nyse_full_tickers.json"

        nasdaq = json.loads(_fetch_with_retry(nasdaq_url, timeout).content)
        nyse = json.loads(_fetch_with_retry(nyse_url, timeout).content)

        seen: set[str] = set()
        result: list[tuple[str, str]] = []
        for item in nasdaq + nyse:
            sym = item.get("symbol", "").strip()
            name = item.get("name", "").strip()
            if sym and name and sym not in seen and sym.isalpha() and len(sym) <= 5:
                result.append((sym, name))
                seen.add(sym)

        logger.info("GitHub 获取到 %d 只美股", len(result))
        return result
    except Exception as e:
        logger.warning("美股列表获取失败(%s)，使用静态池 (%d 只)", e, len(US_FALLBACK))
        return US_FALLBACK


def _get_hk_list(timeout: int) -> list[tuple[str, str]]:
    """从港交所官方 Excel 获取港股列表。"""
    try:
        url = "https://www.hkex.com.hk/eng/services/trading/securities/securitieslists/ListOfSecurities.xlsx"
        content = _fetch_with_retry(url, timeout).content

        import io
        df = pd.read_excel(io.BytesIO(content), skiprows=2)
        df.columns = df.columns.str.strip()

        code_col = next(c for c in df.columns if "code" in str(c).lower())
        name_col = next(c for c in df.columns if "name" in str(c).lower())
        type_col = next(
            (c for c in df.columns if "category" in str(c).lower() or "type" in str(c).lower()),
            None,
        )

        df = df.dropna(subset=[code_col, name_col])
        if type_col:
            df = df[df[type_col].astype(str).str.contains("Equity", case=False, na=False)]
        df = df[df[code_col].astype(str).str.match(r"^\d+$")]

        result = list(zip(df[code_col].astype(str).str.zfill(5), df[name_col]))
        logger.info("HKEX 获取到 %d 只港股", len(result))
        return result
    except Exception as e:
        logger.warning("港股列表获取失败(%s)，使用静态池 (%d 只)", e, len(HK_FALLBACK))
        return HK_FALLBACK


def _get_a_list() -> list[tuple[str, str]]:
    """从 baostock 获取 A 股列表。"""
    try:
        import baostock as bs
        lg = bs.login()
        if lg.error_code != "0":
            raise RuntimeError(f"baostock 登录失败: {lg.error_msg}")
        rs = bs.query_stock_basic()
        df = rs.get_data()
        bs.logout()

        df = df[(df["type"] == "1") & (df["status"] == "1")]
        df["clean_code"] = df["code"].str.split(".").str[1]
        result = list(zip(df["clean_code"], df["code_name"]))
        logger.info("baostock 获取到 %d 只 A股", len(result))
        return result
    except Exception as e:
        logger.warning("A股列表获取失败: %s", e)
        return []
