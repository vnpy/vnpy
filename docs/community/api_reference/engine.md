# 核心引擎（`vnpy.trader.engine`）

模块路径：`vnpy.trader.engine`

---

## `BaseEngine`

```python
class BaseEngine(ABC):
    @abstractmethod
    def __init__(
        self,
        main_engine: MainEngine,
        event_engine: EventEngine,
        engine_name: str,
    ) -> None: ...
```

功能子引擎抽象基类。

### 属性

| 属性名 | 类型 | 说明 |
| --- | --- | --- |
| `main_engine` | `MainEngine` | 关联的主引擎实例 |
| `event_engine` | `EventEngine` | 关联的事件引擎实例 |
| `engine_name` | `str` | 子引擎在主引擎中注册的唯一名称 |

### 方法

```python
def close(self) -> None
```

---

## `MainEngine`

```python
class MainEngine:
    def __init__(self, event_engine: EventEngine | None = None) -> None: ...
```

交易平台主引擎，管理交易接口、功能子引擎与应用模块，并路由主动交易指令。

### 属性

| 属性名 | 类型 | 说明 |
| --- | --- | --- |
| `event_engine` | `EventEngine` | 事件驱动引擎实例 |
| `gateways` | `dict[str, BaseGateway]` | 已注册交易接口字典（键为`gateway_name`） |
| `engines` | `dict[str, BaseEngine]` | 已注册子引擎字典（键为`engine_name`） |
| `apps` | `dict[str, BaseApp]` | 已注册应用模块字典（键为`app_name`） |
| `exchanges` | `list[Exchange]` | 已注册接口支持的交易所列表 |

### 组件注册与查询方法

```python
def add_engine(self, engine_class: type[EngineType]) -> EngineType
def add_gateway(self, gateway_class: type[BaseGateway], gateway_name: str = "") -> BaseGateway
def add_app(self, app_class: type[BaseApp]) -> BaseEngine
def init_engines(self) -> None
def get_gateway(self, gateway_name: str) -> BaseGateway | None
def get_engine(self, engine_name: str) -> BaseEngine | None
def get_default_setting(self, gateway_name: str) -> dict[str, str | bool | int | float] | None
def get_all_gateway_names(self) -> list[str]
def get_all_apps(self) -> list[BaseApp]
def get_all_exchanges(self) -> list[Exchange]
```

- `add_gateway`：实例化并注册交易接口并返回该实例（`gateway_name`为空字符串时使用`gateway_class.default_name`）。
- `add_app`：注册应用模块，实例化并返回其对应的业务子引擎（`app.engine_class`）。

### 交易指令、通知与关闭方法

```python
def connect(self, setting: dict, gateway_name: str) -> None
def subscribe(self, req: SubscribeRequest, gateway_name: str) -> None
def send_order(self, req: OrderRequest, gateway_name: str) -> str
def cancel_order(self, req: CancelRequest, gateway_name: str) -> None
def send_quote(self, req: QuoteRequest, gateway_name: str) -> str
def cancel_quote(self, req: CancelRequest, gateway_name: str) -> None
def query_history(self, req: HistoryRequest, gateway_name: str) -> list[BarData]
def write_log(self, msg: str, source: str = "MainEngine") -> None
def send_notification(self, content: str, subject: str | None = None) -> None
def close(self) -> None
```

- `send_order` / `send_quote`：返回本地委托号`vt_orderid`或报价号`vt_quoteid`；未找到指定接口时返回`""`。
- `query_history`：未找到指定接口时返回`[]`。
- `send_notification`：同时向已配置的邮件与微信渠道发送通知（`subject`缺省取当前时间字符串）。

---

## `OmsEngine`

```python
class OmsEngine(BaseEngine):
    def __init__(self, main_engine: MainEngine, event_engine: EventEngine) -> None: ...
```

订单管理子引擎（`engine_name = "oms"`），维护全市场最新状态内存缓存与各接口的`OffsetConverter`。

### 属性

| 属性名 | 类型 | 索引键 |
| --- | --- | --- |
| `ticks` | `dict[str, TickData]` | `vt_symbol` |
| `orders` | `dict[str, OrderData]` | `vt_orderid` |
| `active_orders` | `dict[str, OrderData]` | `vt_orderid`（仅活动委托） |
| `trades` | `dict[str, TradeData]` | `vt_tradeid` |
| `positions` | `dict[str, PositionData]` | `vt_positionid` |
| `accounts` | `dict[str, AccountData]` | `vt_accountid` |
| `contracts` | `dict[str, ContractData]` | `vt_symbol` |
| `quotes` / `active_quotes` | `dict[str, QuoteData]` | `vt_quoteid` |
| `offset_converters` | `dict[str, OffsetConverter]` | `gateway_name` |

### 方法（均同步绑定在`MainEngine`上）

```python
def get_tick(self, vt_symbol: str) -> TickData | None
def get_order(self, vt_orderid: str) -> OrderData | None
def get_trade(self, vt_tradeid: str) -> TradeData | None
def get_position(self, vt_positionid: str) -> PositionData | None
def get_account(self, vt_accountid: str) -> AccountData | None
def get_contract(self, vt_symbol: str) -> ContractData | None
def get_quote(self, vt_quoteid: str) -> QuoteData | None

def get_all_ticks(self) -> list[TickData]
def get_all_orders(self) -> list[OrderData]
def get_all_trades(self) -> list[TradeData]
def get_all_positions(self) -> list[PositionData]
def get_all_accounts(self) -> list[AccountData]
def get_all_contracts(self) -> list[ContractData]
def get_all_quotes(self) -> list[QuoteData]
def get_all_active_orders(self) -> list[OrderData]
def get_all_active_quotes(self) -> list[QuoteData]

def update_order_request(self, req: OrderRequest, vt_orderid: str, gateway_name: str) -> None
def convert_order_request(
    self,
    req: OrderRequest,
    gateway_name: str,
    lock: bool,
    net: bool = False,
) -> list[OrderRequest]
def get_converter(self, gateway_name: str) -> OffsetConverter | None
```

---

## `LogEngine`

```python
class LogEngine(BaseEngine):
    def __init__(self, main_engine: MainEngine, event_engine: EventEngine) -> None: ...
```

日志子引擎（`engine_name = "log"`），默认注册监听`EVENT_LOG`。输出开关、日志级别（`DEBUG` ~ `CRITICAL`）、终端打印及文件落盘（默认写入`.vntrader/log/vt_YYYYMMDD.log`）分别由`SETTINGS`中的`log.active`、`log.level`、`log.console`、`log.file`控制。

### 方法

```python
def process_log_event(self, event: Event) -> None
def register_log(self, event_type: str) -> None
```

---

## `EmailEngine`

```python
class EmailEngine(BaseEngine):
    def __init__(self, main_engine: MainEngine, event_engine: EventEngine) -> None: ...
```

邮件通知子引擎（`engine_name = "email"`），读取`SETTINGS["email.*"]`配置并通过后台线程发送邮件。

### 方法

```python
def send_email(self, subject: str, content: str, receiver: str | None = None) -> None
def close(self) -> None
```

- `send_email`：未指定`receiver`时默认使用`SETTINGS["email.receiver"]`。

---

## `WechatEngine`

```python
class WechatEngine(BaseEngine):
    setting_filename: str = "wechat_setting.json"
    def __init__(self, main_engine: MainEngine, event_engine: EventEngine) -> None: ...
```

微信通知子引擎（`engine_name = "wechat"`），读取`.vntrader/wechat_setting.json`配置并通过后台线程推送微信消息。

### 方法

```python
def send_wechat(self, msg: str) -> None
def bind(self, creds: Credentials, user_id: str) -> None
def unbind(self) -> None
def close(self) -> None
```
