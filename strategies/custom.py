"""自定义策略占位

在此文件中实现你的自定义选股策略。

模板：

    from strategies.base import StrategyResult, calculate_ma
    from config import AppConfig
    import pandas as pd


    def strategy_custom(code: str, market: str, df_daily: pd.DataFrame,
                        config: AppConfig, **kwargs) -> StrategyResult:
        '''
        你的自定义策略描述。

        Parameters
        ----------
        code : str - 股票代码
        market : str - 市场标识
        df_daily : pd.DataFrame - 日线数据
        config : AppConfig - 全局配置

        Returns
        -------
        StrategyResult
        '''
        # 在这里实现你的选股逻辑
        # ...

        return StrategyResult(passed=True/False, desc="说明文字", extra={})

注册步骤：
1. 在此文件中实现策略函数
2. 在 strategies/__init__.py 的 STRATEGY_REGISTRY 中注册
3. 在 config.py 的 StrategyConfig 中添加开关
4. 在 app.py 的 Sidebar 中添加复选框
"""

from strategies.base import StrategyResult
from config import AppConfig
import pandas as pd


def strategy_custom(
    code: str,
    market: str,
    df_daily: pd.DataFrame,
    config: AppConfig,
    **kwargs,
) -> StrategyResult:
    """自定义策略占位 — 尚未实现。"""
    return StrategyResult(False, "自定义策略尚未实现")
