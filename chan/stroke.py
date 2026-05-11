"""缠论 — 笔构建（重写版）

核心修复：
1. 反向分型距离不足时，回溯替换序列中更早的有效分型，而非直接丢弃
2. 加入笔幅度过滤（min_stroke_pct），过滤噪音笔
3. 支持配置 min_gap 和最小笔幅度

规则：
  - 相邻分型必须顶底交替（同向取极值保留）
  - 两分型的独立K线 index 差 >= min_gap（含端点共 min_gap+1 根）
  - 笔的涨跌幅绝对值 >= min_stroke_pct
"""

from __future__ import annotations

import logging
from chan.types import Fractal, StrokePoint, Stroke
from chan.inclusion import process_inclusion
from chan.fractal import find_fractals

logger = logging.getLogger(__name__)


def _merge_same_direction(fractals: list[Fractal]) -> list[Fractal]:
    """
    同向合并：相邻同向分型保留极值。

    例如连续两个顶分型，保留更高的那个。
    """
    if not fractals:
        return []

    cleaned: list[Fractal] = [fractals[0]]
    for f in fractals[1:]:
        last = cleaned[-1]
        if f.type == last.type:
            # 顶分型取更高，底分型取更低
            if f.type == "top" and f.price > last.price:
                cleaned[-1] = f
            elif f.type == "bottom" and f.price < last.price:
                cleaned[-1] = f
        else:
            cleaned.append(f)
    return cleaned


def _filter_by_distance(
    fractals: list[Fractal],
    min_gap: int,
) -> list[Fractal]:
    """
    距离过滤 + 回溯替换（核心修复）。

    原始逻辑问题：当新分型与最后一个有效分型距离不足时，直接丢弃新分型。
    修复后：回溯检查是否可以用新分型替换序列中更早的同向分型，保持交替结构。

    Parameters
    ----------
    fractals : list[Fractal]
        经过同向合并后的分型列表。
    min_gap : int
        两分型之间的最小独立K线数（不含端点）。

    Returns
    -------
    list[Fractal]
        通过距离过滤的有效分型列表。
    """
    if not fractals:
        return []

    valid: list[Fractal] = [fractals[0]]

    for f in fractals[1:]:
        last = valid[-1]

        # 距离足够，直接加入
        if f.index - last.index >= min_gap:
            valid.append(f)
            continue

        # 距离不足，需要处理
        if f.type == last.type:
            # 同向：保留极值
            if f.type == "top" and f.price > last.price:
                valid[-1] = f
            elif f.type == "bottom" and f.price < last.price:
                valid[-1] = f
            # 否则保持不变
        else:
            # 反向但距离不足 — 核心修复点
            # 尝试回溯：用新分型替换序列中更早的同向分型
            replaced = False
            # 从倒数第二个开始往前找同向分型
            for j in range(len(valid) - 2, -1, -1):
                if valid[j].type == f.type:
                    # 检查替换后能否满足距离要求
                    if j > 0 and f.index - valid[j - 1].index >= min_gap:
                        # 检查与下一个（原 valid[j+1]）的距离
                        if j + 1 < len(valid) and valid[j + 1].index - f.index >= min_gap:
                            valid[j] = f
                            # 替换后可能需要重新验证后续分型的有效性
                            # 简化处理：截断到替换点，后续分型会在下一轮重新验证
                            valid = valid[:j + 1]
                            replaced = True
                            break
            if not replaced:
                # 无法回溯替换，保持不变（丢弃新分型）
                pass

    return valid


def _filter_by_amplitude(
    points: list[Fractal],
    min_stroke_pct: float,
) -> list[Fractal]:
    """
    笔幅度过滤：相邻分型之间的涨跌幅绝对值 >= min_stroke_pct。

    Parameters
    ----------
    points : list[Fractal]
        经过距离过滤的有效分型列表。
    min_stroke_pct : float
        最小笔涨跌幅（如 0.02 = 2%）。

    Returns
    -------
    list[Fractal]
        去除噪音笔后的有效分型列表。
    """
    if len(points) < 2 or min_stroke_pct <= 0:
        return points

    filtered: list[Fractal] = [points[0]]

    for f in points[1:]:
        last = filtered[-1]
        if last.price == 0:
            filtered.append(f)
            continue

        pct = abs(f.price - last.price) / abs(last.price)
        if pct >= min_stroke_pct:
            filtered.append(f)
        else:
            # 幅度不足：如果同向，保留极值
            if f.type == last.type:
                if f.type == "top" and f.price > last.price:
                    filtered[-1] = f
                elif f.type == "bottom" and f.price < last.price:
                    filtered[-1] = f

    return filtered


def fractal_to_stroke_point(f: Fractal) -> StrokePoint:
    """将 Fractal 转换为 StrokePoint。"""
    return StrokePoint(
        type=f.type,
        price=f.price,
        date=f.date,
        index=f.index,
        bar=f.bar,
    )


def build_strokes(
    fractals: list[Fractal],
    min_gap: int = 4,
    min_stroke_pct: float = 0.02,
) -> list[Stroke]:
    """
    从分型列表构建笔序列。

    Parameters
    ----------
    fractals : list[Fractal]
        原始分型列表（由 find_fractals 返回）。
    min_gap : int
        两分型间的最小独立K线数（默认 4，即含端点共 5 根）。
    min_stroke_pct : float
        笔的最小涨跌幅比例（默认 0.02 = 2%）。

    Returns
    -------
    list[Stroke]
        笔序列，每笔包含起止 StrokePoint。
    """
    if len(fractals) < 2:
        return []

    # 步骤1：同向合并
    merged = _merge_same_direction(fractals)

    # 步骤2：距离过滤（含回溯替换）
    dist_filtered = _filter_by_distance(merged, min_gap)

    # 步骤3：笔幅度过滤
    amp_filtered = _filter_by_amplitude(dist_filtered, min_stroke_pct)

    # 步骤4：转为 StrokePoint 并构建笔
    points = [fractal_to_stroke_point(f) for f in amp_filtered]
    strokes: list[Stroke] = []
    for i in range(len(points) - 1):
        strokes.append(Stroke(start=points[i], end=points[i + 1]))

    logger.debug(
        "笔构建完成：分型 %d → 同向合并 %d → 距离过滤 %d → 幅度过滤 %d → 笔 %d",
        len(fractals), len(merged), len(dist_filtered),
        len(amp_filtered), len(strokes),
    )

    return strokes


def get_stroke_points(
    fractals: list[Fractal],
    min_gap: int = 4,
    min_stroke_pct: float = 0.02,
) -> list[StrokePoint]:
    """
    获取有效笔节点列表（用于策略判断和可视化标注）。

    Parameters
    ----------
    fractals : list[Fractal]
        原始分型列表。
    min_gap : int
        最小K线间隔。
    min_stroke_pct : float
        最小笔幅度。

    Returns
    -------
    list[StrokePoint]
        有效笔节点序列。
    """
    if len(fractals) < 2:
        return []

    merged = _merge_same_direction(fractals)
    dist_filtered = _filter_by_distance(merged, min_gap)
    amp_filtered = _filter_by_amplitude(dist_filtered, min_stroke_pct)

    return [fractal_to_stroke_point(f) for f in amp_filtered]


def analyze_weekly_structure(
    bars: list[Bar],
    min_gap: int = 4,
    min_stroke_pct: float = 0.02,
) -> dict:
    """
    分析周线结构，返回笔序列和关键分型点。

    Parameters
    ----------
    bars : list[Bar]
        经过包含处理的独立周K线。

    Returns
    -------
    dict
        {
            'strokes': list[Stroke],
            'points': list[StrokePoint],
            'fractals': list[Fractal],
        }
    """
    fractals = find_fractals(bars)
    strokes = build_strokes(fractals, min_gap=min_gap,
                            min_stroke_pct=min_stroke_pct)
    points = get_stroke_points(fractals, min_gap=min_gap,
                               min_stroke_pct=min_stroke_pct)

    return {
        "strokes": strokes,
        "points": points,
        "fractals": fractals,
    }
