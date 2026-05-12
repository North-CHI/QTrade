# QTrade 量化交易系统

## 使用说明

### 1. 环境准备

- **Python**: 3.11（虚拟环境位于 `venv/`）
- **Node.js**: v22.14.0（位于 `D:\NodeJS\node-v22.14.0-win-x64\`，使用前需设置 PATH）

```bash
# 激活 Python 虚拟环境
source venv/Scripts/activate

# 设置 Node.js PATH（前端开发时需要）
export PATH="/d/NodeJS/node-v22.14.0-win-x64:$PATH"
```

### 2. 运行模式

#### Demo 模式（控制台演示）

```bash
python main.py
```

自动执行一次买入→卖出演示，输出账户/持仓变化到控制台。

#### Web 监控模式

```bash
python main.py --web
```

启动 Flask + SocketIO 服务，浏览器访问 http://127.0.0.1:5000 。

页面功能：
| 页面 | 功能 |
|------|------|
| Dashboard | 账户概览、持仓列表、近期交易 |
| Market | K线图表（日K/周K/月K/分时），支持滚轮缩放和拖拽平移 |
| Orders | 下单（买入/卖出）、订单列表 |
| Backtest | 选择策略→配置参数→参考股票→运行回测→进度条→累计收益率曲线（含参考股票对比） |
| Risk | 回撤监控条、7条风控规则状态 |

页面底部有可折叠的实时日志面板，显示系统运行日志。

#### 前端开发模式

```bash
# 先启动 Flask 后端
python main.py --web

# 再启动 Vite 前端（另一个终端）
cd qtrade/web/frontend
npm run dev
# 访问 http://localhost:3000（Vite 代理 /api 到 Flask 5000）
```

### 3. 数据管理

```python
from qtrade.data.manager import DataManager

dm = DataManager()
dm.init()

# 下载日K数据（mootdx TCP源，最稳定）
dm.sync_daily("000001", start_date="20200101")  # AKShare 纯数字代码

# 查询日K（本地无数据自动下载）
df = dm.get_daily("SZ000001", start="2024-01-01", end="2024-12-31")

# 下载分钟K数据（新浪源）
dm.sync_min("000001", freq="1")

# 查询分钟K（本地无数据自动下载）
df = dm.get_min("SZ000001", freq="1")

# 查询本地已有股票代码
symbols = dm.get_symbols()

dm.close()
```

### 4. 回测

```python
from qtrade.strategy.examples import DoubleMAStrategy, RSIStrategy, BollStrategy
from qtrade.backtest.engine import run_backtest

strategy = DoubleMAStrategy()
result = run_backtest(strategy, start_date="2024-01-01", end_date="2024-12-31")
print(result)  # total_return, sharpe, max_drawdown, win_rate, daily_nav 等
```

也可通过 Web 界面的 Backtest 页面运行。回测在后台线程执行，进度通过 WebSocket 实时推送：
- 进度条显示百分比和当前运行到的交易日
- 结果包含每日净值数据 (`daily_nav`)，前端渲染累计收益率曲线
- 可设置参考股票代码，曲线中叠加参考股票的累计收益率做对比

### 5. 实盘交易（模拟模式）

```python
from qtrade.core.event import EventEngine
from qtrade.trade.mock_gateway import MockGateway
from qtrade.trade.order_manager import OrderManager
from qtrade.trade.position_manager import PositionManager
from qtrade.trade.gateway import Direction
from qtrade.risk.manager import RiskManager
from qtrade.risk.rules import CashAvailableRule, SellQuantityRule

ee = EventEngine()
dm = DataManager(); dm.init()
gw = MockGateway(ee, dm); gw.connect({"initial_capital": 1000000})
pm = PositionManager(ee, 1000000)
rm = RiskManager(ee, pm)
rm.add_rule(CashAvailableRule())
rm.add_rule(SellQuantityRule())
om = OrderManager(ee, gw, rm)

ee.start()

# 买入
om.submit_order("SZ000001", Direction.BUY, 1000)

# 卖出
om.submit_order("SZ000001", Direction.SELL, 500)

# 查询
account = pm.get_account()
position = pm.get_position("SZ000001")

ee.stop()
dm.close()
```

### 6. XTP 实盘接入（需安装 SDK）

```bash
# 从 GitHub 下载 xtp_api .whl 文件手动安装
pip install xtp_api-xxx.whl
```

然后在代码中使用 `XtpGateway` 替代 `MockGateway`，配置 XTP 服务器地址/账户信息。

### 7. 配置文件

| 文件 | 内容 |
|------|------|
| `configs/trade.json` | 网关类型、初始资金、风控参数 |
| `configs/web.json` | Web 服务 host/port/debug/cors |

---

## 系统设计原理与架构

### 总体架构：事件驱动

系统核心是 `EventEngine`（线程驱动的队列式事件引擎），所有模块通过事件进行通信：

```
策略信号 → EventEngine → 风控检查 → OrderManager → Gateway → 成交回报 → EventEngine → 持仓更新 → Web推送
```

事件流避免了模块间的直接耦合，每个组件只需注册/监听特定 EventType。

### 模块架构

```
qtrade/
├── core/               # 基础框架
│   ├── event.py        # 事件引擎（EventType枚举 + Event数据类 + EventEngine线程队列）
│   ├── logger.py       # 日志（控制台+文件双输出）
│   └── config.py       # 全局配置（PROJECT_ROOT, DB_PATH等）
│
├── data/               # 数据模块
│   ├── database.py     # SQLite引擎（WAL模式，bar_daily/bar_min表，线程安全连接）
│   ├── downloader.py   # 多源下载器（日K: mootdx→EM→新浪；分钟K: 新浪→EM）
│   └── manager.py      # DataManager（统一查询接口，本地无数据自动下载）
│
├── strategy/           # 策略模块
│   ├── base.py         # StrategyBase(ABC) — 用户只需实现 init() 和 on_bar()
│   ├── indicators.py   # 技术指标库（ma/ema/rsi/macd/boll/atr/keltner/cross_above/cross_below）
│   └── examples.py     # 3个示例策略（DoubleMA/RSI/Boll）
│
├── backtest/           # 回测模块
│   ├── data_adapter.py # Rqalpha数据适配（SqliteDayBarStore → numpy；手动初始化BaseDataSource绕开bundle依赖）
│   └── engine.py       # run_backtest() — monkey-patch注入数据源，进度回调，提取daily_nav
│
├── trade/              # 执行模块
│   ├── gateway.py      # BaseGateway(ABC) + XtpGateway骨架 + 数据类型（OrderData/TradeData/PositionData/AccountData）
│   ├── mock_gateway.py # MockGateway — 下单即成交（最近收盘价），不追踪持仓/资金
│   ├── order_manager.py # 订单管理器 — submit_order→风控→网关，追踪订单生命周期
│   └── position_manager.py # 持仓管理器 — **单一数据源**，从TRADE事件更新持仓/资金
│
├── risk/               # 风控模块
│   ├── rules.py        # 7条规则（CashAvailable/SellQuantity/StopLoss/StopProfit/PositionLimit/MaxDrawdown/CircuitBreaker）
│   └── manager.py      # RiskManager — check_order(下单前) + on_bar(K线回调触发止损止盈)
│
└── web/                # Web监控
    ├── app.py          # Flask+SocketIO，注册蓝图+WebSocket推送（行情/订单/持仓/资金/日志）
    ├── api/            # 4个蓝图（account/market/order/strategy）
    └── frontend/       # Vue3+Vite+ECharts（5页面+日志面板，深色主题）
```

### 关键设计决策

#### 1. 事件驱动解耦

`EventType` 枚举定义了系统所有事件类型（行情/交易/账户/策略/系统共17种）。模块间不直接调用，而是通过 `EventEngine.register()` 注册处理器、`EventEngine.put()` 发送事件。好处：
- 新增模块只需注册新事件，不修改已有代码
- 事件引擎线程异步处理，不阻塞主逻辑
- 方便扩展（如新增XTP行情推送，只需注册TICK事件处理器）

#### 2. PositionManager 单一数据源

持仓和资金只由 `PositionManager` 追踪，`MockGateway` 不独立维护。这是为了避免双数据源冲突：
- `MockGateway` 只负责模拟成交，发出 `TRADE` 事件
- `PositionManager` 收到 `TRADE` 事件后更新持仓和资金
- Web API 从 `PositionManager` 读取数据
- 风控规则从 `PositionManager` 获取持仓/资金信息做检查

#### 3. 风控前置

所有下单请求经过 `RiskManager.check_order()` 才发送到 Gateway。规则链式检查，任一拒绝则订单被拒绝（ORDER_REJECTED事件）。止损/止盈等被动规则通过 `on_bar()` K线回调检测触发条件，自动生成卖出订单。

#### 4. 回测数据源注入

Rqalpha 默认依赖官方数据 bundle，但我们需要用 SQLite 本地数据。通过 monkey-patch `Environment.__init__` 在其完成初始化后替换 `data_source`，绕开 bundle 依赖。`QtradeDataSource` 手动初始化 `BaseDataSource` 的内部属性（`_day_bar_stores`、`_calendar_store`、`_instruments`），实现自定义数据注入。

#### 5. 策略代码转换

`StrategyBase` 的 `init()/on_bar()` 方法直接被 rqalpha 的 `init(context)/handle_bar(context, bar_dict)` 调用。策略实例通过 `_strategy_to_code()` 生成极简桥接代码：
```python
def init(context):
    context._strategy = _STRATEGY_INSTANCE_
    context._strategy.init()
    context._bar_count = 0
    context._total_bars = _TOTAL_BARS_

def handle_bar(context, bar_dict):
    context._strategy.bind(context, bar_dict)
    context._strategy.on_bar(bar_dict)
    context._bar_count += 1
    if hasattr(_builtins_, '_BT_PROGRESS_FN_') and _builtins_._BT_PROGRESS_FN_:
        _builtins_._BT_PROGRESS_FN_(context._bar_count, context._total_bars, str(context.now))
```
无需正则提取源码（早期方案有Bug），直接调用即可。

#### 6. Symbol 格式统一

系统中 symbol 格式统一为 `SH600000`/`SZ000001`/`BJ832000`（带交易所前缀）。代码规则：
- 上交所：6(主板)、5(ETF/基金)、9(科创板) → SH
- 深交所：0(主板)、1(ETF)、3(创业板) → SZ
- 北交所：8 → BJ

AKShare 使用纯数字（如 `000001`），mootdx 也使用纯数字。`_normalize_symbol()` 和 `_to_mootdx_symbol()` 负责格式转换。

#### 7. 数据源多源自动切换

参考 `simonlin1212/a-stock-data` 的数据源优先级方案：

**日K线**：mootdx(TCP通达信) → 东方财富(EM) → 新浪
- mootdx 通过 TCP 7709 端口直连通达信服务器，极稳定，不会被封IP
- 东方财富/新浪为 HTTP 备用源

**分钟K线**：新浪(`stock_zh_a_minute`) → 东方财富(`stock_zh_a_hist_min_em`)
- 新浪源返回完整 OHLC+datetime+amount 数据，覆盖股票+ETF+指数
- 东方财富当前连接不稳定，作为备用
- mootdx 的 `minutes()` 方法缺少 OHLC 数据，不适合分时图

每个源失败时自动切换下一个，所有源都失败才返回空结果。

#### 8. 回测进度与异步执行

回测在后台线程运行（`threading.Thread`），POST `/api/backtest` 立即返回 `{status: "started"}`。进度通过 SocketIO `backtest_progress` 事件推送（百分比+当前交易日），结果通过 `backtest_result` 事件推送。交易日总数通过 SQL 查询 `SELECT COUNT(DISTINCT date) FROM bar_daily` 计算。

#### 9. 回测结果可视化

回测结果包含 `daily_nav` 数组（每日日期+净值+日收益率），前端渲染累计收益率曲线 `(nav-1)*100%`。可选设置参考股票（benchmark），后端从 DataManager 获取参考股票日K数据计算其累计收益率，叠加在同一曲线图中对比。

#### 10. SQLite 线程安全

SQLite 单连接在多线程（Flask + SocketIO）中使用 `check_same_thread=False`，并通过 `_ensure_conn()` 自动重连（`SELECT 1` 测试）。避免 Flask debug reloader 导致的子进程 DB 连接失效问题。

### EventType 全表

| 类别 | 事件 | 值 | 说明 |
|------|------|-----|------|
| 行情 | TICK | tick | Tick行情 |
| 行情 | BAR | bar | K线行情 |
| 交易 | ORDER | order | 通用订单 |
| 交易 | ORDER_SUBMITTED | order_submitted | 订单提交 |
| 交易 | ORDER_CANCELLED | order_cancelled | 订单撤销 |
| 交易 | ORDER_FILLED | order_filled | 订单成交 |
| 交易 | ORDER_REJECTED | order_rejected | 订单拒绝 |
| 交易 | TRADE | trade | 成交回报 |
| 账户 | POSITION_UPDATE | position_update | 持仓变动 |
| 账户 | ACCOUNT_UPDATE | account_update | 资金变动 |
| 策略 | SIGNAL | signal | 策略信号 |
| 系统 | TIMER | timer | 定时器 |
| 系统 | LOG | log | 日志 |
| 系统 | ERROR | error | 错误 |

### Web API 全表

| 方法 | 路径 | 功能 |
|------|------|------|
| GET | /api/account | 账户信息（cash/total_value/drawdown） |
| GET | /api/positions | 持仓列表 |
| GET | /api/orders | 全部订单（可按symbol过滤） |
| GET | /api/orders/active | 未完成订单 |
| GET | /api/trades | 成交记录 |
| GET | /api/logs | 历史日志（limit参数） |
| GET | /api/daily/<symbol> | 日K数据（start/end/freq参数，freq支持daily/weekly/monthly） |
| GET | /api/min/<symbol> | 分钟K数据（date参数，指定某天的分时数据） |
| GET | /api/min_dates/<symbol> | 分钟数据可用日期列表 |
| GET | /api/symbols | 已有股票代码列表 |
| GET | /api/strategies | 可用策略列表 |
| POST | /api/order | 下单（symbol/direction/volume/price） |
| DELETE | /api/order/<id> | 撤单 |
| POST | /api/backtest | 运行回测（strategy/start_date/end_date/capital/benchmark），异步执行 |

### WebSocket 事件

| 事件名 | 方向 | 数据 |
|--------|------|------|
| backtest_progress | server→client | {step, percent, bar_count, total_bars} |
| backtest_result | server→client | 回测结果（含 daily_nav/benchmark_nav） |
| bar_update | server→client | K线数据推送 |
| order_update | server→client | 订单状态变更 |
| trade_update | server→client | 成交推送 |
| position_update | server→client | 持仓变更 |
| account_update | server→client | 资金变更 |
| log_message | server→client | 实时日志 |

### 数据库表结构

| 表 | 字段 | 说明 |
|-----|------|------|
| bar_daily | symbol, date, open, high, low, close, volume, amount, turnover | 日K线 |
| bar_min | symbol, datetime, freq, open, high, low, close, volume, amount | 分钟K线 |

SQLite 使用 WAL 模式，支持并发读写。

### 风控规则参数

| 规则 | 参数 | 默认值 | 说明 |
|------|------|--------|------|
| CashAvailable | — | — | 买入时可用资金 >= 订单成本 |
| SellQuantity | — | — | 卖出数量 <= 持仓数量 |
| StopLoss | ratio | 0.05 | 价格跌破均价×(1-ratio)触发卖出 |
| StopProfit | ratio | 0.10 | 价格涨破均价×(1+ratio)触发卖出 |
| PositionLimit | ratio | 0.30 | 单标的市值不超过总资金×ratio |
| MaxDrawdown | ratio | 0.15 | 组合回撤超过ratio全部清仓 |
| CircuitBreaker | loss_count/pause_minutes | 3/30 | 连续亏损N次暂停交易 |

参数通过 `configs/trade.json` 的 `risk` 字段配置。

### 第三方依赖

| 包 | 版本 | 用途 |
|-----|------|------|
| rqalpha | 6.1.4 | 回测引擎 |
| akshare | — | 历史数据下载（东方财富/新浪） |
| mootdx | 0.11.7 | 日K数据下载（TCP通达信协议） |
| flask | 3.1.3 | Web后端 |
| flask-socketio | 5.6.1 | WebSocket推送 |
| flask-cors | — | CORS支持 |
| echarts | — | 前端K线/收益曲线图表 |
| vue-router | 4 | 前端路由 |
| socket.io-client | — | 前端WebSocket |

### 项目目录

```
D:\Desktop\量化vnPY\
├── venv/                          # Python 3.11 虚拟环境
├── qtrade/                        # 源码包
│   ├── core/                      # 基础框架
│   ├── data/                      # 数据模块
│   ├── strategy/                  # 策略模块
│   ├── backtest/                  # 回测模块
│   ├── trade/                     # 执行模块
│   ├── risk/                      # 风控模块
│   └── web/                       # Web监控
│       ├── app.py                 # Flask主应用
│       ├── api/                   # API蓝图
│       └── frontend/              # Vue3前端
│           └── dist/              # 构建产物
├── configs/                       # 配置文件
│   ├── trade.json                 # 交易配置
│   └── web.json                   # Web配置
├── data/                          # 数据目录
│   └── qtrade.db                  # SQLite数据库
├── logs/                          # 日志目录
│   └── qtrade.log                 # 日志文件
├── main.py                        # 主入口
└── README.md                      # 本文档
```

### 数据源优先级参考

本项目的数据源优先级参考了 [a-stock-data](https://github.com/simonlin1212/a-stock-data) 仓库的设计：

| 优先级 | 源 | 协议 | IP封禁风险 |
|--------|-----|------|-----------|
| 1 | mootdx | TCP(7709) | 极低 |
| 2 | 新浪 | HTTP | 低 |
| 3 | 东方财富 | HTTP | 中 |