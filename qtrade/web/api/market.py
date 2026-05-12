"""
行情数据 API
"""
from flask import Blueprint, jsonify, request
import pandas as pd

market_bp = Blueprint("market", __name__)


def _resample_weekly(df):
    """日K → 周K"""
    df = df.copy()
    df["week"] = pd.to_datetime(df["date"]).dt.to_period("W").astype(str)
    grouped = df.groupby("week").agg(
        date=("date", "last"),
        open=("open", "first"),
        high=("high", "max"),
        low=("low", "min"),
        close=("close", "last"),
        volume=("volume", "sum"),
        amount=("amount", "sum"),
    ).reset_index(drop=True)
    return grouped


def _resample_monthly(df):
    """日K → 月K"""
    df = df.copy()
    df["month"] = pd.to_datetime(df["date"]).dt.to_period("M").astype(str)
    grouped = df.groupby("month").agg(
        date=("date", "last"),
        open=("open", "first"),
        high=("high", "max"),
        low=("low", "min"),
        close=("close", "last"),
        volume=("volume", "sum"),
        amount=("amount", "sum"),
    ).reset_index(drop=True)
    return grouped


@market_bp.route("/daily/<symbol>")
def get_daily(symbol):
    dm = __import__("flask").current_app.config["DM"]
    start = request.args.get("start")
    end = request.args.get("end")
    freq = request.args.get("freq", "daily")

    df = dm.get_daily(symbol, start, end)
    if df.empty:
        return jsonify([])

    if freq == "weekly":
        df = _resample_weekly(df)
    elif freq == "monthly":
        df = _resample_monthly(df)

    records = df.to_dict(orient="records")
    for r in records:
        for k, v in r.items():
            if hasattr(v, "item"):
                r[k] = v.item()
    return jsonify(records)


@market_bp.route("/min/<symbol>")
def get_min(symbol):
    """获取指定日期的1分钟K线数据"""
    dm = __import__("flask").current_app.config["DM"]
    date = request.args.get("date")
    df = dm.get_min(symbol, freq="1")
    if df.empty:
        return jsonify({"error": "无分钟数据，请先下载"})

    if date:
        df = df[df["datetime"].str[:10] == date]

    if df.empty:
        return jsonify({"error": f"指定日期 {date} 无数据"})

    # 分时图需要的字段
    records = []
    for _, row in df.iterrows():
        records.append({
            "time": row["datetime"][11:] if len(row["datetime"]) > 10 else row["datetime"],
            "datetime": row["datetime"],
            "close": row["close"] if row["close"] != 0 else row["open"],
            "open": row["open"],
            "high": row["high"],
            "low": row["low"],
            "volume": row["volume"],
            "amount": row["amount"],
        })
    # 计算均价（累计成交额 / 累计成交量）
    cum_amount = 0
    cum_volume = 0
    for r in records:
        cum_amount += r["amount"]
        cum_volume += r["volume"]
        r["avg_price"] = cum_amount / cum_volume if cum_volume > 0 else r["close"]

    return jsonify(records)


@market_bp.route("/min_dates/<symbol>")
def get_min_dates(symbol):
    """获取分钟数据可用的日期列表"""
    dm = __import__("flask").current_app.config["DM"]
    df = dm.get_min(symbol, freq="1")
    if df.empty:
        return jsonify([])
    dates = sorted(df["datetime"].str[:10].unique().tolist())
    return jsonify(dates)


@market_bp.route("/symbols")
def get_symbols():
    dm = __import__("flask").current_app.config["DM"]
    return jsonify(dm.get_symbols())