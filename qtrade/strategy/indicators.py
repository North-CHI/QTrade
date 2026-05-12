"""
技术指标库 - 常用量化指标计算
"""
import numpy as np
import pandas as pd
from typing import Union


ArrayLike = Union[np.ndarray, pd.Series]


def ma(data: ArrayLike, period: int) -> np.ndarray:
    """简单移动平均"""
    if len(data) < period:
        return np.array([])
    return np.convolve(data, np.ones(period) / period, mode="valid")


def ema(data: ArrayLike, period: int) -> np.ndarray:
    """指数移动平均"""
    s = pd.Series(data)
    return s.ewm(span=period, adjust=False).mean().values


def rsi(data: ArrayLike, period: int = 14) -> np.ndarray:
    """相对强弱指标"""
    s = pd.Series(data)
    delta = s.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss
    result = 100 - (100 / (1 + rs))
    result.iloc[:period] = np.nan
    return result.values


def macd(
    data: ArrayLike,
    fast: int = 12,
    slow: int = 26,
    signal: int = 9,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """MACD 指标，返回 (dif, dea, histogram)"""
    ema_fast = ema(data, fast)
    ema_slow = ema(data, slow)
    dif = ema_fast - ema_slow
    dea = ema(dif, signal)
    hist = (dif - dea) * 2
    return dif, dea, hist


def boll(
    data: ArrayLike,
    period: int = 20,
    nbdev: float = 2.0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """布林带，返回 (upper, middle, lower)"""
    s = pd.Series(data)
    middle = s.rolling(period).mean().values
    std = s.rolling(period).std().values
    upper = middle + nbdev * std
    lower = middle - nbdev * std
    return upper, middle, lower


def atr(high: ArrayLike, low: ArrayLike, close: ArrayLike, period: int = 14) -> np.ndarray:
    """真实波幅均值"""
    h = pd.Series(high)
    l = pd.Series(low)
    c = pd.Series(close)
    tr = pd.concat([
        h - l,
        (h - c.shift()).abs(),
        (l - c.shift()).abs(),
    ], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / period, min_periods=period, adjust=False).mean().values


def keltner(
    high: ArrayLike,
    low: ArrayLike,
    close: ArrayLike,
    ema_period: int = 20,
    atr_period: int = 10,
    multiplier: float = 1.5,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """肯特纳通道，返回 (upper, middle, lower)"""
    middle = ema(close, ema_period)
    atr_val = atr(high, low, close, atr_period)
    upper = middle + multiplier * atr_val
    lower = middle - multiplier * atr_val
    return upper, middle, lower


def cross_above(a: ArrayLike, b: ArrayLike) -> bool:
    """判断 a 是否上穿 b（前一根 a<=b，当前 a>b）"""
    if len(a) < 2 or len(b) < 2:
        return False
    return a[-2] <= b[-2] and a[-1] > b[-1]


def cross_below(a: ArrayLike, b: ArrayLike) -> bool:
    """判断 a 是否下穿 b（前一根 a>=b，当前 a<b）"""
    if len(a) < 2 or len(b) < 2:
        return False
    return a[-2] >= b[-2] and a[-1] < b[-1]
