# 交易接口基类（`vnpy.trader.gateway`）

模块路径：`vnpy.trader.gateway`

---

## `BaseGateway`

```python
class BaseGateway(ABC):
    default_name: str = ""
    default_setting: dict[str, str | int | float | bool] = {}
    exchanges: list[Exchange] = []

    def __init__(self, event_engine: EventEngine, gateway_name: str) -> None: ...
```

底层交易柜台接入抽象基类，所有交易接口均继承自该类（子类实现方法需保持非阻塞与线程安全）。

### 属性

| 属性名 | 类型 | 说明 |
| --- | --- | --- |
| `default_name` | `str` | 接口默认名称（如`"CTP"`） |
| `default_setting` | `dict[str, str \| int \| float \| bool]` | 连接配置字段及默认值字典 |
| `exchanges` | `list[Exchange]` | 该接口支持的交易所枚举列表 |
| `event_engine` | `EventEngine` | 关联的事件驱动引擎实例 |
| `gateway_name` | `str` | 当前接口实例名称 |

### 抽象方法（子类必须实现）

```python
@abstractmethod
def connect(self, setting: dict) -> None

@abstractmethod
def close(self) -> None

@abstractmethod
def subscribe(self, req: SubscribeRequest) -> None

@abstractmethod
def send_order(self, req: OrderRequest) -> str

@abstractmethod
def cancel_order(self, req: CancelRequest) -> None

@abstractmethod
def query_account(self) -> None

@abstractmethod
def query_position(self) -> None
```

- `connect(setting)`：传入连接配置并发起柜台登录与初始查询。
- `close()`：断开连接并释放底层资源。
- `subscribe(req)`：订阅指定合约实时行情。
- `send_order(req)`：发送委托请求并返回本地委托号`vt_orderid`。
- `cancel_order(req)`：发送撤单请求。
- `query_account()` / `query_position()`：主动查询资金账户或持仓信息。

### 可选重写方法

```python
def send_quote(self, req: QuoteRequest) -> str
def cancel_quote(self, req: CancelRequest) -> None
def query_history(self, req: HistoryRequest) -> list[BarData]
def get_default_setting(self) -> dict[str, str | int | float | bool]
```

- `send_quote(req)` / `cancel_quote(req)`：发送双边报价（默认返回`""`）或撤销报价。
- `query_history(req)`：查询柜台历史K线数据（默认返回`[]`）。
- `get_default_setting()`：返回类属性`default_setting`。

### 事件推送回调方法

```python
def on_event(self, type: str, data: object = None) -> None
def on_tick(self, tick: TickData) -> None
def on_trade(self, trade: TradeData) -> None
def on_order(self, order: OrderData) -> None
def on_position(self, position: PositionData) -> None
def on_account(self, account: AccountData) -> None
def on_quote(self, quote: QuoteData) -> None
def on_contract(self, contract: ContractData) -> None
def on_log(self, log: LogData) -> None
def write_log(self, msg: str) -> None
```

- `on_event(type, data)`：构造`Event(type, data)`并推入`event_engine`。
- `on_tick` / `on_trade` / `on_position` / `on_quote`：同时推入对应全市场事件与`+ data.vt_symbol`定向事件。
- `on_order(order)`：同时推入`EVENT_ORDER`与`EVENT_ORDER + order.vt_orderid`。
- `on_account(account)`：同时推入`EVENT_ACCOUNT`与`EVENT_ACCOUNT + account.vt_accountid`。
- `on_contract(contract)` / `on_log(log)`：推入`EVENT_CONTRACT`或`EVENT_LOG`事件。
- `write_log(msg)`：使用当前`gateway_name`构造`LogData`并调用`on_log`。
