# 开平转换器（`vnpy.trader.converter`）

模块路径：`vnpy.trader.converter`

---

## `PositionHolding`

```python
class PositionHolding:
    def __init__(self, contract: ContractData) -> None: ...
```

跟踪单个合约的多空总仓、今仓、昨仓及活动平仓委托冻结量。

### 属性

| 属性名 | 类型 | 说明 |
| --- | --- | --- |
| `vt_symbol` | `str` | 本地合约代码 |
| `exchange` | `Exchange` | 所属交易所 |
| `active_orders` | `dict[str, OrderData]` | 活动委托字典（键为`vt_orderid`） |
| `long_pos` / `long_yd` / `long_td` | `float` | 多头总仓、昨仓、今仓 |
| `short_pos` / `short_yd` / `short_td` | `float` | 空头总仓、昨仓、今仓 |
| `long_pos_frozen` / `long_yd_frozen` / `long_td_frozen` | `float` | 多头总冻结、昨仓冻结、今仓冻结 |
| `short_pos_frozen` / `short_yd_frozen` / `short_td_frozen` | `float` | 空头总冻结、昨仓冻结、今仓冻结 |

### 方法

```python
def update_position(self, position: PositionData) -> None
def update_order(self, order: OrderData) -> None
def update_order_request(self, req: OrderRequest, vt_orderid: str) -> None
def update_trade(self, trade: TradeData) -> None
def calculate_frozen(self) -> None
def sum_pos_frozen(self) -> None
def convert_order_request_shfe(self, req: OrderRequest) -> list[OrderRequest]
def convert_order_request_lock(self, req: OrderRequest) -> list[OrderRequest]
def convert_order_request_net(self, req: OrderRequest) -> list[OrderRequest]
```

---

## `OffsetConverter`

```python
class OffsetConverter:
    def __init__(self, oms_engine: OmsEngine) -> None: ...
```

维护接口下各合约的`PositionHolding`，按交易所规则及锁仓/净仓标志拆分委托请求。

### 属性

| 属性名 | 类型 | 说明 |
| --- | --- | --- |
| `holdings` | `dict[str, PositionHolding]` | 各合约持仓跟踪字典（键为`vt_symbol`） |

### 方法

```python
def update_position(self, position: PositionData) -> None
def update_trade(self, trade: TradeData) -> None
def update_order(self, order: OrderData) -> None
def update_order_request(self, req: OrderRequest, vt_orderid: str) -> None
def get_position_holding(self, vt_symbol: str) -> PositionHolding | None
def convert_order_request(
    self,
    req: OrderRequest,
    lock: bool,
    net: bool = False,
) -> list[OrderRequest]
def is_convert_required(self, vt_symbol: str) -> bool
```

- `convert_order_request`：无需转换时原样返回`[req]`；否则按`lock`、`net`或`SHFE / INE`规则分发至`PositionHolding`拆分。
- `is_convert_required`：未找到合约或`contract.net_position == True`时返回`False`。
