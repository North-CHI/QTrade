"""
数据管理器 - 统一数据查询接口
"""
from typing import Optional
import pandas as pd
from qtrade.data.database import Database
from qtrade.data.downloader import AkshareDownloader, _normalize_symbol
from qtrade.core.logger import setup_logger

logger = setup_logger()


class DataManager:
    def __init__(self, db: Optional[Database] = None):
        self._db = db or Database()
        self._downloader = AkshareDownloader()

    def init(self) -> None:
        self._db.connect()
        self._db.init_tables()
        logger.info("DataManager 初始化完成")

    def close(self) -> None:
        self._db.close()

    # --- 数据下载并存储 ---

    def sync_daily(
        self,
        symbol: str,
        start_date: str = "20200101",
        end_date: Optional[str] = None,
        adjust: str = "qfq",
    ) -> int:
        """下载日K数据并存入数据库"""
        df = self._downloader.download_daily(symbol, start_date, end_date, adjust)
        return self._db.save_bar_daily(df)

    def sync_min(self, symbol: str, freq: str = "1", adjust: str = "qfq") -> int:
        """下载分钟K数据并存入数据库"""
        df = self._downloader.download_min(symbol, freq, adjust)
        return self._db.save_bar_min(df)

    def sync_daily_batch(
        self,
        symbols: list[str],
        start_date: str = "20200101",
        end_date: Optional[str] = None,
        adjust: str = "qfq",
    ) -> int:
        """批量下载日K数据并存入数据库"""
        df = self._downloader.download_daily_batch(symbols, start_date, end_date, adjust)
        return self._db.save_bar_daily(df)

    # --- 数据查询 ---

    def get_daily(
        self,
        symbol: str,
        start: Optional[str] = None,
        end: Optional[str] = None,
    ) -> pd.DataFrame:
        """查询日K数据，本地没有则自动下载。symbol 支持 000001 或 SZ000001 格式"""
        df = self._db.load_bar_daily(symbol, start, end)
        if df.empty:
            logger.info(f"本地无日K数据，自动下载: {symbol}")
            # 下载时用纯数字代码，AKShare 需要原始格式
            raw_code = symbol.replace("SH", "").replace("SZ", "")
            self.sync_daily(raw_code, start or "20200101", end)
            # 查询时用统一格式
            normalized = _normalize_symbol(raw_code)
            df = self._db.load_bar_daily(normalized, start, end)
        return df

    def get_min(
        self,
        symbol: str,
        freq: str = "1",
        start: Optional[str] = None,
        end: Optional[str] = None,
    ) -> pd.DataFrame:
        """查询分钟K数据，本地没有则自动下载"""
        df = self._db.load_bar_min(symbol, freq, start, end)
        if df.empty:
            logger.info(f"本地无分钟数据，自动下载: {symbol}")
            raw_code = symbol.replace("SH", "").replace("SZ", "")
            self.sync_min(raw_code, freq)
            normalized = _normalize_symbol(raw_code)
            df = self._db.load_bar_min(normalized, freq, start, end)
        return df

    def get_symbols(self) -> list[str]:
        """获取本地已存储的所有股票代码"""
        return self._db.get_symbols()
