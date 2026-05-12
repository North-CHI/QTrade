"""
AKShare 数据下载器 - 支持多数据源自动切换
"""
import time
from typing import Optional
import akshare as ak
import pandas as pd
from qtrade.core.logger import setup_logger

logger = setup_logger()


def _normalize_symbol(raw_symbol: str) -> str:
    """将代码转为统一格式，如 000001 -> SZ000001"""
    code = raw_symbol.zfill(6)
    if code.startswith(("6",)):
        return f"SH{code}"
    return f"SZ{code}"


def _to_sina_symbol(symbol: str) -> str:
    """统一格式转新浪格式，如 SZ000001 -> sz000001"""
    return symbol.lower()


class AkshareDownloader:
    # 数据源优先级：东方财富(主) -> 新浪(备)
    SOURCES = ["em", "sina"]

    def _download_daily_em(self, symbol: str, start_date: str, end_date: str, adjust: str) -> pd.DataFrame:
        """东方财富源"""
        df = ak.stock_zh_a_hist(
            symbol=symbol, period="daily",
            start_date=start_date, end_date=end_date, adjust=adjust,
        )
        if df.empty:
            return df
        return pd.DataFrame({
            "symbol": _normalize_symbol(symbol),
            "date": df["日期"].astype(str),
            "open": df["开盘"].astype(float),
            "high": df["最高"].astype(float),
            "low": df["最低"].astype(float),
            "close": df["收盘"].astype(float),
            "volume": df["成交量"].astype(float),
            "amount": df["成交额"].astype(float),
            "turnover": df.get("换手率", pd.Series(0, index=df.index)).astype(float),
        })

    def _download_daily_sina(self, symbol: str, start_date: str, end_date: str, adjust: str) -> pd.DataFrame:
        """新浪源"""
        sina_symbol = _to_sina_symbol(_normalize_symbol(symbol))
        adjust_map = {"qfq": "qfq", "hfq": "hfq", "": None}
        kwargs = {
            "symbol": sina_symbol,
            "start_date": start_date,
            "adjust": adjust_map.get(adjust),
        }
        if end_date:
            kwargs["end_date"] = end_date
        df = ak.stock_zh_a_daily(**kwargs)
        if df.empty:
            return df
        return pd.DataFrame({
            "symbol": _normalize_symbol(symbol),
            "date": df["date"].astype(str),
            "open": df["open"].astype(float),
            "high": df["high"].astype(float),
            "low": df["low"].astype(float),
            "close": df["close"].astype(float),
            "volume": df["volume"].astype(float),
            "amount": df["amount"].astype(float),
            "turnover": df.get("turnover", pd.Series(0, index=df.index)).astype(float),
        })

    def download_daily(
        self,
        symbol: str,
        start_date: str = "20200101",
        end_date: Optional[str] = None,
        adjust: str = "qfq",
    ) -> pd.DataFrame:
        """下载个股日K数据，自动切换数据源"""
        end = end_date or ""
        for source in self.SOURCES:
            try:
                if source == "em":
                    result = self._download_daily_em(symbol, start_date, end, adjust)
                else:
                    result = self._download_daily_sina(symbol, start_date, end, adjust)
                if not result.empty:
                    logger.info(f"下载日K[{source}]: {symbol} | {len(result)} 条 | {result['date'].iloc[0]} ~ {result['date'].iloc[-1]}")
                    return result
            except Exception as e:
                logger.warning(f"数据源[{source}]失败: {symbol} | {e}")
                continue
        logger.error(f"所有数据源均失败: {symbol}")
        return pd.DataFrame()

    def download_min(
        self,
        symbol: str,
        freq: str = "1",
        adjust: str = "qfq",
    ) -> pd.DataFrame:
        """下载个股分钟K数据（仅东方财富源支持）"""
        try:
            period_map = {"1": "1", "5": "5", "15": "15", "30": "30", "60": "60"}
            ak_period = period_map.get(freq, "1")
            df = ak.stock_zh_a_hist_min_em(symbol=symbol, period=ak_period, adjust=adjust)
            if df.empty:
                logger.warning(f"分钟K数据为空: {symbol}")
                return df
            result = pd.DataFrame({
                "symbol": _normalize_symbol(symbol),
                "datetime": df["时间"].astype(str),
                "open": df["开盘"].astype(float),
                "high": df["最高"].astype(float),
                "low": df["最低"].astype(float),
                "close": df["收盘"].astype(float),
                "volume": df["成交量"].astype(float),
                "amount": df["成交额"].astype(float),
                "freq": freq,
            })
            logger.info(f"下载分钟K: {symbol} {freq}min | {len(result)} 条")
            return result
        except Exception as e:
            logger.error(f"下载分钟K失败: {symbol} | {e}")
            return pd.DataFrame()

    def download_daily_batch(
        self,
        symbols: list[str],
        start_date: str = "20200101",
        end_date: Optional[str] = None,
        adjust: str = "qfq",
        delay: float = 0.5,
    ) -> pd.DataFrame:
        """批量下载日K数据"""
        all_frames = []
        for i, symbol in enumerate(symbols):
            df = self.download_daily(symbol, start_date, end_date, adjust)
            if not df.empty:
                all_frames.append(df)
            if i < len(symbols) - 1:
                time.sleep(delay)
        if all_frames:
            return pd.concat(all_frames, ignore_index=True)
        return pd.DataFrame()
