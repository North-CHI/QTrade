"""
示例策略集合
"""
from qtrade.strategy.base import StrategyBase
from qtrade.strategy.indicators import ma, rsi, boll, cross_above, cross_below


class DoubleMAStrategy(StrategyBase):
    """双均线策略 - 快线上穿慢线买入，下穿卖出"""

    def init(self):
        self.symbol = "SZ000001"
        self.fast_period = 5
        self.slow_period = 20

    def on_bar(self, bar):
        close = self.history_close(self.symbol, self.slow_period + 1)
        if len(close) < self.slow_period + 1:
            return

        fast = ma(close, self.fast_period)
        slow = ma(close, self.slow_period)

        if cross_above(fast, slow):
            self.buy(self.symbol)
        elif cross_below(fast, slow):
            self.sell(self.symbol)


class RSIStrategy(StrategyBase):
    """RSI超买超卖策略 - RSI低于超卖线买入，高于超买线卖出"""

    def init(self):
        self.symbol = "SZ000001"
        self.rsi_period = 14
        self.oversold = 30
        self.overbought = 70

    def on_bar(self, bar):
        close = self.history_close(self.symbol, self.rsi_period + 10)
        if len(close) < self.rsi_period + 1:
            return

        rsi_val = rsi(close, self.rsi_period)
        current_rsi = rsi_val[-1]

        if current_rsi < self.oversold and not self.has_position(self.symbol):
            self.buy(self.symbol)
        elif current_rsi > self.overbought and self.has_position(self.symbol):
            self.sell(self.symbol)


class BollStrategy(StrategyBase):
    """布林带策略 - 价格跌破下轨买入，突破上轨卖出"""

    def init(self):
        self.symbol = "SZ000001"
        self.period = 20
        self.nbdev = 2.0

    def on_bar(self, bar):
        close = self.history_close(self.symbol, self.period + 5)
        if len(close) < self.period + 1:
            return

        upper, middle, lower = boll(close, self.period, self.nbdev)
        current_close = close[-1]
        current_upper = upper[-1]
        current_lower = lower[-1]

        # 跌破下轨买入
        if current_close <= current_lower and not self.has_position(self.symbol):
            self.buy(self.symbol)
        # 突破上轨卖出
        elif current_close >= current_upper and self.has_position(self.symbol):
            self.sell(self.symbol)
