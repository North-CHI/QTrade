"""
策略基类 - 用户只需实现 init() 和 on_bar() 方法
"""
from abc import ABC, abstractmethod
from typing import Optional


class StrategyBase(ABC):
    """
    策略基类。用户继承此类，实现 init 和 on_bar 即可。

    示例::

        class MyStrategy(StrategyBase):
            def init(self):
                self.symbol = "SZ000001"
                self.fast_period = 5
                self.slow_period = 20

            def on_bar(self, bar):
                close = self.history_close(self.symbol, self.slow_period + 1)
                fast_ma = ma(close, self.fast_period)
                slow_ma = ma(close, self.slow_period)
                if cross_above(fast_ma, slow_ma):
                    self.buy(self.symbol)
                elif cross_below(fast_ma, slow_ma):
                    self.sell(self.symbol)
    """

    def __init__(self):
        self._context = None
        self._bar_dict = None

    def bind(self, context, bar_dict) -> None:
        """由回测引擎调用，绑定 rqalpha 的 context 和 bar_dict"""
        self._context = context
        self._bar_dict = bar_dict

    @abstractmethod
    def init(self) -> None:
        """策略初始化，设置参数、标的等"""

    @abstractmethod
    def on_bar(self, bar) -> None:
        """每根K线触发，编写策略逻辑"""

    # --- 数据获取 ---

    def history_bars(self, symbol: str, bar_count: int, frequency: str = "1d",
                     fields: Optional[str] = None):
        """获取历史K线数据"""
        from rqalpha.apis import history_bars as rq_history_bars
        return rq_history_bars(symbol, bar_count, frequency, fields)

    def history_close(self, symbol: str, bar_count: int) -> list:
        """获取最近 N 根K线的收盘价（返回列表）"""
        import numpy as np
        data = self.history_bars(symbol, bar_count, "1d", "close")
        return data if data is not None else np.array([])

    # --- 交易操作 ---

    def buy(self, symbol: str, percent: float = 0.95) -> None:
        """买入，默认用 95% 可用资金"""
        from rqalpha.apis import order_target_percent
        order_target_percent(symbol, percent)

    def sell(self, symbol: str) -> None:
        """清仓卖出"""
        from rqalpha.apis import order_target_percent
        order_target_percent(symbol, 0)

    def buy_shares(self, symbol: str, amount: int) -> None:
        """按股数买入"""
        from rqalpha.apis import order_shares
        order_shares(symbol, amount)

    def sell_shares(self, symbol: str, amount: int) -> None:
        """按股数卖出"""
        from rqalpha.apis import order_shares
        order_shares(symbol, -amount)

    # --- 持仓信息 ---

    @property
    def cash(self) -> float:
        return self._context.portfolio.cash

    @property
    def total_value(self) -> float:
        return self._context.portfolio.total_value

    def position(self, symbol: str) -> int:
        """获取持仓数量"""
        pos = self._context.portfolio.positions.get(symbol)
        return pos.quantity if pos else 0

    def has_position(self, symbol: str) -> bool:
        return self.position(symbol) > 0
