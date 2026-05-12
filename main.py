"""
QTrade 量化交易系统 - 主入口
"""
import json
import argparse
import time
from qtrade.core.event import EventEngine, Event, EventType
from qtrade.core.logger import setup_logger
from qtrade.core.config import PROJECT_ROOT, CONFIG_DIR
from qtrade.data.manager import DataManager
from qtrade.trade.mock_gateway import MockGateway
from qtrade.trade.order_manager import OrderManager
from qtrade.trade.position_manager import PositionManager
from qtrade.trade.gateway import Direction
from qtrade.risk.manager import RiskManager
from qtrade.risk.rules import (
    StopLossRule, StopProfitRule, PositionLimitRule,
    CashAvailableRule, SellQuantityRule,
    MaxDrawdownRule, CircuitBreakerRule,
)


def load_config(name: str = "trade") -> dict:
    config_path = CONFIG_DIR / f"{name}.json"
    with open(config_path) as f:
        return json.load(f)


def init_trading(config: dict, ee: EventEngine):
    """初始化交易引擎组件"""
    dm = DataManager()
    dm.init()

    gateway = MockGateway(ee, dm)
    gateway.connect(config)

    pm = PositionManager(ee, config["initial_capital"])

    rm = RiskManager(ee, pm)
    rm.add_rule(CashAvailableRule())
    rm.add_rule(SellQuantityRule())
    rm.add_rule(StopLossRule(config["risk"]["stop_loss_ratio"]))
    rm.add_rule(StopProfitRule(config["risk"]["stop_profit_ratio"]))
    rm.add_rule(PositionLimitRule(config["risk"]["position_limit_ratio"]))
    rm.add_rule(MaxDrawdownRule(config["risk"]["max_drawdown_ratio"]))
    rm.add_rule(CircuitBreakerRule(
        config["risk"]["circuit_breaker_loss_count"],
        config["risk"]["circuit_breaker_pause_minutes"],
    ))

    om = OrderManager(ee, gateway, rm)
    return dm, gateway, pm, rm, om


def main():
    parser = argparse.ArgumentParser(description="QTrade 量化交易系统")
    parser.add_argument("--web", action="store_true", help="启动 Web 监控界面")
    parser.add_argument("--mode", default="demo", help="运行模式: demo/web")
    args = parser.parse_args()

    logger = setup_logger()
    trade_config = load_config("trade")
    logger.info(f"QTrade 系统启动 | 模式: {trade_config['gateway']} | 项目目录: {PROJECT_ROOT}")

    ee = EventEngine()
    dm, gateway, pm, rm, om = init_trading(trade_config, ee)

    # 注册日志处理器
    def on_log(event: Event):
        logger.info(f"[事件] {event.event_type.value} | {event.data}")
    def on_error(event: Event):
        logger.error(f"[错误] {event.data}")

    ee.register(EventType.LOG, on_log)
    ee.register(EventType.ERROR, on_error)
    ee.start()
    logger.info("事件引擎已启动")

    if args.web or args.mode == "web":
        # Web 模式
        web_config = load_config("web")
        from qtrade.web.app import create_app
        app, socketio = create_app(dm, pm, om, rm, ee)
        logger.info(f"Web 服务启动: http://{web_config['host']}:{web_config['port']}")
        socketio.run(app, host=web_config["host"], port=web_config["port"], debug=web_config["debug"])
    else:
        # Demo 模式
        gateway.subscribe(["SZ000001"])

        order = om.submit_order("SZ000001", Direction.BUY, 1000)
        logger.info(f"买入结果: {order}")

        time.sleep(2)

        om.submit_order("SZ000001", Direction.SELL, 500)

        time.sleep(2)

        acc = pm.get_account()
        logger.info(f"最终账户: 资金={acc.cash:.2f} 总值={acc.total_value:.2f}")

        ee.stop()
        gateway.disconnect()
        dm.close()
        logger.info("系统退出")


if __name__ == "__main__":
    main()