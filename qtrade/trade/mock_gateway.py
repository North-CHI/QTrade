"""
模拟交易网关 - 只负责模拟成交，持仓/资金由 PositionManager 管理
"""
import uuid
from datetime import datetime
from typing import Optional

from qtrade.core.event import EventEngine, Event, EventType
from qtrade.core.logger import setup_logger
from qtrade.data.manager import DataManager
from qtrade.trade.gateway import (
    BaseGateway, OrderData, TradeData, PositionData, AccountData,
    Direction, OrderStatus,
)

logger = setup_logger()


class MockGateway(BaseGateway):
    """模拟交易网关，下单即成交，用最近收盘价作为成交价"""

    def __init__(self, event_engine: EventEngine, data_manager: Optional[DataManager] = None):
        super().__init__(event_engine)
        self._dm = data_manager
        self._subscribed: list[str] = []
        self._connected = False

    def connect(self, config: dict) -> None:
        if self._dm is None:
            self._dm = DataManager()
            self._dm.init()
        self._connected = True
        logger.info("MockGateway 已连接（模拟模式）")

    def disconnect(self) -> None:
        self._connected = False
        if self._dm:
            self._dm.close()
        logger.info("MockGateway 已断开")

    def subscribe(self, symbols: list[str]) -> None:
        for s in symbols:
            if s not in self._subscribed:
                self._subscribed.append(s)
                logger.info(f"MockGateway 订阅行情: {s}")

    def unsubscribe(self, symbols: list[str]) -> None:
        for s in symbols:
            if s in self._subscribed:
                self._subscribed.remove(s)

    def send_order(self, order: OrderData) -> None:
        if not self._connected:
            order.status = OrderStatus.REJECTED
            order.reason = "网关未连接"
            self._emit(EventType.ORDER_REJECTED, order)
            return

        # 用最近收盘价模拟成交
        df = self._dm.get_daily(order.symbol)
        if df.empty:
            order.status = OrderStatus.REJECTED
            order.reason = f"无行情数据: {order.symbol}"
            self._emit(EventType.ORDER_REJECTED, order)
            return

        fill_price = df.iloc[-1]["close"]

        # 更新订单状态
        order.status = OrderStatus.FILLED
        order.filled_volume = order.volume
        order.filled_price = fill_price
        order.timestamp = datetime.now()
        self._emit(EventType.ORDER_FILLED, order)

        # 生成成交记录
        trade = TradeData(
            trade_id=f"MOCK-{uuid.uuid4().hex[:8]}",
            order_id=order.order_id,
            symbol=order.symbol,
            direction=order.direction,
            price=fill_price,
            volume=order.volume,
            timestamp=datetime.now(),
        )
        self._emit(EventType.TRADE, trade)

        logger.info(
            f"模拟成交: {order.symbol} {order.direction.value} "
            f"{order.volume}股 @ {fill_price:.2f}"
        )

    def cancel_order(self, order_id: str) -> None:
        logger.warning(f"MockGateway 撤单失败（模拟模式即时成交）: {order_id}")

    def query_positions(self) -> dict[str, PositionData]:
        return {}  # 由 PositionManager 管理

    def query_account(self) -> AccountData:
        return AccountData()  # 由 PositionManager 管理

    def push_bar(self, symbol: str) -> None:
        """推送最近一根K线数据（由外部定时器调用）"""
        df = self._dm.get_daily(symbol)
        if not df.empty:
            row = df.iloc[-1]
            bar_data = {
                "symbol": symbol, "close": row["close"],
                "open": row.get("open", 0), "high": row.get("high", 0),
                "low": row.get("low", 0), "volume": row.get("volume", 0),
                "date": row.get("date", ""),
            }
            self._emit(EventType.BAR, bar_data)