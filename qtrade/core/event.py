"""
事件驱动引擎核心模块
"""
from enum import Enum
from dataclasses import dataclass, field
from typing import Any, Callable
from datetime import datetime
from queue import Queue
from threading import Thread


class EventType(Enum):
    # 行情事件
    TICK = "tick"
    BAR = "bar"

    # 交易事件
    ORDER = "order"
    ORDER_SUBMITTED = "order_submitted"
    ORDER_CANCELLED = "order_cancelled"
    ORDER_FILLED = "order_filled"
    ORDER_REJECTED = "order_rejected"
    TRADE = "trade"

    # 账户事件
    POSITION_UPDATE = "position_update"
    ACCOUNT_UPDATE = "account_update"

    # 策略事件
    SIGNAL = "signal"

    # 系统事件
    TIMER = "timer"
    LOG = "log"
    ERROR = "error"


@dataclass
class Event:
    event_type: EventType
    data: Any = None
    timestamp: datetime = field(default_factory=datetime.now)


class EventEngine:
    def __init__(self):
        self._queue: Queue = Queue()
        self._handlers: dict[EventType, list[Callable]] = {}
        self._active = False
        self._thread: Thread | None = None

    def register(self, event_type: EventType, handler: Callable) -> None:
        if event_type not in self._handlers:
            self._handlers[event_type] = []
        if handler not in self._handlers[event_type]:
            self._handlers[event_type].append(handler)

    def unregister(self, event_type: EventType, handler: Callable) -> None:
        if event_type in self._handlers:
            self._handlers[event_type] = [
                h for h in self._handlers[event_type] if h != handler
            ]

    def put(self, event: Event) -> None:
        self._queue.put(event)

    def start(self) -> None:
        self._active = True
        self._thread = Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._active = False
        self._queue.put(Event(EventType.TIMER))  # 唤醒线程退出
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=5)

    def _run(self) -> None:
        while self._active:
            try:
                event = self._queue.get(timeout=1)
                self._process(event)
            except Exception:
                continue

    def _process(self, event: Event) -> None:
        handlers = self._handlers.get(event.event_type, [])
        for handler in handlers:
            try:
                handler(event)
            except Exception as e:
                error_event = Event(EventType.ERROR, {"source": handler.__name__, "error": e})
                self._queue.put(error_event)
