# CTA策略开发教程（`CtaTemplate`）

本教程以`vnpy_ctastrategy`内置的`BollChannelStrategy`（源码位于`vnpy_ctastrategy/strategies/boll_channel_strategy.py`）为例，介绍基于`CtaTemplate`编写单标的CTA策略的标准方式。

## 策略逻辑概述

`BollChannelStrategy`在15分钟K线上结合三个常见技术指标生成交易信号：

- 布林带通道（`BOLL`）：由最近`boll_window`根15分钟K线的均值与`boll_dev`倍标准差构成上轨`boll_up`和下轨`boll_down`，作为突破触发价位。
- 顺势指标（`CCI`）：计算周期为`cci_window`的顺势指标`cci_value`，用正负值过滤开仓方向。
- 平均真实波幅（`ATR`）：计算周期为`atr_window`的真实波幅`atr_value`，结合止损倍数`sl_multiplier`计算持仓期间的移动止损距离。

每当一根新的15分钟K线走完时，策略先撤销上一根K线的未成交委托，再按当前持仓状态执行对应分支：

- 空仓（`pos == 0`）：`cci_value > 0`时在`boll_up`挂买入停止单开多（`buy`）；`cci_value < 0`时在`boll_down`挂卖出停止单开空（`short`）。
- 持多（`pos > 0`）：跟踪持仓以来最高价`intra_trade_high`，在`intra_trade_high - atr_value * sl_multiplier`处挂卖出停止单平多（`sell`）。
- 持空（`pos < 0`）：跟踪持仓以来最低价`intra_trade_low`，在`intra_trade_low + atr_value * sl_multiplier`处挂买入停止单平空（`cover`）。

> 本示例策略仅用于演示`CtaTemplate`的回调机制、多周期K线合成与本地停止单用法，不构成任何交易建议。

---

## 前置条件与文件约定

- 环境依赖：Python 3.13，已安装`vnpy`与`vnpy_ctastrategy`。
- 策略文件位置与命名：
  - 自定义策略文件放置在VeighNa运行目录下的[strategies](../app/cta_strategy.md#启动模块)文件夹中，即可被图形界面自动扫描加载。
  - 文件名采用下划线风格（如`boll_channel_strategy.py`），类名采用驼峰风格（如`BollChannelStrategy`）。
  - 自建策略的类名不要与内置示例策略重名，否则图形界面只会显示其中一个。

---

## 参数与状态变量

虽然策略的参数和变量都从属于策略类，但策略参数是固定的（由交易员从外部指定），而策略变量则在交易的过程中随着策略的状态而变化，所以策略变量一开始只需要初始化为对应的基础类型（例如整数设为`0`，浮点数设为`0.0`，字符串设为`""`）。如果需要CTA引擎在运行过程中将它们显示在图形界面上，并在数据刷新、停止策略时保存数值，就需要把参数和变量的名字以字符串形式分别添加到类属性`parameters`与`variables`列表中。

本例的策略参数（`parameters`）如下：

| 参数名 | 默认值 | 说明 |
| --- | --- | --- |
| `boll_window` | `18` | 布林带计算周期（15分钟K线根数） |
| `boll_dev` | `3.4` | 布林带上下轨标准差倍数 |
| `cci_window` | `10` | CCI指标计算周期 |
| `atr_window` | `30` | ATR指标计算周期 |
| `sl_multiplier` | `5.2` | ATR移动止损倍数 |
| `fixed_size` | `1` | 单次开仓手数 |

本例的状态变量（`variables`）如下：

| 变量名 | 初始值 | 说明 |
| --- | --- | --- |
| `boll_up` | `0` | 布林带上轨价格 |
| `boll_down` | `0` | 布林带下轨价格 |
| `cci_value` | `0` | 当前CCI指标值 |
| `atr_value` | `0` | 当前ATR指标值 |
| `intra_trade_high` | `0` | 持仓期间最高价 |
| `intra_trade_low` | `0` | 持仓期间最低价 |
| `long_stop` | `0` | 多头移动止损价 |
| `short_stop` | `0` | 空头移动止损价 |

> **类型限制**：`parameters`和`variables`列表中声明的字段仅支持`str`、`int`、`float`、`bool`四种基础类型，用于界面显示、参数编辑以及实盘停机时的JSON持久化。`BarGenerator`、`ArrayManager`或自定义字典等对象应作为实例属性在`on_init`（或`__init__`）中创建。

---

## 分步编写策略

### 1. 导入组件与定义类骨架

先导入`CtaTemplate`、数据对象以及K线工具类，并在类体中声明作者、参数和变量：

```python
from vnpy_ctastrategy import (
    CtaTemplate,
    StopOrder,
    TickData,
    BarData,
    TradeData,
    OrderData,
    BarGenerator,
    ArrayManager,
)


class BollChannelStrategy(CtaTemplate):
    """布林带通道突破与ATR移动止损示例策略。"""

    author = "用Python的交易员"

    boll_window: int = 18
    boll_dev: float = 3.4
    cci_window: int = 10
    atr_window: int = 30
    sl_multiplier: float = 5.2
    fixed_size: int = 1

    boll_up: float = 0
    boll_down: float = 0
    cci_value: float = 0
    atr_value: float = 0
    intra_trade_high: float = 0
    intra_trade_low: float = 0
    long_stop: float = 0
    short_stop: float = 0

    parameters = [
        "boll_window",
        "boll_dev",
        "cci_window",
        "atr_window",
        "sl_multiplier",
        "fixed_size"
    ]
    variables = [
        "boll_up",
        "boll_down",
        "cci_value",
        "atr_value",
        "intra_trade_high",
        "intra_trade_low",
        "long_stop",
        "short_stop"
    ]
```

### 2. 生命周期回调与K线工具初始化

`CtaTemplate`中以`on`开头的函数称为回调函数，在编写策略的过程中能够用来接收数据或者接收状态更新，当某一事件发生时会被CTA策略引擎自动调用（无需在策略中主动操作）。`CtaTemplate`的默认`__init__`已完成引擎绑定、变量列表拷贝与参数更新，因此常规策略无需重写`__init__`，直接在`on_init`中初始化`BarGenerator`和`ArrayManager`即可：

```python
    def on_init(self) -> None:
        """策略初始化回调：构建K线容器并加载历史数据。"""
        self.write_log("策略初始化")

        self.bg = BarGenerator(self.on_bar, 15, self.on_15min_bar)
        self.am = ArrayManager()

        self.load_bar(10)

    def on_start(self) -> None:
        """策略启动回调。"""
        self.write_log("策略启动")

    def on_stop(self) -> None:
        """策略停止回调。"""
        self.write_log("策略停止")
```

需要注意以下两点：

- K线合成与缓存：`BarGenerator`的多周期合成规则与`ArrayManager`（默认长度`100`）的缓存机制见[行情、K线合成与序列容器](../concepts/data_pipeline.md)。
- 生命周期与历史数据加载：`load_bar(10)`加载10天的历史K线用于计算技术指标。`on_init`返回后`inited`置为`True`，`on_start`返回后`trading`置为`True`（**请勿在`on_start`内下单**），`on_stop`返回后`trading`置为`False`并自动撤销未成交委托、同步保存变量；完整机制见[回测与实盘同构机制及撮合规则](../concepts/backtest_and_livetrading.md)。

### 3. 行情接收与多周期合成

实盘中，底层接口推送实时Tick触发`on_tick`，经`BarGenerator`合成1分钟K线后触发`on_bar`，再合成15分钟K线；K线回测中，引擎加载指定的历史K线（本例为1分钟线）直接推送到`on_bar`，再由`BarGenerator`合成15分钟K线（Tick回测则与实盘相同，经`on_tick`推送），从而保证两套环境的数据处理流程一致：

```python
    def on_tick(self, tick: TickData) -> None:
        """Tick行情推送回调：合成1分钟K线。"""
        self.bg.update_tick(tick)

    def on_bar(self, bar: BarData) -> None:
        """1分钟K线回调：合成15分钟K线。"""
        self.bg.update_bar(bar)
```

### 4. 指标计算与委托执行

`on_15min_bar`是策略的核心交易回调，按“撤销旧委托 → 检查初始化状态 → 计算指标 → 按持仓发单 → 刷新状态”的顺序执行：

```python
    def on_15min_bar(self, bar: BarData) -> None:
        """15分钟K线回调：计算指标并挂出突破/止损停止单。"""
        self.cancel_all()

        am = self.am
        am.update_bar(bar)
        if not am.inited:
            return

        self.boll_up, self.boll_down = am.boll(self.boll_window, self.boll_dev)
        self.cci_value = am.cci(self.cci_window)
        self.atr_value = am.atr(self.atr_window)

        if self.pos == 0:
            self.intra_trade_high = bar.high_price
            self.intra_trade_low = bar.low_price

            if self.cci_value > 0:
                self.buy(self.boll_up, self.fixed_size, True)
            elif self.cci_value < 0:
                self.short(self.boll_down, self.fixed_size, True)

        elif self.pos > 0:
            self.intra_trade_high = max(self.intra_trade_high, bar.high_price)
            self.intra_trade_low = bar.low_price

            self.long_stop = self.intra_trade_high - self.atr_value * self.sl_multiplier
            self.sell(self.long_stop, abs(self.pos), True)

        elif self.pos < 0:
            self.intra_trade_high = bar.high_price
            self.intra_trade_low = min(self.intra_trade_low, bar.low_price)

            self.short_stop = self.intra_trade_low + self.atr_value * self.sl_multiplier
            self.cover(self.short_stop, abs(self.pos), True)

        self.put_event()
```

代码要点说明：

1. 先调用`self.cancel_all()`：每根新K线开始时指标与挂单价都会更新，先撤掉上一周期未成交的挂单，避免新旧委托并存。
2. 检查`am.inited`：在历史K线数量未达到`ArrayManager.size`前直接返回，避免指标出现无效值。
3. 发送委托与停止单：通过`buy`/`sell`/`short`/`cover`发出开平仓委托，示例中的第三个位置参数`True`对应`stop=True`（发送停止单）。通道突破与移动止损通常采用停止单，以便在盘中价格触及目标位时及时触发，避免等到K线收盘才判断而错过行情或扩大亏损。四个下单指令的开平语义、停止单触发及`lock`/`net`转换机制详见[委托流转与持仓管理](../concepts/order_and_position.md)。
4. 调用`self.put_event()`：通知图形界面刷新指标变量显示（仅在`self.inited`为`True`后生效）。

### 5. 委托与成交回报回调

策略净持仓`self.pos`由CTA引擎在成交时自动维护，常规策略只需在`on_trade`中刷新界面状态即可；若需要精细跟踪每笔委托或停止单的触发过程，再在对应回调中补充处理逻辑：

```python
    def on_order(self, order: OrderData) -> None:
        """委托状态变化回调。"""
        pass

    def on_trade(self, trade: TradeData) -> None:
        """成交回报回调：刷新界面持仓与变量显示。"""
        self.put_event()

    def on_stop_order(self, stop_order: StopOrder) -> None:
        """本地停止单状态变化回调。"""
        pass
```

---

## 其他常用参数与辅助方法

- 加载历史数据：`load_bar(days, interval=Interval.MINUTE, callback=None, use_database=False)`加载最近`days`天的历史K线并推送给`callback`（默认`self.on_bar`）；`use_database=True`时直接读取本地数据库，`use_database=False`时若合约存在且交易接口支持历史数据（`contract.history_data=True`）则查询交易接口，否则查询已配置的数据服务，上述查询无结果时再回退读取本地数据库。Tick级策略改用`load_tick(days)`。
- 环境与通知：`get_pricetick()`、`get_size()`、`get_engine_type()`分别查询最小变动价位、合约乘数以及当前处于实盘还是回测；`send_notification(msg)`（兼容`send_email`）通过全局配置的邮箱或微信推送通知（需`inited`为`True`）。完整方法签名见[CTA策略模板API参考](../api_reference/cta_template.md)。

---

## 回测、实盘与延伸阅读

- 历史回测与参数优化：
  - 脚本回测与多进程优化见[CTA策略回测与优化](../howto/cta_backtest.md)。
  - 图形界面回测见[CtaBacktester模块](../app/cta_backtester.md)。
- 实盘运行：
  - 图形界面托管运行见[CtaStrategy应用模块](../app/cta_strategy.md)。
  - 无界面脚本托管运行见[无界面实盘运行](../howto/no_ui_trading.md)。
- 核心机制与接口参考：
  - [回测与实盘同构机制及撮合规则](../concepts/backtest_and_livetrading.md)：了解限价单与本地停止单在K线回测中的具体撮合逻辑。
  - [委托流转与持仓管理](../concepts/order_and_position.md)：深入了解本地停止单状态流转与`OffsetConverter`开平转换机制。
  - [策略模板API参考](../api_reference/cta_template.md)：查阅`CtaTemplate`、`TargetPosTemplate`、`CtaSignal`与`StopOrder`的完整接口参考。
