"""
交易网关 - 数据类型定义、抽象基类、XTP骨架
"""
from abc import ABC, abstractmethod
from enum import Enum
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, Any

from qtrade.core.event import EventEngine, Event, EventType


# ── 枚举 ──

class Direction(Enum):
    BUY = "buy"
    SELL = "sell"


class OrderStatus(Enum):
    PENDING = "pending"
    SUBMITTED = "submitted"
    PARTIAL_FILLED = "partial_filled"
    FILLED = "filled"
    CANCELLED = "cancelled"
    REJECTED = "rejected"


# ── 数据类 ──

@dataclass
class OrderData:
    order_id: str
    symbol: str
    direction: Direction
    price: float = 0.0
    volume: int = 0
    status: OrderStatus = OrderStatus.PENDING
    filled_volume: int = 0
    filled_price: float = 0.0
    timestamp: datetime = field(default_factory=datetime.now)
    reason: str = ""


@dataclass
class TradeData:
    trade_id: str
    order_id: str
    symbol: str
    direction: Direction
    price: float
    volume: int
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class PositionData:
    symbol: str
    quantity: int = 0
    avg_price: float = 0.0
    market_value: float = 0.0


@dataclass
class AccountData:
    cash: float = 0.0
    total_value: float = 0.0
    available_cash: float = 0.0
    positions_value: float = 0.0


@dataclass
class TickData:
    symbol: str
    last_price: float
    volume: int = 0
    timestamp: datetime = field(default_factory=datetime.now)


# ── BaseGateway ──

class BaseGateway(ABC):
    """交易网关抽象基类，所有实盘/模拟网关继承此类"""

    def __init__(self, event_engine: EventEngine):
        self._ee = event_engine

    @abstractmethod
    def connect(self, config: dict) -> None:
        """连接交易服务器"""

    @abstractmethod
    def disconnect(self) -> None:
        """断开连接"""

    @abstractmethod
    def subscribe(self, symbols: list[str]) -> None:
        """订阅行情"""

    @abstractmethod
    def unsubscribe(self, symbols: list[str]) -> None:
        """取消订阅行情"""

    @abstractmethod
    def send_order(self, order: OrderData) -> None:
        """发送订单"""

    @abstractmethod
    def cancel_order(self, order_id: str) -> None:
        """撤销订单"""

    @abstractmethod
    def query_positions(self) -> dict[str, PositionData]:
        """查询持仓"""

    @abstractmethod
    def query_account(self) -> AccountData:
        """查询账户资金"""

    def _emit(self, event_type: EventType, data: Any) -> None:
        self._ee.put(Event(event_type, data))


# ── XtpGateway 骨架 ──

class XtpGateway(BaseGateway):
    """中泰证券XTP实盘网关（需安装 xtp_api SDK）"""

    def __init__(self, event_engine: EventEngine):
        super().__init__(event_engine)
        try:
            from xtp_api import TraderApi, QuoteApi  # noqa: F401
        except ImportError:
            raise ImportError(
                "xtp_api SDK 未安装。请从 GitHub 下载 .whl 文件并手动安装:\n"
                "  pip install xtp_api-xxx.whl\n"
                "详见: https://github.com/ztsmart/xtp_api_python"
            )
        self._trader_api = None
        self._quote_api = None
        self._connected = False

    def connect(self, config: dict) -> None:
        # TODO: 实现 XTP 登录逻辑
        raise NotImplementedError("XtpGateway.connect 待安装 SDK 后实现")

    def disconnect(self) -> None:
        raise NotImplementedError("XtpGateway.disconnect 待实现")

    def subscribe(self, symbols: list[str]) -> None:
        raise NotImplementedError("XtpGateway.subscribe 待实现")

    def unsubscribe(self, symbols: list[str]) -> None:
        raise NotImplementedError("XtpGateway.unsubscribe 待实现")

    def send_order(self, order: OrderData) -> None:
        raise NotImplementedError("XtpGateway.send_order 待实现")

    def cancel_order(self, order_id: str) -> None:
        raise NotImplementedError("XtpGateway.cancel_order 待实现")

    def query_positions(self) -> dict[str, PositionData]:
        raise NotImplementedError("XtpGateway.query_positions 待实现")

    def query_account(self) -> AccountData:
        raise NotImplementedError("XtpGateway.query_account 待实现")