# 量化选股系统 v4

基于 Python + Streamlit 的量化选股工具，支持 A股/港股/美股，内置缠论笔结构分析。

## 特性

- **多市场支持**：A股（baostock）、港股（港交所）、美股（GitHub JSON）
- **选股策略**：均线多头排列、缠论周线底分型、自定义策略
- **缠论模块**：完整的包含处理→分型识别→笔构建流程
- **技术指标**：均线（MA5/10/20/60）、MACD
- **可视化**：Plotly 交互式K线图 + 缠论笔结构标注
- **导出**：Excel (.xlsx) + HTML 报告
- **交互式配置**：Streamlit Sidebar 实时调整参数

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 本地运行

```bash
streamlit run app.py
```

浏览器访问 http://localhost:8501

### 3. 云端部署（Streamlit Cloud）

1. 将项目推送到 GitHub
2. 访问 https://share.streamlit.io
3. 连接 GitHub 仓库，选择项目目录
4. Streamlit Cloud 会自动安装 requirements.txt 并启动

## 项目结构

```
quant_screener_v4/
├── app.py                  # Streamlit 主入口
├── config.py               # 配置管理
├── data/                   # 数据获取模块
│   ├── sources.py          # 股票列表
│   ├── prices.py           # 价格下载 + 粗筛
│   └── fundamentals.py     # 基本面数据
├── strategies/             # 选股策略
│   ├── base.py             # 基类 + 工具函数
│   ├── ma_bullish.py       # 均线多头排列
│   ├── weekly_fractal.py   # 缠论周线底分型
│   └── custom.py           # 自定义策略（占位）
├── chan/                   # 缠论模块
│   ├── types.py            # 数据类型
│   ├── inclusion.py        # 包含处理
│   ├── fractal.py          # 分型识别
│   └── stroke.py           # 笔构建
├── visualization/          # 可视化
│   ├── kline.py            # K线图
│   └── report.py           # HTML 报告
├── export/
│   └── excel.py            # Excel 导出
└── requirements.txt
```

## 添加自定义策略

1. 在 `strategies/custom.py` 中实现 `strategy_custom()` 函数
2. 在 `strategies/__init__.py` 的 `STRATEGY_REGISTRY` 中注册
3. 在 `config.py` 的 `StrategyConfig` 中添加开关
4. 在 `app.py` 的 Sidebar 中添加复选框
