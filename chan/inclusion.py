"""缠论 — K 线包含处理

包含关系定义（缠论原文）：
  A 包含 B：A.high >= B.high AND A.low <= B.low

处理方向：
  上涨中（前一独立K高点上升）→ 取 max(high), max(low)
  下跌中（前一独立K高点下降）→ 取 min(high), min(low)
"""

from __future__ import annotations

import pandas as pd

from chan.types import Bar


def process_inclusion(df: pd.DataFrame) -> list[Bar]:
    """
    对日线/周线 DataFrame 做包含处理，返回独立 K 线列表。

    Parameters
    ----------
    df : pd.DataFrame
        必须包含 Open, High, Low, Close 列，index 为 DatetimeIndex。

    Returns
    -------
    list[Bar]
        经过包含处理后的独立 K 线序列。
    """
    records: list[Bar] = []
    for i in range(len(df)):
        records.append(Bar(
            date=df.index[i].to_pydatetime(),
            high=float(df["High"].iloc[i]),
            low=float(df["Low"].iloc[i]),
            open=float(df["Open"].iloc[i]),
            close=float(df["Close"].iloc[i]),
            index=i,
        ))

    if not records:
        return []

    # 逐步合并包含关系
    merged: list[Bar] = [records[0]]

    for cur in records[1:]:
        prev = merged[-1]

        # 判断包含关系
        p_contains_c = prev.high >= cur.high and prev.low <= cur.low
        c_contains_p = cur.high >= prev.high and cur.low <= prev.low

        if p_contains_c or c_contains_p:
            # 判断趋势方向：看前一个独立K线的高点
            if len(merged) >= 2:
                going_up = merged[-1].high >= merged[-2].high
            else:
                going_up = cur.close >= prev.close

            if going_up:
                # 上涨中：取高的更高、低的更高
                new_bar = Bar(
                    date=cur.date,
                    high=max(prev.high, cur.high),
                    low=max(prev.low, cur.low),
                    open=prev.open,
                    close=cur.close,
                    index=merged[-1].index,
                )
            else:
                # 下跌中：取高的更低、低的更低
                new_bar = Bar(
                    date=cur.date,
                    high=min(prev.high, cur.high),
                    low=min(prev.low, cur.low),
                    open=prev.open,
                    close=cur.close,
                    index=merged[-1].index,
                )
            merged[-1] = new_bar
        else:
            merged.append(cur)

    # 重新编号 index
    merged = [Bar(b.date, b.high, b.low, b.open, b.close, i)
              for i, b in enumerate(merged)]

    return merged
