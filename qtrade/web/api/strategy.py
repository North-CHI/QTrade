"""
策略/回测 API
"""
from flask import Blueprint, jsonify, request
from qtrade.strategy.examples import DoubleMAStrategy, RSIStrategy, BollStrategy
from qtrade.backtest.engine import run_backtest

strategy_bp = Blueprint("strategy", __name__)

STRATEGIES = {
    "double_ma": DoubleMAStrategy,
    "rsi": RSIStrategy,
    "boll": BollStrategy,
}


@strategy_bp.route("/strategies")
def get_strategies():
    return jsonify([
        {"name": k, "description": v.__doc__ or v.__name__}
        for k, v in STRATEGIES.items()
    ])


@strategy_bp.route("/backtest", methods=["POST"])
def run_backtest_api():
    data = request.json
    strategy_name = data.get("strategy", "double_ma")
    start_date = data.get("start_date", "2024-01-01")
    end_date = data.get("end_date", "2024-12-31")
    capital = float(data.get("capital", 1_000_000))

    cls = STRATEGIES.get(strategy_name)
    if cls is None:
        return jsonify({"error": f"未知策略: {strategy_name}"}), 400

    strategy = cls()
    try:
        result = run_backtest(strategy, start_date=start_date, end_date=end_date, capital=capital)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500