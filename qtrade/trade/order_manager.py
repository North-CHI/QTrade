"""
订单管理器 - 统一订单生命周期管理
"""
import uuid
from datetime import datetime
from typing import Optional

from qtrade.core.event import EventEngine, Event, EventType
from qtrade.core.logger import setup_logger
from qtrade.trade.gateway import OrderData, Direction, OrderStatus, BaseGateway
from qtrade.risk.manager import RiskManager

logger = setup_logger()


class OrderManager:
    def __init__(
        self,
        event_engine: EventEngine,
        gateway: BaseGateway,
        risk_manager: Optional[RiskManager] = None,
    ):
        self._ee = event_engine
        self._gateway = gateway
        self._risk = risk_manager
        self._orders: dict[str, OrderData] = {}
        self._active_orders: dict[str, OrderData] = {}

        # 注册事件回调
        self._ee.register(EventType.ORDER_FILLED, self._on_order_filled)
        self._ee.register(EventType.ORDER_REJECTED, self._on_order_rejected)
        self._ee.register(EventType.ORDER_CANCELLED, self._on_order_cancelled)

    def submit_order(
        self,
        symbol: str,
        direction: Direction,
        volume: int,
        price: float = 0.0,
    ) -> Optional[OrderData]:
        """提交订单：风控检查 → 网关发送"""
        order = OrderData(
            order_id=f"QO-{uuid.uuid4().hex[:8]}",
            symbol=symbol,
            direction=direction,
            price=price,
            volume=volume,
            status=OrderStatus.PENDING,
            timestamp=datetime.now(),
        )

        # 风控检查
        if self._risk:
            passed, reason = self._risk.check_order(order)
            if not passed:
                order.status = OrderStatus.REJECTED
                order.reason = reason
                self._orders[order.order_id] = order
                self._emit(EventType.ORDER_REJECTED, order)
                logger.warning(f"风控拦截: {symbol} {direction.value} - {reason}")
                return order

        # 发送到网关
        order.status = OrderStatus.SUBMITTED
        self._orders[order.order_id] = order
        self._active_orders[order.order_id] = order
        self._emit(EventType.ORDER_SUBMITTED, order)
        self._gateway.send_order(order)
        logger.info(f"订单提交: {order.order_id} {symbol} {direction.value} {volume}股")
        return order

    def cancel_order(self, order_id: str) -> None:
        """撤销订单"""
        order = self._orders.get(order_id)
        if order and order.status in (OrderStatus.PENDING, OrderStatus.SUBMITTED, OrderStatus.PARTIAL_FILLED):
            self._gateway.cancel_order(order_id)

    # ── 查询接口 ──

    def get_order(self, order_id: str) -> Optional[OrderData]:
        return self._orders.get(order_id)

    def get_orders(self, symbol: Optional[str] = None) -> list[OrderData]:
        orders = list(self._orders.values())
        if symbol:
            orders = [o for o in orders if o.symbol == symbol]
        return orders

    def get_active_orders(self) -> list[OrderData]:
        return list(self._active_orders.values())

    # ── 事件回调 ──

    def _on_order_filled(self, event: Event) -> None:
        order = event.data
        if isinstance(order, OrderData) and order.order_id in self._active_orders:
            self._active_orders.pop(order.order_id, None)

    def _on_order_rejected(self, event: Event) -> None:
        order = event.data
        if isinstance(order, OrderData) and order.order_id in self._active_orders:
            self._active_orders.pop(order.order_id, None)

    def _on_order_cancelled(self, event: Event) -> None:
        order = event.data
        if isinstance(order, OrderData) and order.order_id in self._active_orders:
            self._active_orders.pop(order.order_id, None)

    def _emit(self, event_type: EventType, data) -> None:
        self._ee.put(Event(event_type, data))