# 数据对象（`vnpy.trader.object`）

模块路径：`vnpy.trader.object`

本模块中的所有数据容器与请求对象均使用`@dataclass`定义。

---

## 常量

```python
ACTIVE_STATUSES: set[Status] = {Status.SUBMITTING, Status.NOTTRADED, Status.PARTTRADED}
```

活动委托状态集合。

---

## `BaseData`

所有回报数据类的基类。

| 字段名 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `gateway_name` | `str` | 必填 | 数据来源的底层接口名称 |
| `extra` | `dict \| None` | `None`（`init=False`） | 扩展附加字段字典 |

---

## `TickData`

继承自`BaseData`。记录最新成交、五档盘口快照与日内统计信息。初始化后自动生成`self.vt_symbol = f"{self.symbol}.{self.exchange.value}"`。

| 字段名 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `gateway_name` | `str` | 必填 | 接口名称 |
| `symbol` | `str` | 必填 | 合约代码 |
| `exchange` | `Exchange` | 必填 | 交易所枚举 |
| `datetime` | `datetime` | 必填 | 行情时间戳（带时区） |
| `name` | `str` | `""` | 合约名称 |
| `volume` | `float` | `0` | 当日累计成交量 |
| `turnover` | `float` | `0` | 当日累计成交额 |
| `open_interest` | `float` | `0` | 持仓量 |
| `last_price` | `float` | `0` | 最新成交价 |
| `last_volume` | `float` | `0` | 最新一笔成交量 |
| `limit_up` | `float` | `0` | 涨停价 |
| `limit_down` | `float` | `0` | 跌停价 |
| `open_price` | `float` | `0` | 当日开盘价 |
| `high_price` | `float` | `0` | 当日最高价 |
| `low_price` | `float` | `0` | 当日最低价 |
| `pre_close` | `float` | `0` | 昨日收盘价 |
| `bid_price_1` ~ `bid_price_5` | `float` | `0` | 买一至买五价 |
| `ask_price_1` ~ `ask_price_5` | `float` | `0` | 卖一至卖五价 |
| `bid_volume_1` ~ `bid_volume_5` | `float` | `0` | 买一至买五量 |
| `ask_volume_1` ~ `ask_volume_5` | `float` | `0` | 卖一至卖五量 |
| `localtime` | `datetime \| None` | `None` | 本地接收时间 |
| `vt_symbol` | `str` | 自动生成 | `{symbol}.{exchange.value}` |

---

## `BarData`

继承自`BaseData`。记录某一周期的K线数据。初始化后自动生成`self.vt_symbol`。

| 字段名 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `gateway_name` | `str` | 必填 | 接口名称 |
| `symbol` | `str` | 必填 | 合约代码 |
| `exchange` | `Exchange` | 必填 | 交易所枚举 |
| `datetime` | `datetime` | 必填 | K线开始时间戳（带时区） |
| `interval` | `Interval \| None` | `None` | K线周期枚举 |
| `volume` | `float` | `0` | 当前周期成交量 |
| `turnover` | `float` | `0` | 当前周期成交额 |
| `open_interest` | `float` | `0` | 持仓量 |
| `open_price` | `float` | `0` | 开盘价 |
| `high_price` | `float` | `0` | 最高价 |
| `low_price` | `float` | `0` | 最低价 |
| `close_price` | `float` | `0` | 收盘价 |
| `vt_symbol` | `str` | 自动生成 | `{symbol}.{exchange.value}` |

---

## `OrderData`

继承自`BaseData`。跟踪单笔委托的最新状态。初始化后自动生成`vt_symbol`与`vt_orderid`。

| 字段名 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `gateway_name` | `str` | 必填 | 接口名称 |
| `symbol` | `str` | 必填 | 合约代码 |
| `exchange` | `Exchange` | 必填 | 交易所枚举 |
| `orderid` | `str` | 必填 | 接口内委托编号 |
| `type` | `OrderType` | `OrderType.LIMIT` | 委托类型 |
| `direction` | `Direction \| None` | `None` | 买卖方向 |
| `offset` | `Offset` | `Offset.NONE` | 开平方向 |
| `price` | `float` | `0` | 委托价格 |
| `volume` | `float` | `0` | 委托总数量 |
| `traded` | `float` | `0` | 已成交数量 |
| `status` | `Status` | `Status.SUBMITTING` | 委托状态 |
| `datetime` | `datetime \| None` | `None` | 委托时间 |
| `reference` | `str` | `""` | 委托来源标识 |
| `vt_symbol` | `str` | 自动生成 | `{symbol}.{exchange.value}` |
| `vt_orderid` | `str` | 自动生成 | `{gateway_name}.{orderid}` |

```python
def is_active(self) -> bool
def create_cancel_request(self) -> CancelRequest
```

---

## `TradeData`

继承自`BaseData`。记录单笔成交回报（一笔`OrderData`可能分批产生多笔`TradeData`）。

| 字段名 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `gateway_name` | `str` | 必填 | 接口名称 |
| `symbol` | `str` | 必填 | 合约代码 |
| `exchange` | `Exchange` | 必填 | 交易所枚举 |
| `orderid` | `str` | 必填 | 关联委托编号 |
| `tradeid` | `str` | 必填 | 成交编号 |
| `direction` | `Direction \| None` | `None` | 买卖方向 |
| `offset` | `Offset` | `Offset.NONE` | 开平方向 |
| `price` | `float` | `0` | 成交价格 |
| `volume` | `float` | `0` | 成交数量 |
| `datetime` | `datetime \| None` | `None` | 成交时间 |
| `vt_symbol` | `str` | 自动生成 | `{symbol}.{exchange.value}` |
| `vt_orderid` | `str` | 自动生成 | `{gateway_name}.{orderid}` |
| `vt_tradeid` | `str` | 自动生成 | `{gateway_name}.{tradeid}` |

---

## `PositionData`

继承自`BaseData`。记录单个合约在特定方向上的持仓信息。

| 字段名 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `gateway_name` | `str` | 必填 | 接口名称 |
| `symbol` | `str` | 必填 | 合约代码 |
| `exchange` | `Exchange` | 必填 | 交易所枚举 |
| `direction` | `Direction` | 必填 | 持仓方向（`LONG` / `SHORT` / `NET`） |
| `volume` | `float` | `0` | 总持仓量 |
| `frozen` | `float` | `0` | 冻结持仓量 |
| `price` | `float` | `0` | 持仓均价 |
| `pnl` | `float` | `0` | 持仓盈亏 |
| `yd_volume` | `float` | `0` | 昨持仓量 |
| `vt_symbol` | `str` | 自动生成 | `{symbol}.{exchange.value}` |
| `vt_positionid` | `str` | 自动生成 | `{gateway_name}.{vt_symbol}.{direction.value}` |

---

## `AccountData`

继承自`BaseData`。记录资金账户余额与冻结信息。

| 字段名 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `gateway_name` | `str` | 必填 | 接口名称 |
| `accountid` | `str` | 必填 | 资金账户编号 |
| `balance` | `float` | `0` | 账户总资金余额 |
| `frozen` | `float` | `0` | 冻结资金 |
| `available` | `float` | 自动生成 | 可用资金（`balance - frozen`） |
| `vt_accountid` | `str` | 自动生成 | `{gateway_name}.{accountid}` |

---

## `LogData`

继承自`BaseData`。记录日志消息内容与级别。

| 字段名 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `gateway_name` | `str` | 必填 | 日志来源名称 |
| `msg` | `str` | 必填 | 日志文本 |
| `level` | `int` | `INFO` | 日志级别 |
| `time` | `datetime` | 自动生成 | 记录时间（`datetime.now()`） |

---

## `ContractData`

继承自`BaseData`。记录可交易合约的基础规格信息。

| 字段名 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `gateway_name` | `str` | 必填 | 接口名称 |
| `symbol` | `str` | 必填 | 合约代码 |
| `exchange` | `Exchange` | 必填 | 交易所枚举 |
| `name` | `str` | 必填 | 合约名称 |
| `product` | `Product` | 必填 | 品种类型枚举 |
| `size` | `float` | 必填 | 合约乘数 |
| `pricetick` | `float` | 必填 | 最小价格跳动 |
| `min_volume` | `float` | `1` | 最小委托数量 |
| `max_volume` | `float \| None` | `None` | 最大委托数量 |
| `stop_supported` | `bool` | `False` | 柜台是否支持原生停止单 |
| `net_position` | `bool` | `False` | 是否采用净持仓模式 |
| `history_data` | `bool` | `False` | 接口是否提供历史K线查询 |
| `option_strike` | `float \| None` | `None` | 期权行权价 |
| `option_underlying` | `str \| None` | `None` | 期权标的物`vt_symbol` |
| `option_type` | `OptionType \| None` | `None` | 期权类型（看涨/看跌） |
| `option_listed` | `datetime \| None` | `None` | 期权上市日 |
| `option_expiry` | `datetime \| None` | `None` | 期权到期日 |
| `option_portfolio` | `str \| None` | `None` | 期权品种组合名 |
| `option_index` | `str \| None` | `None` | 同行权价期权区分索引 |
| `vt_symbol` | `str` | 自动生成 | `{symbol}.{exchange.value}` |

---

## `QuoteData`

继承自`BaseData`。记录双边报价的最新状态。

| 字段名 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `gateway_name` | `str` | 必填 | 接口名称 |
| `symbol` | `str` | 必填 | 合约代码 |
| `exchange` | `Exchange` | 必填 | 交易所枚举 |
| `quoteid` | `str` | 必填 | 接口内报价编号 |
| `bid_price` | `float` | `0.0` | 买方报价价格 |
| `bid_volume` | `int` | `0` | 买方报价数量 |
| `ask_price` | `float` | `0.0` | 卖方报价价格 |
| `ask_volume` | `int` | `0` | 卖方报价数量 |
| `bid_offset` | `Offset` | `Offset.NONE` | 买方开平方向 |
| `ask_offset` | `Offset` | `Offset.NONE` | 卖方开平方向 |
| `status` | `Status` | `Status.SUBMITTING` | 报价状态 |
| `datetime` | `datetime \| None` | `None` | 报价时间 |
| `reference` | `str` | `""` | 报价来源标识 |
| `vt_symbol` | `str` | 自动生成 | `{symbol}.{exchange.value}` |
| `vt_quoteid` | `str` | 自动生成 | `{gateway_name}.{quoteid}` |

```python
def is_active(self) -> bool
def create_cancel_request(self) -> CancelRequest
```

---

## 请求对象

### `SubscribeRequest`

| 字段名 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `symbol` | `str` | 必填 | 合约代码 |
| `exchange` | `Exchange` | 必填 | 交易所枚举 |
| `vt_symbol` | `str` | 自动生成 | `{symbol}.{exchange.value}` |

### `OrderRequest`

| 字段名 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `symbol` | `str` | 必填 | 合约代码 |
| `exchange` | `Exchange` | 必填 | 交易所枚举 |
| `direction` | `Direction` | 必填 | 买卖方向 |
| `type` | `OrderType` | 必填 | 委托类型 |
| `volume` | `float` | 必填 | 委托数量 |
| `price` | `float` | `0` | 委托价格 |
| `offset` | `Offset` | `Offset.NONE` | 开平方向 |
| `reference` | `str` | `""` | 引用标识 |
| `vt_symbol` | `str` | 自动生成 | `{symbol}.{exchange.value}` |

```python
def create_order_data(self, orderid: str, gateway_name: str) -> OrderData
```

### `CancelRequest`

| 字段名 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `orderid` | `str` | 必填 | 待撤销的委托编号 |
| `symbol` | `str` | 必填 | 合约代码 |
| `exchange` | `Exchange` | 必填 | 交易所枚举 |
| `vt_symbol` | `str` | 自动生成 | `{symbol}.{exchange.value}` |

### `HistoryRequest`

| 字段名 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `symbol` | `str` | 必填 | 合约代码 |
| `exchange` | `Exchange` | 必填 | 交易所枚举 |
| `start` | `datetime` | 必填 | 起始时间 |
| `end` | `datetime \| None` | `None` | 结束时间 |
| `interval` | `Interval \| None` | `None` | 数据周期枚举 |
| `vt_symbol` | `str` | 自动生成 | `{symbol}.{exchange.value}` |

### `QuoteRequest`

| 字段名 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `symbol` | `str` | 必填 | 合约代码 |
| `exchange` | `Exchange` | 必填 | 交易所枚举 |
| `bid_price` | `float` | 必填 | 买方报价价格 |
| `bid_volume` | `int` | 必填 | 买方报价数量 |
| `ask_price` | `float` | 必填 | 卖方报价价格 |
| `ask_volume` | `int` | 必填 | 卖方报价数量 |
| `bid_offset` | `Offset` | `Offset.NONE` | 买方开平方向 |
| `ask_offset` | `Offset` | `Offset.NONE` | 卖方开平方向 |
| `reference` | `str` | `""` | 报价来源标识 |
| `vt_symbol` | `str` | 自动生成 | `{symbol}.{exchange.value}` |

```python
def create_quote_data(self, quoteid: str, gateway_name: str) -> QuoteData
```
