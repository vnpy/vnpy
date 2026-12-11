# 组合策略模板（`vnpy_portfoliostrategy.template`）

模块路径：`vnpy_portfoliostrategy.template`、`vnpy_portfoliostrategy.utility`

---

## `StrategyTemplate`

```python
class StrategyTemplate(ABC):
    author: str = ""
    parameters: list = []
    variables: list = []

    def __init__(
        self,
        strategy_engine: Any,
        strategy_name: str,
        vt_symbols: list[str],
        setting: dict,
    ) -> None: ...
```

多合约组合策略抽象基类，提供了信号生成、委托管理和目标仓位调仓功能。同一子类可直接接入实盘引擎（`StrategyEngine`）或回测引擎（`BacktestingEngine`）。

### 类属性与实例属性

| 属性名 | 类型 | 归属 | 说明 |
| --- | --- | --- | --- |
| `author` | `str` | 类属性 | 策略作者名称，默认`""` |
| `parameters` | `list` | 类属性 | 暴露给引擎与界面的参数名列表（仅支持`str`、`int`、`float`、`bool`类型字段） |
| `variables` | `list` | 类属性 | 实例化时自动在头部插入`"inited"`、`"trading"`、`"pos_data"`、`"target_data"` |
| `strategy_engine` | `Any` | 实例属性 | 绑定的组合实盘引擎或回测引擎 |
| `strategy_name` | `str` | 实例属性 | 策略实例名称 |
| `vt_symbols` | `list[str]` | 实例属性 | 策略交易的合约本地代码列表 |
| `inited` | `bool` | 实例属性 | 初始化完成标志（`on_init()`返回后置为`True`） |
| `trading` | `bool` | 实例属性 | 允许交易标志（`on_start()`返回后置为`True`，`on_stop()`返回后置为`False`） |
| `pos_data` | `dict[str, int]` | 实例属性 | 各合约的策略净持仓字典（`defaultdict(int)`） |
| `target_data` | `dict[str, int]` | 实例属性 | 各合约目标仓位字典（`defaultdict(int)`） |
| `orders` | `dict[str, OrderData]` | 实例属性 | 委托缓存字典（键为`vt_orderid`） |
| `active_orderids` | `set[str]` | 实例属性 | 当前活动委托号集合 |

### 引擎内部调用方法

```python
def update_setting(self, setting: dict) -> None
@classmethod
def get_class_parameters(cls) -> dict
def get_parameters(self) -> dict
def get_variables(self) -> dict
def get_data(self) -> dict
def update_trade(self, trade: TradeData) -> None
def update_order(self, order: OrderData) -> None
```

### 回调函数

`on_init`与`on_bars`为抽象方法，子类必须实现；组合策略不提供`on_order`与`on_trade`回调：

```python
@abstractmethod
def on_init(self) -> None
def on_start(self) -> None
def on_stop(self) -> None
def on_tick(self, tick: TickData) -> None
@abstractmethod
def on_bars(self, bars: dict[str, BarData]) -> None
```

- `on_tick`：仅在实盘模式下触发，回测不调用。

### 目标仓位调仓方法

```python
def set_target(self, vt_symbol: str, target: int) -> None
def get_target(self, vt_symbol: str) -> int
def rebalance_portfolio(self, bars: dict[str, BarData]) -> None
def calculate_price(
    self,
    vt_symbol: str,
    direction: Direction,
    reference: float,
) -> float
```

- `set_target`：设定指定合约目标仓位（持续保持直至下次修改，并随`sync_data`持久化）。
- `rebalance_portfolio`：先调用`cancel_all()`，随后仅针对`bars`中存在行情的合约按`get_target - get_pos`差额计算先平后开委托并调用`calculate_price`定价。
- `calculate_price`：默认直接返回`reference`（即`bar.close_price`），子类可按需重载。

### 手动委托与撤单方法

组合策略不提供本地停止单，委托方法不含`stop`参数：

```python
def buy(self, vt_symbol: str, price: float, volume: float, lock: bool = False, net: bool = False) -> list[str]
def sell(self, vt_symbol: str, price: float, volume: float, lock: bool = False, net: bool = False) -> list[str]
def short(self, vt_symbol: str, price: float, volume: float, lock: bool = False, net: bool = False) -> list[str]
def cover(self, vt_symbol: str, price: float, volume: float, lock: bool = False, net: bool = False) -> list[str]
def send_order(
    self,
    vt_symbol: str,
    direction: Direction,
    offset: Offset,
    price: float,
    volume: float,
    lock: bool = False,
    net: bool = False,
) -> list[str]
def cancel_order(self, vt_orderid: str) -> None
def cancel_all(self) -> None
```

- 仅当`self.trading`为`True`时才会实际发单或撤单；否则`send_order`返回`[]`。

### 查询、数据加载与功能方法

```python
def get_pos(self, vt_symbol: str) -> int
def get_order(self, vt_orderid: str) -> OrderData | None
def get_all_active_orderids(self) -> list[str]
def get_pricetick(self, vt_symbol: str) -> float
def get_size(self, vt_symbol: str) -> int
def get_engine_type(self) -> EngineType
def load_bars(self, days: int, interval: Interval = Interval.MINUTE) -> None
def write_log(self, msg: str) -> None
def put_event(self) -> None
def send_notification(self, msg: str) -> None
def sync_data(self) -> None
```

- `load_bars`：加载最近`days`天的各合约历史K线并推送给`on_bars`。
- `put_event` / `send_notification`（兼容别名`send_email`）：仅在`self.inited`为`True`时生效。
- `sync_data`：仅在`self.trading`为`True`时持久化策略状态到磁盘。

---

## `PortfolioBarGenerator`

模块路径：`vnpy_portfoliostrategy.utility`

```python
class PortfolioBarGenerator:
    def __init__(
        self,
        on_bars: Callable,
        window: int = 0,
        on_window_bars: Callable | None = None,
        interval: Interval = Interval.MINUTE,
        daily_end: time | None = None,
    ) -> None: ...

    def update_tick(self, tick: TickData) -> None
    def update_bars(self, bars: dict[str, BarData]) -> None
```

### 构造参数

| 参数名 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `on_bars` | `Callable[[dict[str, BarData]], None]` | 必填 | 1分钟组合K线切片合成完毕时的回调函数 |
| `window` | `int` | `0` | 二级合成周期窗口大小（合成N分钟线时必须能整除60：2, 3, 5, 6, 10, 15, 20, 30） |
| `on_window_bars` | `Callable[[dict[str, BarData]], None] \| None` | `None` | 二级多周期组合K线切片回调函数 |
| `interval` | `Interval` | `Interval.MINUTE` | 二级合成周期单位（`Interval.MINUTE` / `HOUR` / `DAILY`） |
| `daily_end` | `time \| None` | `None` | 当`interval == Interval.DAILY`时必填的每日收盘时间（未传抛出`RuntimeError`） |
