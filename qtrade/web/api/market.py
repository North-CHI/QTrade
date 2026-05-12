"""
行情数据 API
"""
from flask import Blueprint, jsonify, request

market_bp = Blueprint("market", __name__)


@market_bp.route("/daily/<symbol>")
def get_daily(symbol):
    dm = __import__("flask").current_app.config["DM"]
    start = request.args.get("start")
    end = request.args.get("end")
    df = dm.get_daily(symbol, start, end)
    if df.empty:
        return jsonify([])
    records = df.to_dict(orient="records")
    for r in records:
        for k, v in r.items():
            if hasattr(v, "item"):
                r[k] = v.item()
    return jsonify(records)


@market_bp.route("/symbols")
def get_symbols():
    dm = __import__("flask").current_app.config["DM"]
    return jsonify(dm.get_symbols())