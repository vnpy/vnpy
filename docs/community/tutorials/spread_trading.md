# 价差交易策略开发教程（`SpreadStrategyTemplate`）

本教程以`vnpy_spreadtrading`内置的`StatisticalArbitrageStrategy`（源码位于`vnpy_spreadtrading/strategies/statistical_arbitrage_strategy.py`）为例，介绍基于`SpreadStrategyTemplate`编写价差交易策略的标准方式。

## 策略与算法的两层分工

与单标的CTA策略直接调用`buy`/`sell`不同，价差交易模块将“交易决策”与“多腿执行”拆分为两层：

- 价差策略（`SpreadStrategyTemplate`）：监听合成后的价差行情与价差持仓，负责信号计算与算法调度（调用`start_long_algo`/`start_short_algo`/`stop_all_algos`）。
- 价差算法（`SpreadAlgoTemplate`）：负责具体多腿执行，内部根据价差定义自动完成主动腿挂单、成交后被动腿对冲、超价追单与超时撤单重发。

策略开发者只需像交易单一标的的价差一样调度算法，无需在策略里手写各条腿的对冲逻辑。

---

## 策略逻辑概述

`StatisticalArbitrageStrategy`在1分钟价差K线上使用布林带均值回归规则调度价差算法：

- 布林带通道（`BOLL`）：由最近`boll_window`根1分钟价差K线的均值与`boll_dev`倍标准差计算中轨`boll_mid`、上轨`boll_up`与下轨`boll_down`。

每当一根新的1分钟价差K线走完时，策略先调用`stop_all_algos()`停止上一分钟未完成的算法，再按当前价差净持仓`spread_pos`决定动作：

- 空仓（`spread_pos == 0`）：
  - 价差收盘价`>= boll_up`时，启动做空价差算法（`start_short_algo`），目标手数为`max_pos`；
  - 价差收盘价`<= boll_down`时，启动做多价差算法（`start_long_algo`），目标手数为`max_pos`。
- 持空（`spread_pos < 0`）：价差收盘价回落至`<= boll_mid`时，启动做多价差算法平掉全部空头持仓。
- 持多（`spread_pos > 0`）：价差收盘价反弹至`>= boll_mid`时，启动做空价差算法平掉全部多头持仓。

> 本示例策略仅用于演示`SpreadStrategyTemplate`的价差行情回调与算法调度用法，不构成任何交易建议。

---

## 前置条件与文件约定

- 环境依赖：Python 3.13，已安装`vnpy`与`vnpy_spreadtrading`。
- 先定义价差对象：价差策略绑定的是价差名称（`SpreadData`）而非单一合约。实盘运行前需先在[SpreadTrading模块](../app/spread_trading.md)中配置各条腿合约、价格公式、交易乘数与主动腿；脚本回测前则需在回测脚本中构造`SpreadData`（见[价差策略回测与优化](../howto/spread_backtest.md)）。
- 策略文件位置与命名：
  - 自定义策略文件放置在VeighNa运行目录下的[strategies](../app/spread_trading.md#启动模块)文件夹中，即可被图形界面自动扫描加载。
  - 文件名采用下划线风格（如`statistical_arbitrage_strategy.py`），类名采用驼峰风格（如`StatisticalArbitrageStrategy`）。
  - 自建策略的类名不要与内置示例策略重名，否则图形界面只会显示其中一个。

---

## 参数与状态变量

虽然策略的参数和变量都从属于策略类，但策略参数是固定的（由交易员从外部指定），而策略变量则在交易的过程中随着策略的状态而变化，所以策略变量一开始只需要初始化为对应的基础类型（例如整数设为`0`，浮点数设为`0.0`，字符串设为`""`）。如果需要价差策略引擎在运行过程中将它们显示在图形界面上并在数据刷新时更新数值，就需要把参数和变量的名字以字符串形式分别添加到类属性`parameters`与`variables`列表中。

本例的策略参数（`parameters`）如下：

| 参数名 | 默认值 | 说明 |
| --- | --- | --- |
| `boll_window` | `20` | 布林带计算周期（1分钟价差K线根数） |
| `boll_dev` | `2` | 布林带上下轨标准差倍数 |
| `max_pos` | `10` | 最大价差持仓手数 |
| `payup` | `10` | 算法下单时的超价跳数（作用于主动腿与被动腿对冲） |
| `interval` | `5` | 算法检查撤单并重新发单的时间间隔（秒） |

本例的状态变量（`variables`）如下：

| 变量名 | 初始值 | 说明 |
| --- | --- | --- |
| `spread_pos` | `0.0` | 当前价差净持仓 |
| `boll_up` | `0.0` | 价差布林带上轨 |
| `boll_down` | `0.0` | 价差布林带下轨 |
| `boll_mid` | `0.0` | 价差布林带中轨 |

> **类型限制**：`parameters`和`variables`中声明的字段仅支持`str`、`int`、`float`、`bool`四种基础类型。`BarGenerator`、`ArrayManager`等实例应在`on_init`（或`__init__`）中创建。

---

## 分步编写策略

### 1. 导入组件与定义类骨架

```python
from vnpy.trader.utility import BarGenerator, ArrayManager
from vnpy_spreadtrading import (
    SpreadStrategyTemplate,
    SpreadAlgoTemplate,
    TickData,
    BarData
)


class StatisticalArbitrageStrategy(SpreadStrategyTemplate):
    """基于布林带的价差均值回归示例策略。"""

    author = "用Python的交易员"

    boll_window = 20
    boll_dev = 2
    max_pos = 10
    payup = 10
    interval = 5

    spread_pos = 0.0
    boll_up = 0.0
    boll_down = 0.0
    boll_mid = 0.0

    parameters = [
        "boll_window",
        "boll_dev",
        "max_pos",
        "payup",
        "interval"
    ]
    variables = [
        "spread_pos",
        "boll_up",
        "boll_down",
        "boll_mid"
    ]
```

### 2. 生命周期回调与K线初始化

`SpreadStrategyTemplate`的默认`__init__`已完成引擎、价差对象的绑定与参数更新，因此常规策略无需重写`__init__`，直接在`on_init`中创建`BarGenerator`与`ArrayManager`并加载历史数据即可：

```python
    def on_init(self) -> None:
        """策略初始化回调：构建价差K线容器并加载历史数据。"""
        self.write_log("策略初始化")

        self.bg = BarGenerator(self.on_spread_bar)
        self.am = ArrayManager()

        self.load_bar(10)

    def on_start(self) -> None:
        """策略启动回调。"""
        self.write_log("策略启动")

    def on_stop(self) -> None:
        """策略停止回调。"""
        self.write_log("策略停止")

        self.put_event()
```

数据加载与状态切换说明：

- `load_bar(days, interval=Interval.MINUTE, callback=None)`：加载最近`days`天的各腿历史K线，合成为价差K线后推送给`callback`（默认`self.on_spread_bar`）。实盘时优先查询数据服务，未查询到数据时再读取本地数据库；若某时间段内任意一条腿缺失数据，该时间段会被自动丢弃。
- `load_tick(days)`：若策略直接基于价差Tick运行，需先在`SpreadTrading`创建价差后通过[DataRecorder](../app/data_recorder.md)录制`价差名.LOCAL`的Tick数据，再调用`load_tick`从数据库加载。
- 交易状态约束：`on_start`返回后`trading`才置为`True`（未启动时调用`start_long_algo`/`start_short_algo`会返回空字符串`""`）；`on_stop`返回后`trading`置为`False`。

### 3. 价差行情回调与算法调度

实盘中，价差策略通过三层行情回调衔接盘口与K线：

1. `on_spread_data`：任意一条腿盘口变动导致价差更新时由引擎触发（若策略直接基于盘口交易，可参考内置`BasicSpreadStrategy`直接在此处处理）；
2. `on_spread_tick`：由策略在`on_spread_data`内调用，将`get_spread_tick()`生成的价差Tick推入`BarGenerator`合成1分钟价差K线；
3. `on_spread_bar`：在1分钟价差K线走完后由`BarGenerator`回调，计算指标并调度做多/做空算法。

回测时，K线回测会将合成的价差K线直接推送到`on_spread_bar`；Tick回测则与实盘一致，先触发`on_spread_data`，再经由`on_spread_tick`进入`BarGenerator`合成价差K线。

```python
    def on_spread_data(self) -> None:
        """价差盘口更新回调：转为价差Tick推送。"""
        tick = self.get_spread_tick()
        self.on_spread_tick(tick)

    def on_spread_tick(self, tick: TickData) -> None:
        """价差Tick回调：合成1分钟价差K线。"""
        self.bg.update_tick(tick)

    def on_spread_bar(self, bar: BarData) -> None:
        """1分钟价差K线回调：计算布林带并调度价差算法。"""
        self.stop_all_algos()

        self.am.update_bar(bar)
        if not self.am.inited:
            return

        self.boll_mid = self.am.sma(self.boll_window)
        self.boll_up, self.boll_down = self.am.boll(
            self.boll_window, self.boll_dev)

        if not self.spread_pos:
            if bar.close_price >= self.boll_up:
                self.start_short_algo(
                    bar.close_price - 10,
                    self.max_pos,
                    payup=self.payup,
                    interval=self.interval
                )
            elif bar.close_price <= self.boll_down:
                self.start_long_algo(
                    bar.close_price + 10,
                    self.max_pos,
                    payup=self.payup,
                    interval=self.interval
                )
        elif self.spread_pos < 0:
            if bar.close_price <= self.boll_mid:
                self.start_long_algo(
                    bar.close_price + 10,
                    abs(self.spread_pos),
                    payup=self.payup,
                    interval=self.interval
                )
        else:
            if bar.close_price >= self.boll_mid:
                self.start_short_algo(
                    bar.close_price - 10,
                    abs(self.spread_pos),
                    payup=self.payup,
                    interval=self.interval
                )

        self.put_event()
```

- 先调用`self.stop_all_algos()`：在每根新K线开始时停止上一周期仍在运行的价差算法（算法内部会自动撤销未成交的主动腿委托并确保已成交部分对冲平衡）。
- 区分目标成交价差与`payup`：示例中`bar.close_price ± 10`用于设置算法的**目标成交价差**（直接在当前价差收盘价上加减价格数值，实际幅度按具体价差波动调整），而`payup=10`是算法发出单腿委托时的**超价跳数**（实际超价幅度为`单腿pricetick * payup`），两者作用环节与单位不同。

### 4. 价差持仓与算法状态回调

与CTA策略由引擎自动维护`self.pos`不同，价差模块的持仓由该价差自身成交的各条腿持仓折算而来（账户内手动交易同一条腿不会计入），`self.spread_pos`只是策略自己声明的变量——如果不在`on_spread_pos`中调用`self.get_spread_pos()`同步，它会一直停留在初始值`0.0`：

```python
    def on_spread_pos(self) -> None:
        """价差持仓更新回调：同步最新净持仓。"""
        self.spread_pos = self.get_spread_pos()
        self.put_event()

    def on_spread_algo(self, algo: SpreadAlgoTemplate) -> None:
        """价差算法状态更新回调。"""
        pass
```

如果实盘中需要检查单腿行情或处理异常瘸腿状态，可通过`self.get_leg_tick(vt_symbol)`和`self.get_leg_pos(vt_symbol, direction=Direction.NET)`读取指定腿的实时行情与净/多/空持仓。

---

## 其他常用参数与辅助方法

- 算法调度参数：`start_long_algo`/`start_short_algo(price, volume, payup, interval, lock=False, extra=None)`返回算法编号`algoid`；`lock=True`开启锁仓转换；`extra`用于向自定义算法传递额外参数。停止算法调用`stop_algo(algoid)`或`stop_all_algos()`。
- 价差与环境查询：`get_spread_tick()`与`get_spread_pos()`分别读取最新合成价差Tick和价差净持仓；`get_engine_type()`区分回测与实盘；`send_notification(msg)`（兼容`send_email`）推送邮箱/微信通知。完整方法签名见[价差策略模板API参考](../api_reference/spread_template.md)。

---

## 回测、实盘与延伸阅读

- 历史回测与参数优化：`SpreadData`构造、价差回测与多进程参数优化见[价差策略回测与优化](../howto/spread_backtest.md)。
- 实盘运行：创建价差并托管运行策略见[SpreadTrading应用模块](../app/spread_trading.md)；录制价差Tick数据见[DataRecorder模块](../app/data_recorder.md)。
- 核心机制与接口参考：
  - [回测与实盘同构机制及撮合规则](../concepts/backtest_and_livetrading.md)：了解价差回测中的限价单撮合边界。
  - [策略模板API参考](../api_reference/spread_template.md)：查阅`SpreadStrategyTemplate`、`SpreadAlgoTemplate`与`SpreadData`的完整接口定义。
