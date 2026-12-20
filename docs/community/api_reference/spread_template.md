# 价差策略模板（`vnpy_spreadtrading.template`）

模块路径：`vnpy_spreadtrading.template`、`vnpy_spreadtrading.base`

---

## `SpreadStrategyTemplate`

```python
class SpreadStrategyTemplate:
    author: str = ""
    parameters: list[str] = []
    variables: list[str] = []

    def __init__(
        self,
        strategy_engine: StrategyEngineProtocol,
        strategy_name: str,
        spread: SpreadData,
        setting: dict,
    ) -> None: ...
```

价差交易策略基类，负责监听合成价差行情并调度`SpreadAlgoTemplate`算法执行。同一子类可直接接入实盘引擎（`SpreadStrategyEngine`）或回测引擎（`BacktestingEngine`）。

### 类属性与实例属性

| 属性名 | 类型 | 归属 | 说明 |
| --- | --- | --- | --- |
| `author` | `str` | 类属性 | 策略作者名称，默认`""` |
| `parameters` | `list[str]` | 类属性 | 用于界面显示和编辑的策略参数名列表（仅支持`str`、`int`、`float`、`bool`类型） |
| `variables` | `list[str]` | 类属性 | 用于界面显示的状态变量名列表（仅支持`str`、`int`、`float`、`bool`类型） |
| `strategy_engine` | `StrategyEngineProtocol` | 实例属性 | 绑定的价差策略实盘引擎或回测引擎 |
| `strategy_name` | `str` | 实例属性 | 策略实例名称 |
| `spread` | `SpreadData` | 实例属性 | 绑定的价差定义对象 |
| `spread_name` | `str` | 实例属性 | 价差名称（等于`spread.name`） |
| `inited` | `bool` | 实例属性 | 初始化完成标志 |
| `trading` | `bool` | 实例属性 | 允许交易标志 |
| `algoids` | `set[str]` | 实例属性 | 当前运行中的价差算法编号集合 |

### 引擎内部调用方法

```python
def update_setting(self, setting: dict) -> None
@classmethod
def get_class_parameters(cls) -> dict
def get_parameters(self) -> dict
def get_variables(self) -> dict
def get_data(self) -> dict
def update_spread_algo(self, algo: SpreadAlgoTemplate) -> None
```

### 回调函数

```python
@abstractmethod
def on_init(self) -> None
@abstractmethod
def on_start(self) -> None
@abstractmethod
def on_stop(self) -> None
@abstractmethod
def on_spread_data(self) -> None
@abstractmethod
def on_spread_tick(self, tick: TickData) -> None
@abstractmethod
def on_spread_bar(self, bar: BarData) -> None
@abstractmethod
def on_spread_pos(self) -> None
@abstractmethod
def on_spread_algo(self, algo: SpreadAlgoTemplate) -> None
```

### 算法调度方法

```python
def start_long_algo(
    self,
    price: float,
    volume: float,
    payup: int,
    interval: int,
    lock: bool = False,
    extra: dict | None = None,
) -> str

def start_short_algo(
    self,
    price: float,
    volume: float,
    payup: int,
    interval: int,
    lock: bool = False,
    extra: dict | None = None,
) -> str

def start_algo(
    self,
    direction: Direction,
    price: float,
    volume: float,
    payup: int,
    interval: int,
    lock: bool,
    extra: dict,
) -> str

def stop_algo(self, algoid: str) -> None
def stop_all_algos(self) -> None
```

- `start_long_algo` / `start_short_algo`：仅在`self.trading`为`True`时启动对应方向价差算法并返回`algoid`；未启动时返回空字符串`""`。
- `stop_algo` / `stop_all_algos`：仅在`self.trading`为`True`时停止指定或全部活动算法。

### 查询、数据加载与功能方法

```python
def get_spread_tick(self) -> TickData
def get_spread_pos(self) -> float
def get_leg_tick(self, vt_symbol: str) -> TickData | None
def get_leg_pos(self, vt_symbol: str, direction: Direction = Direction.NET) -> float | None
def get_engine_type(self) -> EngineType
def load_bar(
    self,
    days: int,
    interval: Interval = Interval.MINUTE,
    callback: Callable | None = None,
) -> None
def load_tick(self, days: int) -> None
def write_log(self, msg: str) -> None
def put_event(self) -> None
def send_notification(self, msg: str) -> None
```

- `get_leg_pos`：按`direction`（`Direction.NET` / `LONG` / `SHORT`）返回单腿持仓；找不到对应合约腿时返回`None`。
- `load_bar`：`callback`缺省为`self.on_spread_bar`；合成价差K线时任意一条腿缺失的时间段会被丢弃。
- `load_tick`：从本地数据库加载录制好的价差Tick数据（代码格式`价差名.LOCAL`）。
- `send_notification`（兼容别名`send_email`）：仅在`self.inited`为`True`时通过已配置渠道推送通知。

---

## `SpreadAlgoTemplate`

模块路径：`vnpy_spreadtrading.template`

价差执行算法基类，封装主动腿发单、被动腿对冲、成交均价与已成交价差手数计算：

```python
class SpreadAlgoTemplate:
    algo_name: str = "AlgoTemplate"

    def __init__(
        self,
        algo_engine: AlgoEngineProtocol,
        algoid: str,
        spread: SpreadData,
        direction: Direction,
        price: float,
        volume: float,
        payup: int,
        interval: int,
        lock: bool,
        extra: dict,
    ) -> None: ...

    def is_active(self) -> bool
    def is_order_finished(self) -> bool
    def is_hedge_finished(self) -> bool
    def stop(self) -> None
    def send_order(
        self,
        vt_symbol: str,
        price: float,
        volume: float,
        direction: Direction,
        fak: bool = False,
    ) -> None
    def cancel_leg_order(self, vt_symbol: str) -> None
    def cancel_all_order(self) -> None
    def get_tick(self, vt_symbol: str) -> TickData | None
    def get_contract(self, vt_symbol: str) -> ContractData | None
    def get_item(self) -> AlgoItem
    def on_tick(self, tick: TickData) -> None
    def on_order(self, order: OrderData) -> None
    def on_trade(self, trade: TradeData) -> None
    def on_interval(self) -> None
```

---

## `LegData`、`SpreadData`与`AlgoItem`

模块路径：`vnpy_spreadtrading.base`

```python
class LegData:
    def __init__(self, vt_symbol: str) -> None: ...


class SpreadData:
    def __init__(
        self,
        name: str,
        legs: list[LegData],
        variable_symbols: dict[str, str],
        variable_directions: dict[str, int],
        price_formula: str,
        trading_multipliers: dict[str, int],
        active_symbol: str,
        min_volume: float,
        compile_formula: bool = True,
    ) -> None: ...


@dataclass
class AlgoItem:
    algoid: str
    spread_name: str
    direction: Direction
    price: float
    payup: int
    volume: float
    traded_volume: float
    traded_price: float
    interval: int
    count: int
    status: Status
```

- `SpreadData`构造参数`compile_formula`在实盘默认为`True`（编译表达式提升计算速度）；用于多进程回测参数优化时需设为`False`。
