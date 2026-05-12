"""
SQLite 数据存储引擎
"""
import sqlite3
from pathlib import Path
from typing import Optional
import pandas as pd
from qtrade.core.config import DB_PATH
from qtrade.core.logger import setup_logger

logger = setup_logger()


class Database:
    def __init__(self, db_path: Optional[Path] = None):
        self._path = str(db_path or DB_PATH)
        self._conn: Optional[sqlite3.Connection] = None

    def connect(self) -> None:
        self._conn = sqlite3.connect(self._path, check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL")
        logger.info(f"数据库已连接: {self._path}")

    def close(self) -> None:
        if self._conn:
            self._conn.close()
            self._conn = None
            logger.info("数据库已断开")

    def _ensure_conn(self) -> sqlite3.Connection:
        if not self._conn:
            self.connect()
        try:
            self._conn.execute("SELECT 1")
        except sqlite3.ProgrammingError:
            self.connect()
        return self._conn

    def init_tables(self) -> None:
        conn = self._ensure_conn()
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS bar_daily (
                symbol    TEXT NOT NULL,
                date      TEXT NOT NULL,
                open      REAL,
                high      REAL,
                low       REAL,
                close     REAL,
                volume    REAL,
                amount    REAL,
                turnover  REAL,
                PRIMARY KEY (symbol, date)
            );

            CREATE TABLE IF NOT EXISTS bar_min (
                symbol    TEXT NOT NULL,
                datetime  TEXT NOT NULL,
                open      REAL,
                high      REAL,
                low       REAL,
                close     REAL,
                volume    REAL,
                amount    REAL,
                freq      TEXT NOT NULL,
                PRIMARY KEY (symbol, datetime, freq)
            );

            CREATE INDEX IF NOT EXISTS idx_daily_date ON bar_daily(date);
            CREATE INDEX IF NOT EXISTS idx_daily_symbol ON bar_daily(symbol);
            CREATE INDEX IF NOT EXISTS idx_min_symbol ON bar_min(symbol);
            CREATE INDEX IF NOT EXISTS idx_min_datetime ON bar_min(datetime);
        """)
        conn.commit()
        logger.info("数据表初始化完成")

    def save_bar_daily(self, df: pd.DataFrame) -> int:
        if df.empty:
            return 0
        conn = self._ensure_conn()
        rows = df.to_dict("records")
        conn.executemany(
            """INSERT OR REPLACE INTO bar_daily
               (symbol, date, open, high, low, close, volume, amount, turnover)
               VALUES (:symbol, :date, :open, :high, :low, :close, :volume, :amount, :turnover)""",
            rows,
        )
        conn.commit()
        count = len(rows)
        logger.info(f"日K数据写入 {count} 条")
        return count

    def save_bar_min(self, df: pd.DataFrame) -> int:
        if df.empty:
            return 0
        conn = self._ensure_conn()
        rows = df.to_dict("records")
        conn.executemany(
            """INSERT OR REPLACE INTO bar_min
               (symbol, datetime, open, high, low, close, volume, amount, freq)
               VALUES (:symbol, :datetime, :open, :high, :low, :close, :volume, :amount, :freq)""",
            rows,
        )
        conn.commit()
        count = len(rows)
        logger.info(f"分钟K数据写入 {count} 条")
        return count

    def load_bar_daily(
        self, symbol: str, start: Optional[str] = None, end: Optional[str] = None
    ) -> pd.DataFrame:
        conn = self._ensure_conn()
        sql = "SELECT * FROM bar_daily WHERE symbol = ?"
        params: list = [symbol]
        if start:
            sql += " AND date >= ?"
            params.append(start)
        if end:
            sql += " AND date <= ?"
            params.append(end)
        sql += " ORDER BY date"
        return pd.read_sql_query(sql, conn, params=params)

    def load_bar_min(
        self,
        symbol: str,
        freq: str = "1",
        start: Optional[str] = None,
        end: Optional[str] = None,
    ) -> pd.DataFrame:
        conn = self._ensure_conn()
        sql = "SELECT * FROM bar_min WHERE symbol = ? AND freq = ?"
        params: list = [symbol, freq]
        if start:
            sql += " AND datetime >= ?"
            params.append(start)
        if end:
            sql += " AND datetime <= ?"
            params.append(end)
        sql += " ORDER BY datetime"
        return pd.read_sql_query(sql, conn, params=params)

    def get_symbols(self) -> list[str]:
        conn = self._ensure_conn()
        cursor = conn.execute("SELECT DISTINCT symbol FROM bar_daily ORDER BY symbol")
        return [row[0] for row in cursor.fetchall()]
