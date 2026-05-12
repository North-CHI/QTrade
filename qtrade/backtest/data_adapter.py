"""
Rqalpha 数据适配器 - 将 SQLite 数据桥接到 Rqalpha
"""
import numpy as np
from collections import ChainMap
from datetime import datetime
from typing import Optional, Dict, List, Iterable

from rqalpha.data.base_data_source import BaseDataSource
from rqalpha.data.base_data_source.storage_interface import AbstractDayBarStore, AbstractCalendarStore
from rqalpha.const import TRADING_CALENDAR_TYPE
from rqalpha.const import INSTRUMENT_TYPE, MARKET
from rqalpha.model.instrument import Instrument
from rqalpha.utils.datetime_func import convert_date_to_int

from qtrade.data.database import Database
from qtrade.core.logger import setup_logger

logger = setup_logger()

# Rqalpha 日K数据字段定义（必须与 rqalpha 内部一致）
BAR_DTYPE = np.dtype([
    ("datetime", "i8"),
    ("open", "f8"),
    ("close", "f8"),
    ("high", "f8"),
    ("low", "f8"),
    ("volume", "f8"),
    ("total_turnover", "f8"),
    ("open_interest", "f8"),
])


class SqliteDayBarStore(AbstractDayBarStore):
    """将 SQLite 中的日K数据转换为 Rqalpha 所需的 numpy 数组"""

    def __init__(self, db: Database):
        self._db = db
        self._bars_cache: Dict[str, np.ndarray] = {}

    def get_date_range(self, order_book_id: str):
        bars = self.get_bars(order_book_id)
        if len(bars) == 0:
            return None, None
        from rqalpha.utils.datetime_func import convert_int_to_date
        start = convert_int_to_date(bars[0]["datetime"]).date()
        end = convert_int_to_date(bars[-1]["datetime"]).date()
        return start, end

    def get_bars(self, order_book_id: str) -> np.ndarray:
        df = self._db.load_bar_daily(order_book_id)
        if df.empty:
            return np.array([], dtype=BAR_DTYPE)

        bars = np.zeros(len(df), dtype=BAR_DTYPE)
        for i, row in df.iterrows():
            dt = datetime.strptime(row["date"], "%Y-%m-%d")
            bars[i]["datetime"] = convert_date_to_int(dt)
            bars[i]["open"] = row["open"]
            bars[i]["high"] = row["high"]
            bars[i]["low"] = row["low"]
            bars[i]["close"] = row["close"]
            bars[i]["volume"] = row["volume"]
            bars[i]["total_turnover"] = row["amount"]
        return bars


class EmptyDayBarStore(AbstractDayBarStore):
    """空数据存储，用于 Rqalpha 内部必需但暂不使用的品种类型"""

    def get_bars(self, order_book_id: str) -> np.ndarray:
        return np.array([], dtype=BAR_DTYPE)

    def get_date_range(self, order_book_id: str):
        return None, None


class AShareCalendarStore(AbstractCalendarStore):
    """A股交易日历，基于已有股票数据推算"""

    def __init__(self, db: Database):
        self._db = db
        self._calendar = None

    def get_trading_calendar(self):
        if self._calendar is not None:
            return self._calendar
        import pandas as pd
        # 从数据库中提取所有交易日期
        conn = self._db._ensure_conn()
        try:
            cursor = conn.execute("SELECT DISTINCT date FROM bar_daily ORDER BY date")
            dates = [row[0] for row in cursor.fetchall()]
        except Exception:
            dates = []
        if not dates:
            # 没有数据则用中国A股默认交易日历（简单版）
            dates = pd.bdate_range("2020-01-01", "2026-12-31").strftime("%Y-%m-%d").tolist()
        self._calendar = pd.DatetimeIndex(dates)
        return self._calendar


class QtradeDataSource(BaseDataSource):
    """
    基于 QTrade SQLite 的 Rqalpha 数据源。
    绕开 BaseDataSource 的 bundle 依赖，手动初始化内部结构。
    """

    def __init__(self, db: Database):
        self._db = db
        # 手动初始化 BaseDataSource 的内部属性，跳过 __init__ 的文件加载
        self._suspend_days = []
        self._st_stock_days = None
        self._yield_curve = None
        self._share_transformation = None
        self._future_info_store = None
        self._ins_id_or_sym_type_map: Dict[str, INSTRUMENT_TYPE] = {}
        self._day_bar_stores: Dict[tuple, AbstractDayBarStore] = {}
        self._dividend_stores = {}
        self._split_stores = {}
        self._calendar_stores = {}
        self._ex_factor_stores = {}
        self._id_instrument_map: Dict[str, Dict[datetime, Instrument]] = {}
        self._sym_instrument_map: Dict[str, Dict[datetime, Instrument]] = {}
        self._id_or_sym_instrument_map = ChainMap(
            self._id_instrument_map, self._sym_instrument_map
        )
        self._grouped_instruments: Dict[INSTRUMENT_TYPE, List[Instrument]] = {}

        # 注册股票日K数据存储
        self.register_day_bar_store(INSTRUMENT_TYPE.CS, SqliteDayBarStore(db), MARKET.CN)
        # 注册空存储，满足 rqalpha 内部对其他品种的查找
        empty_store = EmptyDayBarStore()
        for ins_type in [INSTRUMENT_TYPE.INDX, INSTRUMENT_TYPE.ETF, INSTRUMENT_TYPE.LOF,
                         INSTRUMENT_TYPE.FUTURE, INSTRUMENT_TYPE.BOND, INSTRUMENT_TYPE.CONVERTIBLE,
                         INSTRUMENT_TYPE.REITs, INSTRUMENT_TYPE.FUND]:
            self.register_day_bar_store(ins_type, empty_store, MARKET.CN)
        # 注册合约信息
        self._register_all_instruments()
        # 注册交易日历
        self.register_calendar_store(TRADING_CALENDAR_TYPE.CN_STOCK, AShareCalendarStore(db))

    def get_yield_curve(self, start_date, end_date, tenor=None):
        """返回默认无风险利率（3%）"""
        import pandas as pd
        return pd.DataFrame([{
            "1M": 0.03, "3M": 0.03, "6M": 0.03,
            "1Y": 0.03, "3Y": 0.03, "5Y": 0.03,
            "10Y": 0.03, "30Y": 0.03,
        }], index=pd.DatetimeIndex([start_date]))

    def available_data_range(self, frequency):
        """返回数据的可用日期范围"""
        store = self._day_bar_stores.get((INSTRUMENT_TYPE.CS, MARKET.CN))
        if store:
            for sym in self._db.get_symbols():
                r = store.get_date_range(sym)
                if r and r[0] is not None:
                    return r
        from datetime import date
        return date(2020, 1, 1), date(2026, 12, 31)

    def _register_all_instruments(self) -> None:
        symbols = self._db.get_symbols()
        instruments = [Instrument(self._make_instrument_dict(sym), market=MARKET.CN) for sym in symbols]
        self.register_instruments(iter(instruments))
        logger.info(f"注册 {len(instruments)} 个合约到 Rqalpha 数据源")

    @staticmethod
    def _make_instrument_dict(symbol: str) -> dict:
        exchange = "SZSE" if symbol.startswith("SZ") else "SSE"
        code = symbol[2:]
        # 科创板(688xxx)为KSH，创业板(300xxx)为GEM，其余为主板
        if code.startswith("688"):
            board_type = "KSH"
        elif code.startswith("300") or code.startswith("301"):
            board_type = "GEM"
        else:
            board_type = "MainBoard"
        return {
            "order_book_id": symbol,
            "symbol": symbol,
            "exchange": exchange,
            "type": "CS",
            "listed_date": "19900101",
            "de_listed_date": "29991231",
            "round_lot": 100,
            "tick_size": 0.01,
            "board_type": board_type,
        }


def create_data_source(db: Optional[Database] = None) -> QtradeDataSource:
    """创建 Rqalpha 数据源实例"""
    if db is None:
        db = Database()
        db.connect()
    return QtradeDataSource(db)
