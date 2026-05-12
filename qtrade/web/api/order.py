"""
订单 API
"""
from flask import Blueprint, jsonify, request
from qtrade.trade.gateway import Direction

order_bp = Blueprint("order", __name__)


@order_bp.route("/orders")
def get_orders():
    om = __import__("flask").current_app.config["OM"]
    symbol = request.args.get("symbol")
    orders = om.get_orders(symbol)
    return jsonify([
        {
            "order_id": o.order_id, "symbol": o.symbol,
            "direction": o.direction.value, "price": o.price,
            "volume": o.volume, "status": o.status.value,
            "filled_volume": o.filled_volume, "filled_price": o.filled_price,
            "reason": o.reason,
        }
        for o in orders
    ])


@order_bp.route("/orders/active")
def get_active_orders():
    om = __import__("flask").current_app.config["OM"]
    orders = om.get_active_orders()
    return jsonify([
        {
            "order_id": o.order_id, "symbol": o.symbol,
            "direction": o.direction.value, "price": o.price,
            "volume": o.volume, "status": o.status.value,
        }
        for o in orders
    ])


@order_bp.route("/order", methods=["POST"])
def submit_order():
    om = __import__("flask").current_app.config["OM"]
    data = request.json
    symbol = data.get("symbol")
    direction = Direction.BUY if data.get("direction") == "buy" else Direction.SELL
    volume = int(data.get("volume", 0))
    price = float(data.get("price", 0))
    order = om.submit_order(symbol, direction, volume, price)
    return jsonify({
        "order_id": order.order_id, "symbol": order.symbol,
        "direction": order.direction.value, "status": order.status.value,
        "reason": order.reason,
    })


@order_bp.route("/order/<order_id>", methods=["DELETE"])
def cancel_order(order_id):
    om = __import__("flask").current_app.config["OM"]
    om.cancel_order(order_id)
    return jsonify({"order_id": order_id, "action": "cancel_requested"})