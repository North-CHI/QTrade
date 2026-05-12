"""
数据下载器 - 多数据源自动切换
日K: mootdx(TCP通达信) → 东方财富 → 新浪
分钟K: 新浪 → 东方财富
"""
import time
from typing import Optional
import akshare as ak
import pandas as pd
from qtrade.core.logger import setup_logger

logger = setup_logger()


def _normalize_symbol(raw_symbol: str) -> str:
    """将代码转为统一格式，如 000001 -> SZ000001, 501018 -> SH501018"""
    code = raw_symbol.zfill(6)
    if code.startswith(("6", "5", "9")):
        return f"SH{code}"
    elif code.startswith("8"):
        return f"BJ{code}"
    return f"SZ{code}"


def _to_sina_symbol(symbol: str) -> str:
    """统一格式转新浪格式，如 SZ000001 -> sz000001"""
    return symbol.lower()


def _to_mootdx_symbol(symbol: str) -> str:
    """统一格式转 mootdx 纯数字格式，如 SZ000001 -> 000001"""
    return symbol.replace("SH", "").replace("SZ", "").replace("BJ", "")


def _fmt_date(date_str: str) -> str:
    """将日期格式统一为 YYYY-MM-DD，支持 20240101 或 2024-01-01 输入"""
    if not date_str:
        return ""
    s = date_str.strip()
    if len(s) == 8 and "-" not in s:
        return f"{s[:4]}-{s[4:6]}-{s[6:8]}"
    return s[:10]


class AkshareDownloader:

    # 日K数据源优先级：mootdx(TCP最稳定) → 东方财富 → 新浪
    DAILY_SOURCES = ["mootdx", "em", "sina"]
    # 分钟K数据源优先级：新浪(完整OHLC) → 东方财富
    MIN_SOURCES = ["sina", "em"]

    def _download_daily_mootdx(self, symbol: str, start_date: str, end_date: str) -> pd.DataFrame:
        """mootdx 通达信TCP源（最稳定，不会被封IP）"""
        from mootdx.quotes import Quotes
        raw_code = _to_mootdx_symbol(_normalize_symbol(symbol))
        client = Quotes.factory(market='std')
        df = client.bars(symbol=raw_code, category=4, offset=800)
        if df.empty:
            return df

        dates = df.index.strftime("%Y-%m-%d")

        result = pd.DataFrame({
            "symbol": _normalize_symbol(symbol),
            "date": dates,
            "open": df["open"].astype(float),
            "high": df["high"].astype(float),
            "low": df["low"].astype(float),
            "close": df["close"].astype(float),
            "volume": df["volume"].astype(float),
            "amount": df["amount"].astype(float),
        })

        # 日期过滤：统一为 YYYY-MM-DD 格式
        sd = _fmt_date(start_date)
        ed = _fmt_date(end_date) if end_date else ""
        if sd:
            result = result[result["date"] >= sd]
        if ed:
            result = result[result["date"] <= ed]

        return result.reset_index(drop=True)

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
        for source in self.DAILY_SOURCES:
            try:
                if source == "mootdx":
                    result = self._download_daily_mootdx(symbol, start_date, end)
                elif source == "em":
                    result = self._download_daily_em(symbol, start_date, end, adjust)
                else:
                    result = self._download_daily_sina(symbol, start_date, end, adjust)
                if not result.empty:
                    logger.info(f"下载日K[{source}]: {symbol} | {len(result)} 条 | {result['date'].iloc[0]} ~ {result['date'].iloc[-1]}")
                    return result
            except Exception as e:
                logger.warning(f"日K数据源[{source}]失败: {symbol} | {e}")
                continue
        logger.error(f"所有日K数据源均失败: {symbol}")
        return pd.DataFrame()

    def _download_min_sina(self, symbol: str, freq: str) -> pd.DataFrame:
        """新浪分钟K线源（完整OHLC，无需复权）"""
        code = symbol.zfill(6)
        # 上交所: 6(主板), 5(ETF/基金), 9(科创板)
        # 深交所: 0(主板), 1(ETF), 3(创业板)
        # 北交所: 8
        if code.startswith(("6", "5", "9")):
            sina_symbol = f"sh{code}"
        elif code.startswith("8"):
            sina_symbol = f"bj{code}"
        else:
            sina_symbol = f"sz{code}"

        period_map = {"1": "1", "5": "5", "15": "15", "30": "30", "60": "60"}
        ak_period = period_map.get(freq, "1")

        df = ak.stock_zh_a_minute(symbol=sina_symbol, period=ak_period)
        if df.empty:
            return df

        return pd.DataFrame({
            "symbol": _normalize_symbol(symbol),
            "datetime": df["day"].astype(str),
            "open": df["open"].astype(float),
            "high": df["high"].astype(float),
            "low": df["low"].astype(float),
            "close": df["close"].astype(float),
            "volume": df["volume"].astype(float),
            "amount": df["amount"].astype(float),
            "freq": freq,
        })

    def _download_min_em(self, symbol: str, freq: str, adjust: str) -> pd.DataFrame:
        """东方财富分钟K线源"""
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
        return result

    def download_min(
        self,
        symbol: str,
        freq: str = "1",
        adjust: str = "qfq",
    ) -> pd.DataFrame:
        """下载分钟K数据，自动切换数据源（新浪优先）"""
        for source in self.MIN_SOURCES:
            try:
                if source == "sina":
                    result = self._download_min_sina(symbol, freq)
                else:
                    result = self._download_min_em(symbol, freq, adjust)
                if not result.empty:
                    logger.info(f"下载分钟K[{source}]: {symbol} {freq}min | {len(result)} 条")
                    return result
            except Exception as e:
                logger.warning(f"分钟K数据源[{source}]失败: {symbol} | {e}")
                continue
        logger.error(f"所有分钟K数据源均失败: {symbol}")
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