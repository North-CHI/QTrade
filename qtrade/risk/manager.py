"""
风控管理器 - 统一风控入口，聚合多条规则
"""
from typing import Optional

from qtrade.core.event import EventEngine, Event, EventType
from qtrade.core.logger import setup_logger
from qtrade.trade.gateway import OrderData, PositionData, AccountData, Direction
from qtrade.trade.position_manager import PositionManager
from qtrade.risk.rules import BaseRule, RiskResult

logger = setup_logger()


class RiskManager:
    def __init__(self, event_engine: EventEngine, position_manager: PositionManager):
        self._ee = event_engine
        self._pm = position_manager
        self._rules: list[BaseRule] = []

    def add_rule(self, rule: BaseRule) -> None:
        self._rules.append(rule)
        logger.info(f"风控规则注册: {rule.name}")

    def check_order(self, order: OrderData) -> tuple[bool, str]:
        """下单前风控检查，任一规则拒绝则返回 False"""
        position = self._pm.get_position(order.symbol)
        account = self._pm.get_account()

        for rule in self._rules:
            result = rule.check_order(order, position, account)
            if not result.passed:
                logger.warning(f"风控拦截 [{rule.name}]: {result.reason}")
                return False, f"[{rule.name}] {result.reason}"

        return True, ""

    def on_bar(self, symbol: str, price: float) -> list[OrderData]:
        """K线回调检查，返回触发的自动订单（止损/止盈/清仓）"""
        position = self._pm.get_position(symbol)
        account = self._pm.get_account()
        triggered_orders: list[OrderData] = []

        for rule in self._rules:
            result = rule.check_bar(symbol, price, position, account)
            if result is None:
                continue
            # MaxDrawdownRule 返回 list，其他返回单个 OrderData
            if isinstance(result, list):
                triggered_orders.extend(result)
            elif isinstance(result, OrderData):
                triggered_orders.append(result)

        return triggered_orders