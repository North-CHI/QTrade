"""
Flask + SocketIO Web 应用
"""
from pathlib import Path
from flask import Flask, send_from_directory
from flask_socketio import SocketIO


def create_app(dm, pm, om, rm, ee):
    """创建 Flask 应用，注入各管理器实例"""
    frontend_dist = Path(__file__).parent / "frontend" / "dist"
    app = Flask(__name__, static_folder=str(frontend_dist), static_url_path="")
    app.config["SECRET_KEY"] = "qtrade-secret"

    socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")

    # 注入管理器到 app.config 供蓝图使用
    app.config["DM"] = dm
    app.config["PM"] = pm
    app.config["OM"] = om
    app.config["RM"] = rm
    app.config["EE"] = ee

    # 注册蓝图
    from qtrade.web.api.account import account_bp
    from qtrade.web.api.market import market_bp
    from qtrade.web.api.order import order_bp
    from qtrade.web.api.strategy import strategy_bp

    app.register_blueprint(account_bp, url_prefix="/api")
    app.register_blueprint(market_bp, url_prefix="/api")
    app.register_blueprint(order_bp, url_prefix="/api")
    app.register_blueprint(strategy_bp, url_prefix="/api")

    # ── WebSocket 事件 ──
    @socketio.on("connect")
    def on_connect():
        pass

    @socketio.on("disconnect")
    def on_disconnect():
        pass

    @socketio.on("subscribe")
    def on_subscribe(data):
        pass

    # ── 事件引擎 → SocketIO 推送 ──
    from qtrade.core.event import EventType, Event

    def _push(event_type_name, data):
        socketio.emit(event_type_name, data)

    def _on_order(event: Event):
        order = event.data
        _push("order_update", {
            "order_id": order.order_id, "symbol": order.symbol,
            "direction": order.direction.value, "status": order.status.value,
            "volume": order.volume, "filled_volume": order.filled_volume,
            "filled_price": order.filled_price, "reason": order.reason,
        })

    def _on_trade(event: Event):
        trade = event.data
        _push("trade_update", {
            "trade_id": trade.trade_id, "order_id": trade.order_id,
            "symbol": trade.symbol, "direction": trade.direction.value,
            "price": trade.price, "volume": trade.volume,
        })

    def _on_position(event: Event):
        pos = event.data
        _push("position_update", {
            "symbol": pos.symbol, "quantity": pos.quantity,
            "avg_price": pos.avg_price, "market_value": pos.market_value,
        })

    def _on_account(event: Event):
        acc = event.data
        _push("account_update", {
            "cash": acc.cash, "total_value": acc.total_value,
            "available_cash": acc.available_cash, "positions_value": acc.positions_value,
        })

    ee.register(EventType.ORDER_FILLED, _on_order)
    ee.register(EventType.ORDER_REJECTED, _on_order)
    ee.register(EventType.ORDER_SUBMITTED, _on_order)
    ee.register(EventType.TRADE, _on_trade)
    ee.register(EventType.POSITION_UPDATE, _on_position)
    ee.register(EventType.ACCOUNT_UPDATE, _on_account)

    def _on_log(event: Event):
        data = event.data
        msg = data if isinstance(data, str) else str(data)
        _push("log_update", {"level": "info", "message": msg, "source": event.event_type.value})

    def _on_error(event: Event):
        data = event.data
        msg = data.get("error", str(data)) if isinstance(data, dict) else str(data)
        source = data.get("source", "") if isinstance(data, dict) else ""
        _push("log_update", {"level": "error", "message": msg, "source": source})

    ee.register(EventType.LOG, _on_log)
    ee.register(EventType.ERROR, _on_error)

    # ── Serve Vue 前端（生产模式）──
    @app.route("/")
    @app.route("/<path:path>")
    def serve_frontend(path="index.html"):
        if frontend_dist.exists():
            return send_from_directory(str(frontend_dist), path)
        return "Frontend not built. Run: cd qtrade/web/frontend && npm run build", 404

    return app, socketio