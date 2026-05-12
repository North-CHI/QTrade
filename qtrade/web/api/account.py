"""
账户/持仓 API
"""
from flask import Blueprint, jsonify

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