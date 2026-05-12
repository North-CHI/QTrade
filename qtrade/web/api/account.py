"""
账户/持仓 API
"""
from flask import Blueprint, jsonify, request
from qtrade.core.config import LOG_DIR

account_bp = Blueprint("account", __name__)


@account_bp.route("/account")
def get_account():
    pm = __import__("flask").current_app.config["PM"]
    acc = pm.get_account()
    return jsonify({
        "cash": acc.cash,
        "total_value": acc.total_value,
        "available_cash": acc.available_cash,
        "positions_value": acc.positions_value,
        "drawdown": pm.get_drawdown(),
    })


@account_bp.route("/positions")
def get_positions():
    pm = __import__("flask").current_app.config["PM"]
    positions = pm.get_positions()
    return jsonify([
        {
            "symbol": p.symbol,
            "quantity": p.quantity,
            "avg_price": p.avg_price,
            "market_value": p.market_value,
        }
        for p in positions.values()
    ])


@account_bp.route("/logs")
def get_logs():
    """读取最近N条日志"""
    lines = int(request.args.get("lines", 100))
    log_path = LOG_DIR / "qtrade.log"
    if not log_path.exists():
        return jsonify([])
    with open(log_path, encoding="utf-8", errors="replace") as f:
        all_lines = f.readlines()
    recent = all_lines[-lines:]
    return jsonify([line.rstrip() for line in recent])