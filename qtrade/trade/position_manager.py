"""
持仓管理器 - 统一持仓与资金追踪
"""
from typing import Optional

from qtrade.core.event import EventEngine, Event, EventType
from qtrade.trade.gateway import PositionData, AccountData, TradeData, Direction


class PositionManager:
    def __init__(self, event_engine: EventEngine, initial_capital: float = 1_000_000):
        self._ee = event_engine
        self._positions: dict[str, PositionData] = {}
        self._account = AccountData(
            cash=initial_capital,
            total_value=initial_capital,
            available_cash=initial_capital,
        )
        self._max_value = initial_capital  # 用于回撤计算

        self._ee.register(EventType.TRADE, self._on_trade)
        self._ee.register(EventType.POSITION_UPDATE, self._on_position_update)
        self._ee.register(EventType.ACCOUNT_UPDATE, self._on_account_update)

    # ── 查询接口 ──

    def get_position(self, symbol: str) -> Optional[PositionData]:
        return self._positions.get(symbol)

    def get_positions(self) -> dict[str, PositionData]:
        return dict(self._positions)

    def get_account(self) -> AccountData:
        self._account.positions_value = sum(p.market_value for p in self._positions.values())
        self._account.total_value = self._account.cash + self._account.positions_value
        if self._account.total_value > self._max_value:
            self._max_value = self._account.total_value
        return self._account

    def get_drawdown(self) -> float:
        """当前回撤比例"""
        if self._max_value <= 0:
            return 0.0
        return (self._max_value - self.get_account().total_value) / self._max_value

    def has_position(self, symbol: str) -> bool:
        pos = self._positions.get(symbol)
        return pos is not None and pos.quantity > 0

    # ── 事件回调 ──

    def _on_trade(self, event: Event) -> None:
        trade = event.data
        if not isinstance(trade, TradeData):
            return
        self._update_from_trade(trade)

    def _on_position_update(self, event: Event) -> None:
        pos = event.data
        if isinstance(pos, PositionData):
            self._positions[pos.symbol] = pos

    def _on_account_update(self, event: Event) -> None:
        acc = event.data
        if isinstance(acc, AccountData):
            self._account = acc

    def _update_from_trade(self, trade: TradeData) -> None:
        """根据成交记录更新持仓和资金"""
        pos = self._positions.get(trade.symbol, PositionData(symbol=trade.symbol))

        if trade.direction == Direction.BUY:
            total_cost = pos.avg_price * pos.quantity + trade.price * trade.volume
            pos.quantity += trade.volume
            pos.avg_price = total_cost / pos.quantity if pos.quantity > 0 else 0.0
            self._account.cash -= trade.price * trade.volume
            self._account.available_cash -= trade.price * trade.volume
        elif trade.direction == Direction.SELL:
            pos.quantity -= trade.volume
            if pos.quantity <= 0:
                pos.avg_price = 0.0
                pos.quantity = 0
            revenue = trade.price * trade.volume
            self._account.cash += revenue
            self._account.available_cash += revenue

        pos.market_value = pos.quantity * trade.price
        self._positions[trade.symbol] = pos