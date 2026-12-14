# 事件引擎（`vnpy.event` & `vnpy.trader.event`）

模块路径：`vnpy.event`、`vnpy.trader.event`

---

## `HandlerType`

```python
HandlerType: TypeAlias = Callable[[Event], None]
```

事件监听回调函数类型别名。

---

## `Event`

```python
class Event:
    def __init__(self, type: str, data: Any = None) -> None: ...
```

事件对象。

### 属性

| 属性名 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `type` | `str` | 必填 | 事件类型字符串（用于匹配已注册的监听函数列表） |
| `data` | `Any` | `None` | 事件携带的数据（如`TickData`、`OrderData`等；`EVENT_TIMER`时为`None`） |

---

## `EventEngine`

```python
class EventEngine:
    def __init__(self, interval: int = 1) -> None: ...
```

线程安全的事件驱动引擎，`interval`为`EVENT_TIMER`定时触发间隔秒数（默认`1`秒）。

### 方法

```python
def start(self) -> None
def stop(self) -> None
def put(self, event: Event) -> None
def register(self, type: str, handler: HandlerType) -> None
def unregister(self, type: str, handler: HandlerType) -> None
def register_general(self, handler: HandlerType) -> None
def unregister_general(self, handler: HandlerType) -> None
```

- `register_general`：注册接收所有类型事件的通用监听函数（在对应`type`的监听函数执行完毕后调用）。

---

## 标准事件常量

`EVENT_TIMER`定义于`vnpy.event`（同时在`vnpy.trader.event`中重导出），其余业务事件常量均定义于`vnpy.trader.event`：

| 常量名 | 所属模块 | 字符串值 | `event.data`类型 | 定向派生事件（由`BaseGateway`同时推入） |
| --- | --- | --- | --- | --- |
| `EVENT_TIMER` | `vnpy.event` | `"eTimer"` | `None` | 无 |
| `EVENT_TICK` | `vnpy.trader.event` | `"eTick."` | `TickData` | `EVENT_TICK + tick.vt_symbol` |
| `EVENT_TRADE` | `vnpy.trader.event` | `"eTrade."` | `TradeData` | `EVENT_TRADE + trade.vt_symbol` |
| `EVENT_ORDER` | `vnpy.trader.event` | `"eOrder."` | `OrderData` | `EVENT_ORDER + order.vt_orderid` |
| `EVENT_POSITION` | `vnpy.trader.event` | `"ePosition."` | `PositionData` | `EVENT_POSITION + position.vt_symbol` |
| `EVENT_ACCOUNT` | `vnpy.trader.event` | `"eAccount."` | `AccountData` | `EVENT_ACCOUNT + account.vt_accountid` |
| `EVENT_QUOTE` | `vnpy.trader.event` | `"eQuote."` | `QuoteData` | `EVENT_QUOTE + quote.vt_symbol` |
| `EVENT_CONTRACT` | `vnpy.trader.event` | `"eContract."` | `ContractData` | 无 |
| `EVENT_LOG` | `vnpy.trader.event` | `"eLog"` | `LogData` | 无 |
