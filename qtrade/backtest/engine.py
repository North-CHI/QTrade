"""
回测引擎 - 封装 Rqalpha 回测流程
"""
from typing import Optional, Union
from rqalpha import run as rqalpha_run
from rqalpha.environment import Environment

from qtrade.backtest.data_adapter import create_data_source
from qtrade.data.database import Database
from qtrade.strategy.base import StrategyBase
from qtrade.core.logger import setup_logger

logger = setup_logger()

# 保存原始 Environment.__init__
_original_env_init = Environment.__init__


def _strategy_to_code(strategy: StrategyBase) -> str:
    """将 StrategyBase 子类转换为 Rqalpha 策略代码字符串"""
    return """
def init(context):
    context._strategy = _STRATEGY_INSTANCE_
    context._strategy.init()
    context._bar_count = 0
    context._total_bars = _TOTAL_BARS_

def handle_bar(context, bar_dict):
    context._strategy.bind(context, bar_dict)
    context._strategy.on_bar(bar_dict)
    context._bar_count += 1
    if hasattr(_builtins_, '_BT_PROGRESS_FN_') and _builtins_._BT_PROGRESS_FN_:
        _builtins_._BT_PROGRESS_FN_(context._bar_count, context._total_bars, str(context.now))
"""


def run_backtest(
    strategy: Union[str, StrategyBase],
    start_date: str = "2024-01-01",
    end_date: str = "2024-12-31",
    capital: float = 1_000_000.0,
    benchmark: Optional[str] = None,
    db: Optional[Database] = None,
    progress_fn: Optional[callable] = None,
) -> dict:
    """
    运行回测，注入自定义 SQLite 数据源

    Args:
        strategy: Rqalpha策略代码字符串，或 StrategyBase 子类实例
        start_date: 回测起始日期
        end_date: 回测结束日期
        capital: 初始资金
        benchmark: 基准代码
        db: 数据库实例
    """
    own_db = db is None
    if own_db:
        db = Database()
        db.connect()

    try:
        data_source = create_data_source(db)

        # 处理策略输入
        if isinstance(strategy, StrategyBase):
            strategy_code = _strategy_to_code(strategy)
            # 注入策略实例和指标函数到全局
            import builtins
            builtins._STRATEGY_INSTANCE_ = strategy
            # 计算回测区间内的交易日数
            conn = db._ensure_conn()
            cursor = conn.execute(
                "SELECT COUNT(DISTINCT date) FROM bar_daily WHERE date >= ? AND date <= ?",
                (start_date, end_date),
            )
            builtins._TOTAL_BARS_ = cursor.fetchone()[0]
            builtins._builtins_ = builtins
            builtins._BT_PROGRESS_FN_ = progress_fn
            from qtrade.strategy.indicators import ma, ema, rsi, macd, boll, atr, cross_above, cross_below
            builtins.ma = ma
            builtins.ema = ema
            builtins.rsi = rsi
            builtins.macd = macd
            builtins.boll = boll
            builtins.atr = atr
            builtins.cross_above = cross_above
            builtins.cross_below = cross_below
        else:
            strategy_code = strategy

        config = {
            "base": {
                "start_date": start_date,
                "end_date": end_date,
                "accounts": {"stock": capital},
                "data_bundle_path": "dummy",
            },
            "extra": {
                "log_level": "warning",
            },
            "mod": {
                "sys_progress": {"enabled": False},
                "sys_analyser": {"enabled": True},
            },
        }

        if benchmark:
            config["base"]["benchmark"] = benchmark

        def _patched_env_init(self, config, *args, **kwargs):
            _original_env_init(self, config, *args, **kwargs)
            self.data_source = data_source
            logger.info("已注入自定义数据源到 Rqalpha 环境")

        Environment.__init__ = _patched_env_init

        logger.info(f"开始回测: {start_date} ~ {end_date} | 资金 {capital:,.0f}")
        result = rqalpha_run(config, source_code=strategy_code)
        logger.info("回测完成")

        summary = _extract_summary(result)
        return summary

    except Exception as e:
        logger.error(f"回测失败: {e}")
        raise
    finally:
        Environment.__init__ = _original_env_init
        # 清理全局注入
        for name in ['_STRATEGY_INSTANCE_', '_TOTAL_BARS_', '_builtins_', '_BT_PROGRESS_FN_', 'ma', 'ema', 'rsi', 'macd', 'boll', 'atr', 'cross_above', 'cross_below']:
            if hasattr(__builtins__ if isinstance(__builtins__, dict) else builtins, name):
                try:
                    delattr(builtins, name)
                except AttributeError:
                    pass
        if own_db:
            db.close()


def _extract_summary(result) -> dict:
    """从回测结果中提取关键指标和每日净值数据"""
    if isinstance(result, dict):
        analyser = result.get("sys_analyser")
        if analyser is None:
            return {"raw_result": "回测完成，无分析结果"}
        try:
            summary_data = analyser["summary"]
            summary = {
                "total_return": round(summary_data.get("total_returns", 0), 4),
                "annualized_return": round(summary_data.get("annualized_returns", 0), 4),
                "max_drawdown": round(summary_data.get("max_drawdown", 0), 4),
                "sharpe": round(summary_data.get("sharpe", 0), 4),
                "win_rate": round(summary_data.get("win_rate", 0), 4),
                "final_value": round(summary_data.get("total_value", 0), 2),
                "unit_net_value": round(summary_data.get("unit_net_value", 0), 4),
                "volatility": round(summary_data.get("volatility", 0), 4),
                "sortino": round(summary_data.get("sortino", 0), 4),
            }
            # 提取每日净值曲线
            portfolio = analyser.get("portfolio")
            if portfolio is not None and "unit_net_value" in portfolio.columns:
                nav = portfolio["unit_net_value"]
                dates = [str(d.date()) if hasattr(d, "date") else str(d) for d in portfolio.index]
                # 计算每日收益率: (当日净值 / 前日净值) - 1
                daily_returns = (nav / nav.shift(1).fillna(1) - 1).fillna(0)
                summary["daily_nav"] = [
                    {"date": dates[i], "nav": round(float(nav.iloc[i]), 4), "return_pct": round(float(daily_returns.iloc[i]) * 100, 2)}
                    for i in range(len(nav))
                ]
            return summary
        except Exception as e:
            return {"raw_result": str(e)}

    return {"raw_result": str(type(result))}
