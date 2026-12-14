# 多合约组合策略开发教程（`StrategyTemplate`）

本教程以`vnpy_portfoliostrategy`内置的`TrendFollowingStrategy`（源码位于`vnpy_portfoliostrategy/strategies/trend_following_strategy.py`）为例，介绍基于`StrategyTemplate`编写多合约组合策略的标准方式。

## 与单标的CTA策略的核心差异

`StrategyTemplate`面向需要同时管理一篮子合约的组合型策略。与单标的`CtaTemplate`相比，关键差异如下：

| 对比维度 | CTA策略（`CtaTemplate`） | 多合约组合策略（`StrategyTemplate`） |
| --- | --- | --- |
| 交易标的 | 单个`vt_symbol: str` | 多个`vt_symbols: list[str]` |
| K线推送 | `on_bar(bar: BarData)`逐合约推送 | `on_bars(bars: dict[str, BarData])`按同一时间点整体推送 |
| 持仓管理 | 访问`self.pos` | 按合约查询`self.get_pos(vt_symbol)` |
| 调仓方式 | 手动调用`buy`/`sell`/`short`/`cover` | 推荐通过`set_target`+`rebalance_portfolio`自动调仓 |
| 委托与停止单 | 提供`on_order`/`on_trade`与本地停止单`stop=True` | 无`on_order`/`on_trade`与本地停止单；通过`get_pos`/`get_order`查询 |
| 回测支持 | 支持K线与Tick回测 | 仅支持K线回测（`on_tick`仅实盘触发） |

与CTA策略模块不同，多合约组合策略模块在接收K线推送时，是通过`on_bars`回调函数一次性接收该时间点上所有合约的K线数据，而不是通过`on_bar`函数一个个接收（否则无法判断当前时点的K线是否全部走完了）。同时，因为组合策略中需要对多合约同时下单交易，在回测时无法判断某一段K线内部每个合约委托成交的先后时间顺序，因此无法提供`on_order`和`on_trade`函数来获取委托成交推送，而只能在每次`on_bars`回调时通过`get_pos`和`get_order`来进行相关的状态查询。

---

## 策略逻辑概述

`TrendFollowingStrategy`在1分钟K线切片上对组合内每个合约独立计算波动率与动量指标，并采用目标仓位调仓方式执行：

- 波动率过滤（`ATR`）：计算周期为`atr_window`的真实波幅当前值`atr_data`，以及最近`atr_ma_window`根的均值`atr_ma`；仅当`atr_data > atr_ma`时允许新开仓。
- 相对强弱指标（`RSI`）：计算周期为`rsi_window`的相对强弱指标`rsi_data`，以`50 ± rsi_entry`（`rsi_entry`为相对50的偏离阈值）作为多空阈值`rsi_buy`与`rsi_sell`。
- 百分比移动止损：持多时跟踪持仓期间最高价`intra_trade_high`，持空时跟踪最低价`intra_trade_low`，当收盘价相对最高价回撤或相对最低价反弹达到`trailing_percent`（百分比）时将目标仓位归零。

每当收到新的K线切片`bars`时，策略按合约依次计算目标仓位，最后统一调用`self.rebalance_portfolio(bars)`将各合约实际持仓调整至目标仓位：

- 空仓（`current_pos == 0`）：满足`atr_data > atr_ma`时，`rsi_data > rsi_buy`将目标仓位设为`+fixed_size`，`rsi_data < rsi_sell`设为`-fixed_size`，其余情况设为`0`。
- 持多（`current_pos > 0`）：收盘价跌破`intra_trade_high * (1 - trailing_percent / 100)`时，将目标仓位设为`0`。
- 持空（`current_pos < 0`）：收盘价突破`intra_trade_low * (1 + trailing_percent / 100)`时，将目标仓位设为`0`。

> 本示例策略仅用于演示`StrategyTemplate`的截面回调与目标仓位调仓机制，不构成任何交易建议。

---

## 前置条件与文件约定

- 环境依赖：Python 3.13，已安装`vnpy`与`vnpy_portfoliostrategy`。
- 策略文件位置与命名：
  - 自定义策略文件放置在VeighNa运行目录下的[strategies](../app/portfolio_strategy.md#jump)文件夹中，即可被图形界面自动扫描加载。
  - 文件名采用下划线风格（如`trend_following_strategy.py`），类名采用驼峰风格（如`TrendFollowingStrategy`）。
  - 自建策略的类名不要与内置示例策略重名，否则图形界面只会显示其中一个。

---

## 参数与状态变量

虽然策略的参数和变量都从属于策略类，但策略参数是固定的（由交易员从外部指定），而策略变量则在交易的过程中随着策略的状态而变化，所以策略变量一开始只需要初始化为对应的基础类型（例如整数设为`0`，浮点数设为`0.0`，字符串设为`""`）。如果需要策略引擎在运行过程中将它们显示在图形界面上，并在数据刷新、停止策略时保存数值，就需要把参数和变量的名字以字符串形式分别添加到类属性`parameters`与`variables`列表中。

本例的策略参数（`parameters`）如下：

| 参数名 | 默认值 | 说明 |
| --- | --- | --- |
| `price_add` | `5` | 调仓委托相对收盘价的超价幅度 |
| `atr_window` | `22` | ATR指标计算周期 |
| `atr_ma_window` | `10` | ATR均线窗口长度 |
| `rsi_window` | `5` | RSI指标计算周期 |
| `rsi_entry` | `16` | RSI相对50的偏离阈值 |
| `trailing_percent` | `0.8` | 百分比移动止损幅度（`%`） |
| `fixed_size` | `1` | 单个合约目标持仓手数 |

本例的状态变量（`variables`）如下：

| 变量名 | 初始值 | 说明 |
| --- | --- | --- |
| `rsi_buy` | `0` | RSI做多阈值（`50 + rsi_entry`） |
| `rsi_sell` | `0` | RSI做空阈值（`50 - rsi_entry`） |

> **类型限制**：`parameters`和`variables`中声明的自定义字段仅支持`str`、`int`、`float`、`bool`四种基础类型。按合约索引的字典（如`self.ams`、`self.atr_data`）与`PortfolioBarGenerator`实例应在`__init__`中创建。

---

## 分步编写策略

### 1. 导入组件与定义类骨架

```python
from datetime import datetime

from vnpy.trader.utility import ArrayManager
from vnpy.trader.object import TickData, BarData
from vnpy.trader.constant import Direction

from vnpy_portfoliostrategy import StrategyTemplate, StrategyEngine
from vnpy_portfoliostrategy.utility import PortfolioBarGenerator


class TrendFollowingStrategy(StrategyTemplate):
    """ATR-RSI趋势跟踪策略"""

    author = "用Python的交易员"

    atr_window = 22
    atr_ma_window = 10
    rsi_window = 5
    rsi_entry = 16
    trailing_percent = 0.8
    fixed_size = 1
    price_add = 5

    rsi_buy = 0
    rsi_sell = 0

    parameters = [
        "price_add",
        "atr_window",
        "atr_ma_window",
        "rsi_window",
        "rsi_entry",
        "trailing_percent",
        "fixed_size"
    ]
    variables = [
        "rsi_buy",
        "rsi_sell"
    ]
```

### 2. 构造函数与多合约容器初始化

因为多合约策略需要为`self.vt_symbols`中的每个合约分别维护K线序列与中间状态，通常在`__init__`中以`vt_symbol`为键初始化各类字典，并创建`PortfolioBarGenerator`：

```python
    def __init__(
        self,
        strategy_engine: StrategyEngine,
        strategy_name: str,
        vt_symbols: list[str],
        setting: dict
    ) -> None:
        """构造函数"""
        super().__init__(strategy_engine, strategy_name, vt_symbols, setting)

        self.rsi_data: dict[str, float] = {}
        self.atr_data: dict[str, float] = {}
        self.atr_ma: dict[str, float] = {}
        self.intra_trade_high: dict[str, float] = {}
        self.intra_trade_low: dict[str, float] = {}

        self.last_tick_time: datetime | None = None

        # 创建每个合约的ArrayManager
        self.ams: dict[str, ArrayManager] = {}
        for vt_symbol in self.vt_symbols:
            self.ams[vt_symbol] = ArrayManager()

        self.pbg = PortfolioBarGenerator(self.on_bars)
```

`PortfolioBarGenerator`的多周期K线切片合成用法与`ArrayManager`（默认长度`100`）的缓存机制见[行情、K线合成与序列容器](../concepts/data_pipeline.md)。

### 3. 生命周期回调

```python
    def on_init(self) -> None:
        """策略初始化回调：计算阈值并加载历史K线。"""
        self.write_log("策略初始化")

        self.rsi_buy = 50 + self.rsi_entry
        self.rsi_sell = 50 - self.rsi_entry

        self.load_bars(10)

    def on_start(self) -> None:
        """策略启动回调。"""
        self.write_log("策略启动")

    def on_stop(self) -> None:
        """策略停止回调。"""
        self.write_log("策略停止")
```

- `load_bars(days, interval=Interval.MINUTE)`会按合约加载最近`days`天的历史K线，并将同一时间点有数据的合约K线打包推送给`on_bars`。
- `on_init`返回后`inited`置为`True`，`on_start`返回后`trading`置为`True`（请勿在`on_start`内下单），`on_stop`返回后`trading`置为`False`。

### 4. 行情接收、目标仓位与自动调仓

实盘中，底层接口推送的Tick经`on_tick`送入`PortfolioBarGenerator`合成1分钟K线切片；回测中，引擎加载指定周期的历史K线，按时间截面打包成`bars`字典直接推送到`on_bars`：

```python
    def on_tick(self, tick: TickData) -> None:
        """实盘Tick推送回调：合成组合1分钟K线切片。"""
        self.pbg.update_tick(tick)

    def on_bars(self, bars: dict[str, BarData]) -> None:
        """K线切片回调"""
        # 更新K线计算RSI数值
        for vt_symbol, bar in bars.items():
            am: ArrayManager = self.ams[vt_symbol]
            am.update_bar(bar)

        for vt_symbol, bar in bars.items():
            am = self.ams[vt_symbol]
            if not am.inited:
                return

            atr_array = am.atr(self.atr_window, array=True)
            self.atr_data[vt_symbol] = atr_array[-1]
            self.atr_ma[vt_symbol] = atr_array[-self.atr_ma_window:].mean()
            self.rsi_data[vt_symbol] = am.rsi(self.rsi_window)

            current_pos = self.get_pos(vt_symbol)
            if current_pos == 0:
                self.intra_trade_high[vt_symbol] = bar.high_price
                self.intra_trade_low[vt_symbol] = bar.low_price

                if self.atr_data[vt_symbol] > self.atr_ma[vt_symbol]:
                    if self.rsi_data[vt_symbol] > self.rsi_buy:
                        self.set_target(vt_symbol, self.fixed_size)
                    elif self.rsi_data[vt_symbol] < self.rsi_sell:
                        self.set_target(vt_symbol, -self.fixed_size)
                    else:
                        self.set_target(vt_symbol, 0)

            elif current_pos > 0:
                self.intra_trade_high[vt_symbol] = max(self.intra_trade_high[vt_symbol], bar.high_price)
                self.intra_trade_low[vt_symbol] = bar.low_price

                long_stop = self.intra_trade_high[vt_symbol] * (1 - self.trailing_percent / 100)

                if bar.close_price <= long_stop:
                    self.set_target(vt_symbol, 0)

            elif current_pos < 0:
                self.intra_trade_low[vt_symbol] = min(self.intra_trade_low[vt_symbol], bar.low_price)
                self.intra_trade_high[vt_symbol] = bar.high_price

                short_stop = self.intra_trade_low[vt_symbol] * (1 + self.trailing_percent / 100)

                if bar.close_price >= short_stop:
                    self.set_target(vt_symbol, 0)

        self.rebalance_portfolio(bars)

        self.put_event()

    def calculate_price(self, vt_symbol: str, direction: Direction, reference: float) -> float:
        """计算调仓委托价格（支持按需重载实现）"""
        if direction == Direction.LONG:
            price: float = reference + self.price_add
        else:
            price = reference - self.price_add

        return price
```

多标的投资组合类策略在执行层面追求的是将策略组合的持仓调整到目标状态，而不去过多关注底层的委托交易细节。使用`set_target`与`rebalance_portfolio`进行目标仓位调仓时，有以下几个关键行为：

1. 先统一更新K线、再计算指标：`on_bars`里分成两个`for`循环，是为了先让所有合约都推入当前K线；如果合并成一个循环，排在前面的合约尚未`am.inited`提前`return`时，后面的合约就会漏掉这根K线。
2. 无需手动调用`cancel_all()`：`rebalance_portfolio(bars)`内部会先撤销全部活动委托，再逐个比对`get_target(vt_symbol)`与`get_pos(vt_symbol)`的差值，自动拆分先平旧仓再开反手仓所需的`cover`/`buy`或`sell`/`short`委托。
3. 仅对当前有行情的合约调仓：`rebalance_portfolio(bars)`只遍历当前`bars`字典中存在的合约，避免非交易时段（无行情推送）的合约误发委托。
4. 目标仓位持久化：通过`set_target`设定的目标仓位是持续状态，会随`sync_data`持久化并在策略重启后恢复，直到再次修改。
5. 自定义委托定价（`calculate_price`）：若不重载，默认以`bar.close_price`作为委托价；重载后可实现固定点差超价（如上例）或按合约最小变动价位超价（通过`self.get_pricetick(vt_symbol)`计算，内置`PairTradingStrategy`即采用此方式）。

---

## 其他常用参数与辅助方法

- 手动发单：如果不使用`rebalance_portfolio`，可在`on_bars`中先调用`self.cancel_all()`，再按`self.get_pos(vt_symbol)`调用`buy`/`sell`/`short`/`cover(vt_symbol, price, volume, lock=False, net=False)`发送限价单。组合策略不支持停止单，开平语义与`lock`/`net`转换机制详见[委托流转与持仓管理](../concepts/order_and_position.md)。
- 状态与合约查询：可通过`get_pos(vt_symbol)`、`get_order(vt_orderid)`、`get_all_active_orderids()`查询持仓和活动委托；通过`get_pricetick(vt_symbol)`、`get_size(vt_symbol)`、`get_engine_type()`查询合约规则与运行环境；通知使用`send_notification(msg)`（兼容`send_email`）。完整方法签名见[组合策略模板API参考](../api_reference/portfolio_template.md)。

---

## 回测、实盘与延伸阅读

- 历史回测与参数优化：多合约参数配置、脚本回测与多进程优化见[组合策略回测与优化](../howto/portfolio_backtest.md)。
- 实盘运行：将策略文件放入`strategies`目录后，按[PortfolioStrategy应用模块](../app/portfolio_strategy.md)中的步骤创建多合约实例并启动。
- 核心机制与接口参考：
  - [回测与实盘同构机制及撮合规则](../concepts/backtest_and_livetrading.md)：了解组合回测中的限价单撮合逻辑。
  - [委托流转与持仓管理](../concepts/order_and_position.md)：了解`lock`/`net`与`OffsetConverter`的开平转换机制。
  - [策略模板API参考](../api_reference/portfolio_template.md)：查阅`StrategyTemplate`与`PortfolioBarGenerator`的完整接口定义。
