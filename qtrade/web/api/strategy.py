"""
策略/回测 API - 回测在后台线程运行，进度通过 WebSocket 推送
"""
import threading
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


def _calc_benchmark_nav(dm, symbol, start_date, end_date):
    """计算参考股票的累计收益率曲线"""
    if not symbol:
        return None
    df = dm.get_daily(symbol, start_date, end_date)
    if df.empty:
        return None
    closes = df["close"].values
    dates = df["date"].values
    # 累计净值：每天收盘价 / 第一天收盘价
    base_price = closes[0]
    nav_list = []
    for i in range(len(closes)):
        cum_return = round((closes[i] / base_price - 1) * 100, 2)
        nav_list.append({"date": str(dates[i]), "cum_return_pct": cum_return})
    return nav_list


@strategy_bp.route("/backtest", methods=["POST"])
def run_backtest_api():
    data = request.json
    strategy_name = data.get("strategy", "double_ma")
    start_date = data.get("start_date", "2024-01-01")
    end_date = data.get("end_date", "2024-12-31")
    capital = float(data.get("capital", 1_000_000))
    benchmark = data.get("benchmark", "").strip()

    cls = STRATEGIES.get(strategy_name)
    if cls is None:
        return jsonify({"error": f"未知策略: {strategy_name}"}), 400

    strategy = cls()
    app = __import__("flask").current_app
    socketio = app.extensions.get("socketio")
    dm = app.config["DM"]

    def _progress_fn(bar_count, total_bars, current_date):
        if socketio:
            percent = int(bar_count / max(total_bars, 1) * 100)
            socketio.emit("backtest_progress", {
                "step": f"运行至 {current_date}",
                "percent": percent,
                "bar_count": bar_count,
                "total_bars": total_bars,
            })

    def _run():
        # 推送"准备数据"阶段
        if socketio:
            socketio.emit("backtest_progress", {"step": "准备数据中...", "percent": 0})
        try:
            result = run_backtest(
                strategy, start_date=start_date, end_date=end_date,
                capital=capital, progress_fn=_progress_fn,
            )
            # 计算参考股票累计收益率
            benchmark_nav = _calc_benchmark_nav(dm, benchmark, start_date, end_date)
            if benchmark_nav:
                result["benchmark_nav"] = benchmark_nav
                result["benchmark_symbol"] = benchmark
            if socketio:
                socketio.emit("backtest_progress", {"step": "回测完成", "percent": 100})
                socketio.emit("backtest_result", result)
        except Exception as e:
            if socketio:
                socketio.emit("backtest_result", {"error": str(e)})

    t = threading.Thread(target=_run, daemon=True)
    t.start()
    return jsonify({"status": "started"})