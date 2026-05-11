"""缠论 — 分型识别

在包含处理后的独立 K 线中识别顶底分型。

缠论严格定义：
  顶分型：中间K high 是三根中最高，low 也是三根中最高
  底分型：中间K low  是三根中最低，high 也是三根中最低

使用严格不等号（> / <），等于的情况不算分型。
"""

from __future__ import annotations

from chan.types import Bar, Fractal


def find_fractals(bars: list[Bar]) -> list[Fractal]:
    """
    在独立 K 线序列中识别所有顶底分型。

    Parameters
    ----------
    bars : list[Bar]
        经过包含处理后的独立 K 线序列。

    Returns
    -------
    list[Fractal]
        按时间顺序排列的分型列表。
    """
    if len(bars) < 3:
        return []

    fractals: list[Fractal] = []

    for i in range(1, len(bars) - 1):
        left, mid, right = bars[i - 1], bars[i], bars[i + 1]

        is_top = (
            mid.high > left.high
            and mid.high > right.high
            and mid.low > left.low
            and mid.low > right.low
        )

        is_bottom = (
            mid.low < left.low
            and mid.low < right.low
            and mid.high < left.high
            and mid.high < right.high
        )

        if is_top:
            fractals.append(Fractal(
                type="top",
                price=mid.high,
                date=mid.date,
                index=mid.index,
                bar=mid,
            ))
        elif is_bottom:
            fractals.append(Fractal(
                type="bottom",
                price=mid.low,
                date=mid.date,
                index=mid.index,
                bar=mid,
            ))

    return fractals
