# CTA策略模板（`vnpy_ctastrategy.template`）

模块路径：`vnpy_ctastrategy.template`、`vnpy_ctastrategy.base`

---

## `CtaTemplate`

```python
class CtaTemplate(ABC):
    author: str = ""
    parameters: list = []
    variables: list = []

    def __init__(
        self,
        cta_engine: Any,
        strategy_name: str,
        vt_symbol: str,
        setting: dict,
    ) -> None: ...
```

单标的CTA策略抽象基类。同一子类可直接接入实盘引擎（`CtaEngine`）或回测引擎（`BacktestingEngine`）。

### 类属性与实例属性

| 属性名 | 类型 | 归属 | 说明 |
| --- | --- | --- | --- |
| `author` | `str` | 类属性 | 策略作者名称，默认`""` |
| `parameters` | `list` | 类属性 | 用于界面显示和编辑的策略参数名列表（仅支持`str`、`int`、`float`、`bool`类型） |
| `variables` | `list` | 类属性 | 用于界面显示和保存的状态变量名列表（仅支持`str`、`int`、`float`、`bool`类型） |
| `cta_engine` | `Any` | 实例属性 | 当前绑定的CTA实盘或回测引擎实例 |
| `strategy_name` | `str` | 实例属性 | 策略实例名称 |
| `vt_symbol` | `str` | 实例属性 | 交易合约本地代码（`symbol.EXCHANGE`） |
| `inited` | `bool` | 实例属性 | 初始化完成标志（`on_init()`返回后由引擎置为`True`） |
| `trading` | `bool` | 实例属性 | 允许交易标志（`on_start()`返回后由引擎置为`True`，`on_stop()`返回后置为`False`） |
| `pos` | `float` | 实例属性 | 当前策略净持仓（多头为正、空头为负、空仓为`0`） |

### 引擎内部调用方法

以下方法由CTA引擎在实例化、界面刷新与参数同步时调用，策略代码通常无需手动调用：

```python
def update_setting(self, setting: dict) -> None
@classmethod
def get_class_parameters(cls) -> dict
def get_parameters(self) -> dict
def get_variables(self) -> dict
def get_data(self) -> dict
```

### 回调函数

由CTA引擎在对应生命周期或事件到达时自动触发；其中`on_init`为抽象方法，子类必须实现：

```python
@abstractmethod
def on_init(self) -> None
def on_start(self) -> None
def on_stop(self) -> None
def on_tick(self, tick: TickData) -> None
def on_bar(self, bar: BarData) -> None
def on_order(self, order: OrderData) -> None
def on_trade(self, trade: TradeData) -> None
def on_stop_order(self, stop_order: StopOrder) -> None
```

- `on_init`：执行期间`self.inited`与`self.trading`均为`False`，通常在此创建`BarGenerator`/`ArrayManager`并调用`load_bar`或`load_tick`加载历史数据。
- `on_start`：函数返回后`self.trading`才变为`True`，因此函数体内不可直接发单。
- `on_stop`：函数返回后`self.trading`变为`False`，引擎随后自动撤销该策略所有活动委托并持久化变量。

### 交易委托与撤单方法

```python
def buy(
    self,
    price: float,
    volume: float,
    stop: bool = False,
    lock: bool = False,
    net: bool = False,
) -> list

def sell(
    self,
    price: float,
    volume: float,
    stop: bool = False,
    lock: bool = False,
    net: bool = False,
) -> list

def short(
    self,
    price: float,
    volume: float,
    stop: bool = False,
    lock: bool = False,
    net: bool = False,
) -> list

def cover(
    self,
    price: float,
    volume: float,
    stop: bool = False,
    lock: bool = False,
    net: bool = False,
) -> list

def send_order(
    self,
    direction: Direction,
    offset: Offset,
    price: float,
    volume: float,
    stop: bool = False,
    lock: bool = False,
    net: bool = False,
) -> list

def cancel_order(self, vt_orderid: str) -> None
def cancel_all(self) -> None
```

- `buy` / `sell` / `short` / `cover`：分别对应买入开仓（`LONG / OPEN`）、卖出平仓（`SHORT / CLOSE`）、卖出开仓（`SHORT / OPEN`）、买入平仓（`LONG / CLOSE`），底层均调用`send_order`。
- `stop`：为`True`时发送停止单（接口不支持交易所停止单时自动转为本地停止单）。
- `lock`：为`True`时启用锁仓转换（有昨仓先平昨，剩余改反向开仓以规避平今费用）。
- `net`：为`True`时启用净仓转换（基于账户整体净仓位调整开平方向）；与`lock`互斥。
- 实盘模式下，`send_order`会按合约的`pricetick`与`min_volume`对价格和数量进行取整。
- 仅当`self.trading`为`True`时才会实际发单或撤单；否则`send_order`返回空列表`[]`，`cancel_order` / `cancel_all`不执行任何操作。

### 数据加载与功能方法

```python
def load_bar(
    self,
    days: int,
    interval: Interval = Interval.MINUTE,
    callback: Callable | None = None,
    use_database: bool = False,
) -> None
def load_tick(self, days: int) -> None
def write_log(self, msg: str) -> None
def get_engine_type(self) -> EngineType
def get_pricetick(self) -> float
def get_size(self) -> int
def put_event(self) -> None
def send_notification(self, msg: str) -> None
def sync_data(self) -> None
```

- `load_bar`：加载最近`days`天的历史K线，并逐根推送给`callback`（默认为`self.on_bar`）。`use_database=True`时直接从本地数据库读取；`use_database=False`时，若合约存在且交易接口支持历史数据（`contract.history_data=True`）则查询交易接口，否则查询已配置的数据服务，上述查询未返回数据时再回退至本地数据库。
- `load_tick`：加载历史Tick数据并逐笔调用`self.on_tick`，用于Tick级别策略初始化。
- `get_engine_type`：返回`EngineType.LIVE`或`EngineType.BACKTESTING`，用于区分实盘与回测环境。
- `get_pricetick` / `get_size`：分别返回交易合约的最小价格跳动与合约乘数。
- `put_event`：仅在`self.inited`为`True`时推送策略状态事件以刷新界面。
- `send_notification`（兼容别名`send_email`）：仅在`self.inited`为`True`时通过已配置的邮件/微信渠道推送通知。
- `sync_data`：仅在`self.trading`为`True`时将策略变量同步保存到磁盘JSON文件（通常由引擎在成交或停止时自动调用）。

---

## `TargetPosTemplate`与`CtaSignal`

模块路径：`vnpy_ctastrategy.template`

```python
class TargetPosTemplate(CtaTemplate):
    tick_add: int = 1
    last_tick: TickData | None = None
    last_bar: BarData | None = None
    target_pos: int = 0

    def set_target_pos(self, target_pos: int) -> None
    def trade(self) -> None
    def check_order_finished(self) -> bool
    def cancel_old_order(self) -> None
    def send_new_order(self) -> None


class CtaSignal(ABC):
    def __init__(self) -> None: ...
    def on_tick(self, tick: TickData) -> None
    @abstractmethod
    def on_bar(self, bar: BarData) -> None
    def set_signal_pos(self, pos: int) -> None
    def get_signal_pos(self) -> Any
```

- `TargetPosTemplate`：继承自`CtaTemplate`的目标持仓管理模板，自动在`variables`中追加`"target_pos"`，负责按目标持仓撤销未成交委托并按最新价追价发单。
- `CtaSignal`：用于将多信号拆分组合的轻量信号基类，内部维护`self.signal_pos`。

---

## `StopOrder`与枚举

模块路径：`vnpy_ctastrategy.base`

```python
class EngineType(Enum):
    LIVE = "实盘"
    BACKTESTING = "回测"

class BacktestingMode(Enum):
    BAR = 1
    TICK = 2

class StopOrderStatus(Enum):
    WAITING = "等待中"
    CANCELLED = "已撤销"
    TRIGGERED = "已触发"

@dataclass
class StopOrder:
    vt_symbol: str
    direction: Direction
    offset: Offset
    price: float
    volume: float
    stop_orderid: str
    strategy_name: str
    datetime: datetime
    lock: bool = False
    net: bool = False
    vt_orderids: list = field(default_factory=list)
    status: StopOrderStatus = StopOrderStatus.WAITING
```

- `StopOrder`在`CtaTemplate.on_stop_order`回调中传入；触发后（`StopOrderStatus.TRIGGERED`），`vt_orderids`记录对应发出的限价委托号列表。
