"""量化选股系统 v4 — Streamlit 主应用

功能：
- Sidebar 配置：市场、策略、筛选条件
- 扫描流程：列表获取 → 批量下载 → 粗筛 → 策略筛选
- 结果展示：数据表格 + K线图 + 基本面
- 导出：Excel / HTML 报告
"""

from __future__ import annotations

import io
import logging
import time
from dataclasses import asdict
from datetime import datetime

import numpy as np
import pandas as pd
import streamlit as st

from config import AppConfig, MarketConfig, FilterConfig, ChanConfig, StrategyConfig
from data.sources import get_stock_list
from data.prices import batch_download_prices, prefilter_stocks
from data.fundamentals import get_fundamentals
from strategies import run_strategies, StockSignal
from strategies.base import calculate_ma
from visualization.kline import build_kline_figure
from visualization.report import generate_html_report
from export.excel import export_to_excel

# ── 页面配置 ────────────────────────────────────────────────────

st.set_page_config(
    page_title="量化选股系统 v4",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# 自定义 CSS
st.markdown("""<style>
    .block-container { padding-top: 2rem; }
    section[data-testid="stSidebar"] { background: #1a1d23; }
    div[data-testid="stMetric"] { background: #1a1d23; border-radius: 8px; padding: 12px; }
</style>""", unsafe_allow_html=True)


# ── 日志配置 ────────────────────────────────────────────────────

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


# ── Sidebar 配置 ────────────────────────────────────────────────

def build_config_from_sidebar() -> AppConfig:
    """从 Streamlit Sidebar 构建配置对象。"""
    with st.sidebar:
        st.header("⚙️ 配置")

        # 市场
        market = st.selectbox("市场", ["港股", "A股", "美股"], index=0)

        # 数据范围
        start_date = st.text_input("日线起始日期", "2023-01-01")
        test_count = st.number_input("扫描数量（0=全市场）", min_value=0, max_value=9999, value=0, step=10)

        st.divider()
        st.subheader("策略选择")

        ma_bullish = st.checkbox("均线多头排列", value=False)
        weekly_fractal = st.checkbox("周线底分型（缠论）", value=True)

        st.divider()
        st.subheader("缠论参数")
        min_gap = st.slider("笔最小K线间隔", min_value=3, max_value=8, value=4, help="两分型间的最小独立K线数")
        min_stroke_pct = st.slider("笔最小幅度 (%)", min_value=0.0, max_value=10.0, value=2.0, step=0.5)
        fractal_max_rise = st.slider("底分型最大涨幅 (%)", min_value=5.0, max_value=50.0, value=20.0, step=5.0)

        st.divider()
        st.subheader("粗筛条件")
        min_cap = st.number_input("最小市值（亿）", min_value=0.0, max_value=99999.0, value=20.0, step=5.0)
        max_cap = st.number_input("最大市值（亿）", min_value=0.0, max_value=99999.0, value=0.0, step=100.0,
                                   help="0 = 不限制")
        min_vol = st.number_input("最小日均成交量（万股）", min_value=0.0, max_value=99999.0, value=100.0, step=50.0)
        min_close = st.number_input("最低收盘价", min_value=0.0, max_value=9999.0, value=1.0, step=0.5)

    return AppConfig(
        market=MarketConfig(
            market=market,
            start_date=start_date,
            ma_periods=[5, 10, 20, 60],
        ),
        filter=FilterConfig(
            min_market_cap=min_cap if min_cap > 0 else None,
            max_market_cap=max_cap if max_cap > 0 else None,
            min_avg_volume=min_vol if min_vol > 0 else None,
            min_close=min_close if min_close > 0 else None,
        ),
        chan=ChanConfig(
            min_gap=min_gap,
            min_stroke_pct=min_stroke_pct / 100,
            fractal_max_rise=fractal_max_rise / 100,
        ),
        strategy=StrategyConfig(
            ma_bullish=ma_bullish,
            weekly_fractal=weekly_fractal,
        ),
        test_count=test_count if test_count > 0 else None,
    )


# ── 扫描流程 ────────────────────────────────────────────────────

def run_screening(config: AppConfig) -> list[StockSignal]:
    """执行完整的选股扫描流程。"""
    t0 = time.time()
    active = config.strategy.active_names

    logger.info("=" * 60)
    logger.info("量化选股系统 v4 启动")
    logger.info("市场: %s | 策略: %s | 数据起始: %s", config.market.market, active, config.market.start_date)

    # 1. 获取股票列表
    with st.status("📥 获取股票列表...", expanded=True) as status:
        stock_list = get_stock_list(config.market.market, config.request_timeout)
        if not stock_list:
            st.error("无法获取股票列表")
            return []
        if config.test_count:
            stock_list = stock_list[:config.test_count]
        codes = [c for c, _ in stock_list]
        names = {c: n for c, n in stock_list}
        status.update(label=f"✅ 获取到 {len(codes)} 只股票", state="complete")

    # 2. 批量下载
    progress_bar = st.progress(0, text="📥 批量下载日线数据...")

    def on_progress(batch_num, n_batches, valid_count):
        progress_bar.progress(
            batch_num / n_batches,
            text=f"📥 下载进度: {batch_num}/{n_batches} 批 | 有效: {valid_count} 只",
        )

    price_data = batch_download_prices(
        codes, config.market.market, config.market.start_date,
        batch_size=config.batch_size, progress_callback=on_progress,
    )
    progress_bar.progress(1.0, text=f"✅ 下载完成，有效 {len(price_data)} 只")

    # 3. 粗筛
    with st.status("🔍 粗筛：价格/成交量/市值...", expanded=True) as status:
        passed_codes, _ = prefilter_stocks(
            price_data, codes, config.market.market,
            min_close=config.filter.min_close,
            min_avg_volume=config.filter.min_avg_volume,
            min_market_cap=config.filter.min_market_cap,
            max_market_cap=config.filter.max_market_cap,
        )
        eliminated = len(codes) - len(passed_codes)
        status.update(label=f"✅ 通过: {len(passed_codes)} | 淘汰: {eliminated}", state="complete")

    # 4. 策略筛选
    progress_bar2 = st.progress(0, text="📐 策略筛选...")
    selected: list[StockSignal] = []

    for idx, code in enumerate(passed_codes):
        if idx % 50 == 0:
            progress_bar2.progress(
                idx / len(passed_codes),
                text=f"📐 策略筛选: {idx}/{len(passed_codes)} | 已选中: {len(selected)} 只",
            )

        df = price_data.get(code)
        if df is None:
            continue

        passed, results = run_strategies(code, config.market.market, df, config)
        if not passed:
            continue

        df_ma = calculate_ma(df, config.market.ma_periods)
        latest = df_ma.iloc[-1]
        selected.append(StockSignal(
            code=code,
            name=names.get(code, code),
            close=latest["Close"],
            ma_values={p: latest[f"MA{p}"] for p in config.market.ma_periods},
            strategy_results=results,
            df=df_ma,
        ))

    progress_bar2.progress(1.0, text=f"✅ 筛选完成，选中 {len(selected)} 只")

    elapsed = time.time() - t0
    logger.info("扫描完成！耗时 %.1f 分钟 | 选中 %d 只", elapsed / 60, len(selected))

    return selected


# ── 主程序 ──────────────────────────────────────────────────────

def main():
    config = build_config_from_sidebar()

    # 检查是否启用了策略
    if not config.strategy.active_names:
        st.sidebar.warning("⚠️ 请至少启用一个策略")
        st.info("请在左侧 Sidebar 中勾选至少一个策略，然后点击「开始扫描」。")
        return

    # 标题
    st.title("📊 量化选股系统 v4")
    st.caption(f"市场: **{config.market.market}** | 策略: **{', '.join(config.strategy.active_names)}**")

    # 扫描按钮
    if st.button("🚀 开始扫描", type="primary", use_container_width=True):
        with st.spinner("扫描中..."):
            selected = run_screening(config)
            st.session_state["selected"] = selected
            st.session_state["config"] = config

    # 展示结果
    selected: list[StockSignal] | None = st.session_state.get("selected")

    if not selected:
        st.info("👆 点击「开始扫描」运行选股程序")
        return

    # ── 汇总指标 ────────────────────────────────────────────

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("选中股票", f"{len(selected)} 只")
    with col2:
        st.metric("市场", config.market.market)
    with col3:
        st.metric("策略", ", ".join(config.strategy.active_names))

    # ── 结果表格 ────────────────────────────────────────────

    st.subheader("📋 选股结果")

    # 构建表格数据
    table_data = []
    for s in selected:
        row = {
            "代码": s.code,
            "名称": s.name,
            "收盘价": round(s.close, 2),
        }
        for p in sorted(s.ma_values.keys()):
            val = s.ma_values[p]
            row[f"MA{p}"] = round(val, 2) if not np.isnan(val) else None
        row["策略说明"] = " | ".join(r.desc for r in s.strategy_results)
        table_data.append(row)

    df_table = pd.DataFrame(table_data)
    st.dataframe(
        df_table,
        use_container_width=True,
        hide_index=True,
        column_config={
            "策略说明": st.column_config.TextColumn("策略说明", width="large"),
        },
    )

    # ── 股票详情查看 ────────────────────────────────────────

    st.subheader("📈 K线图表 & 基本面")

    col_left, col_right = st.columns([1, 2])

    with col_left:
        # 股票选择
        options = [f"{i+1}. {s.code}  {s.name}" for i, s in enumerate(selected)]
        selected_idx = st.selectbox("选择股票", range(len(options)), format_func=lambda i: options[i])

        # 是否聚焦底分型
        focus = st.checkbox("聚焦底分型区域", value=True)

    s = selected[selected_idx]

    # 策略说明
    for r in s.strategy_results:
        st.markdown(f"✅ **[{getattr(r, 'strategy', '')}]** {r.desc}")

    # K线图
    fractal_info = None
    for r in s.strategy_results:
        if r.extra:
            fractal_info = r.extra
            break

    fig = build_kline_figure(
        s.df, s.code, s.name,
        ma_periods=config.market.ma_periods,
        fractal_info=fractal_info,
        focus_fractal=focus,
    )
    st.plotly_chart(fig, use_container_width=True)

    # ── 基本面 ──────────────────────────────────────────────

    with st.expander("📋 基本面数据"):
        fund = get_fundamentals(s.code, config.market.market)
        if "错误" in fund:
            st.error(fund["错误"])
        else:
            fund_df = pd.DataFrame(
                [(k, v) for k, v in fund.items() if k not in ("公司全称", "公司简介", "错误")],
                columns=["指标", "值"],
            )
            st.dataframe(fund_df, use_container_width=True, hide_index=True)
            summary = fund.get("公司简介", "")
            if summary and summary != "N/A":
                st.markdown(f"**📌 公司简介：** {summary[:500]}")

    # ── 导出 ────────────────────────────────────────────────

    st.divider()
    st.subheader("💾 导出")

    col_excel, col_html = st.columns(2)

    with col_excel:
        if st.button("📥 导出 Excel", use_container_width=True):
            buf = export_to_excel(selected, config)
            st.download_button(
                label="💾 下载 Excel 文件",
                data=buf,
                file_name=f"选股结果_{config.market.market}_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )

    with col_html:
        if st.button("📄 生成 HTML 报告", use_container_width=True):
            output_path = f"选股报告_{config.market.market}_{datetime.now().strftime('%Y%m%d_%H%M')}.html"
            path = generate_html_report(selected, config, output_path)
            with open(path, "rb") as f:
                st.download_button(
                    label="💾 下载 HTML 报告",
                    data=f,
                    file_name=path,
                    mime="text/html",
                    use_container_width=True,
                )


if __name__ == "__main__":
    main()
