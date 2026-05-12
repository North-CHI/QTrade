"""
风控规则 - 每条规则独立判断是否允许交易或触发自动操作
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional

from qtrade.trade.gateway import OrderData, PositionData, AccountData, Direction


@dataclass
class RiskResult:
    passed: bool
    reason: str = ""


class BaseRule(ABC):
    """风控规则基类"""
    name: str = "base"

    @abstractmethod
    def check_order(self, order: OrderData, position: Optional[PositionData],
                    account: AccountData) -> RiskResult:
        """下单前检查"""

    def check_bar(self, symbol: str, price: float, position: Optional[PositionData],
                  account: AccountData) -> Optional[OrderData]:
        """K线回调检查（止损止盈等触发自动操作）"""
        return None


class StopLossRule(BaseRule):
    """止损规则 - 价格跌破持仓均价 * ratio 时触发卖出"""
    name = "stop_loss"

    def __init__(self, ratio: float = 0.05):
        self.ratio = ratio

    def check_order(self, order, position, account) -> RiskResult:
        return RiskResult(True)

    def check_bar(self, symbol, price, position, account) -> Optional[OrderData]:
        if position is None or position.quantity <= 0:
            return None
        stop_price = position.avg_price * (1 - self.ratio)
        if price <= stop_price:
            return OrderData(
                order_id="", symbol=symbol, direction=Direction.SELL,
                volume=position.quantity, price=price,
            )
        return None


class StopProfitRule(BaseRule):
    """止盈规则 - 价格涨破持仓均价 * ratio 时触发卖出"""
    name = "stop_profit"

    def __init__(self, ratio: float = 0.10):
        self.ratio = ratio

    def check_order(self, order, position, account) -> RiskResult:
        return RiskResult(True)

    def check_bar(self, symbol, price, position, account) -> Optional[OrderData]:
        if position is None or position.quantity <= 0:
            return None
        profit_price = position.avg_price * (1 + self.ratio)
        if price >= profit_price:
            return OrderData(
                order_id="", symbol=symbol, direction=Direction.SELL,
                volume=position.quantity, price=price,
            )
        return None


class PositionLimitRule(BaseRule):
    """仓位限制 - 单标的持仓市值不超过总资金 ratio"""
    name = "position_limit"

    def __init__(self, ratio: float = 0.30):
        self.ratio = ratio

    def check_order(self, order, position, account) -> RiskResult:
        if order.direction == Direction.BUY:
            order_cost = order.price * order.volume if order.price > 0 else 0
            current_value = position.market_value if position else 0
            max_value = account.total_value * self.ratio
            if current_value + order_cost > max_value:
                return RiskResult(False, f"仓位超限: {current_value + order_cost:.0f} > {max_value:.0f}")
        return RiskResult(True)


class CashAvailableRule(BaseRule):
    """资金检查 - 买入时可用资金必须大于订单成本"""
    name = "cash_available"

    def check_order(self, order, position, account) -> RiskResult:
        if order.direction == Direction.BUY:
            order_cost = order.price * order.volume if order.price > 0 else 0
            if order_cost > account.available_cash:
                return RiskResult(False, f"资金不足: 需要{order_cost:.2f}, 可用{account.available_cash:.2f}")
        return RiskResult(True)


class SellQuantityRule(BaseRule):
    """卖出数量检查 - 不能卖出超过持仓数量"""
    name = "sell_quantity"

    def check_order(self, order, position, account) -> RiskResult:
        if order.direction == Direction.SELL:
            if position is None or position.quantity < order.volume:
                available = position.quantity if position else 0
                return RiskResult(False, f"持仓不足: 需要卖出{order.volume}, 持有{available}")
        return RiskResult(True)


class MaxDrawdownRule(BaseRule):
    """最大回撤规则 - 组合回撤超 ratio 时全部清仓"""
    name = "max_drawdown"

    def __init__(self, ratio: float = 0.15):
        self.ratio = ratio
        self._max_value: float = 0.0

    def check_order(self, order, position, account) -> RiskResult:
        return RiskResult(True)

    def check_bar(self, symbol, price, position, account) -> Optional[list[OrderData]]:
        """回撤超限返回所有持仓的清仓订单列表"""
        total = account.total_value
        if total > self._max_value:
            self._max_value = total
        drawdown = (self._max_value - total) / self._max_value if self._max_value > 0 else 0
        if drawdown >= self.ratio and position and position.quantity > 0:
            return [OrderData(
                order_id="", symbol=symbol, direction=Direction.SELL,
                volume=position.quantity, price=price,
            )]
        return None


class CircuitBreakerRule(BaseRule):
    """熔断规则 - 连续亏损 N 次后暂停交易"""
    name = "circuit_breaker"

    def __init__(self, loss_count: int = 3, pause_minutes: int = 30):
        self.loss_count = loss_count
        self.pause_minutes = pause_minutes
        self._consecutive_losses = 0
        self._paused_until: Optional[float] = None  # timestamp

    def check_order(self, order, position, account) -> RiskResult:
        import time
        if self._paused_until and time.time() < self._paused_until:
            remaining = int(self._paused_until - time.time())
            return RiskResult(False, f"熔断暂停中，剩余{remaining}秒")
        return RiskResult(True)

    def record_trade_result(self, profit: float) -> None:
        """记录交易结果，亏损则计数+1，盈利则清零"""
        import time
        if profit < 0:
            self._consecutive_losses += 1
            if self._consecutive_losses >= self.loss_count:
                self._paused_until = time.time() + self.pause_minutes * 60
        else:
            self._consecutive_losses = 0
            self._paused_until = None