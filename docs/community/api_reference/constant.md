# 枚举常量（`vnpy.trader.constant`）

模块路径：`vnpy.trader.constant`

本模块中的所有常量类均继承自标准库`enum.Enum`。

---

## `Direction`（买卖/持仓方向）

| 枚举成员 | 值（中文环境） | 说明 |
| --- | --- | --- |
| `Direction.LONG` | `"多"` | 买入 / 多头 |
| `Direction.SHORT` | `"空"` | 卖出 / 空头 |
| `Direction.NET` | `"净"` | 净持仓 |

---

## `Offset`（开平方向）

| 枚举成员 | 值（中文环境） | 说明 |
| --- | --- | --- |
| `Offset.NONE` | `""` | 无开平（用于股票等净持仓市场） |
| `Offset.OPEN` | `"开"` | 开仓 |
| `Offset.CLOSE` | `"平"` | 平仓 |
| `Offset.CLOSETODAY` | `"平今"` | 平今仓（上期所 / 上期能源专用） |
| `Offset.CLOSEYESTERDAY` | `"平昨"` | 平昨仓（上期所 / 上期能源专用） |

---

## `Status`（委托状态）

| 枚举成员 | 值（中文环境） | 说明 |
| --- | --- | --- |
| `Status.SUBMITTING` | `"提交中"` | 已发送，等待柜台确认（活动状态） |
| `Status.NOTTRADED` | `"未成交"` | 已挂单未成交（活动状态） |
| `Status.PARTTRADED` | `"部分成交"` | 部分数量已成交，剩余挂单中（活动状态） |
| `Status.ALLTRADED` | `"全部成交"` | 已全部成交（非活动状态） |
| `Status.CANCELLED` | `"已撤销"` | 已撤单（非活动状态） |
| `Status.REJECTED` | `"拒单"` | 被柜台或交易所拒绝（非活动状态） |

---

## `Product`（品种类型）

| 枚举成员 | 值（中文环境） |
| --- | --- |
| `Product.EQUITY` | `"股票"` |
| `Product.FUTURES` | `"期货"` |
| `Product.OPTION` | `"期权"` |
| `Product.INDEX` | `"指数"` |
| `Product.FOREX` | `"外汇"` |
| `Product.SPOT` | `"现货"` |
| `Product.ETF` | `"ETF"` |
| `Product.BOND` | `"债券"` |
| `Product.WARRANT` | `"权证"` |
| `Product.SPREAD` | `"价差"` |
| `Product.FUND` | `"基金"` |
| `Product.CFD` | `"CFD"` |
| `Product.SWAP` | `"互换"` |

---

## `OrderType`（委托类型）

| 枚举成员 | 值（中文环境） | 说明 |
| --- | --- | --- |
| `OrderType.LIMIT` | `"限价"` | 限价单 |
| `OrderType.MARKET` | `"市价"` | 市价单 |
| `OrderType.STOP` | `"STOP"` | 停止单 |
| `OrderType.FAK` | `"FAK"` | Fill and Kill（立即成交剩余自动撤销） |
| `OrderType.FOK` | `"FOK"` | Fill or Kill（全部立即成交否则全部撤销） |
| `OrderType.RFQ` | `"询价"` | 询价请求 |
| `OrderType.ETF` | `"ETF"` | ETF申赎 |
| `OrderType.TAL` | `"盘后"` | 盘后定价委托 |

---

## `OptionType`（期权类型）

| 枚举成员 | 值（中文环境） |
| --- | --- |
| `OptionType.CALL` | `"看涨期权"` |
| `OptionType.PUT` | `"看跌期权"` |

---

## `Interval`（K线周期）

| 枚举成员 | 字符串值 | 说明 |
| --- | --- | --- |
| `Interval.MINUTE` | `"1m"` | 1分钟线 |
| `Interval.HOUR` | `"1h"` | 1小时线 |
| `Interval.DAILY` | `"d"` | 日线 |
| `Interval.WEEKLY` | `"w"` | 周线 |
| `Interval.TICK` | `"tick"` | Tick级数据 |

---

## `Currency`（币种）

| 枚举成员 | 字符串值 |
| --- | --- |
| `Currency.USD` | `"USD"` |
| `Currency.HKD` | `"HKD"` |
| `Currency.CNY` | `"CNY"` |
| `Currency.CAD` | `"CAD"` |

---

## `Exchange`（交易所）

### 国内交易所

| 枚举成员 | 字符串值 | 说明 |
| --- | --- | --- |
| `Exchange.CFFEX` | `"CFFEX"` | 中国金融期货交易所 |
| `Exchange.SHFE` | `"SHFE"` | 上海期货交易所 |
| `Exchange.CZCE` | `"CZCE"` | 郑州商品交易所 |
| `Exchange.DCE` | `"DCE"` | 大连商品交易所 |
| `Exchange.INE` | `"INE"` | 上海国际能源交易中心 |
| `Exchange.GFEX` | `"GFEX"` | 广州期货交易所 |
| `Exchange.SSE` | `"SSE"` | 上海证券交易所 |
| `Exchange.SZSE` | `"SZSE"` | 深圳证券交易所 |
| `Exchange.BSE` | `"BSE"` | 北京证券交易所 |
| `Exchange.SHHK` | `"SHHK"` | 沪港通 |
| `Exchange.SZHK` | `"SZHK"` | 深港通 |
| `Exchange.SGE` | `"SGE"` | 上海黄金交易所 |
| `Exchange.WXE` | `"WXE"` | 无锡不锈钢电子交易中心 |
| `Exchange.CFETS` | `"CFETS"` | 全国银行间同业拆借中心 |
| `Exchange.XBOND` | `"XBOND"` | CFETS X-Bond匿名交易系统 |

### 境外及特殊交易所标识

| 枚举成员 | 字符串值 | 说明 |
| --- | --- | --- |
| `Exchange.SMART` / `NYSE` / `NASDAQ` / `ARCA` / `EDGEA` / `ISLAND` / `BATS` / `IEX` / `AMEX` | 同成员名 | 美股路由与交易所 |
| `Exchange.TSE` | `"TSE"` | 多伦多证券交易所 |
| `Exchange.NYMEX` / `COMEX` / `GLOBEX` / `CME` / `CBOT` | 同成员名 | 芝商所集团各市场 |
| `Exchange.ICE` / `CBOE` / `CFE` / `DME` / `LME` / `BMD` / `TOCOM` / `EUNX` / `KRX` / `SGX` / `SEHK` / `HKFE` / `APEX` | 同成员名 | 境外期货、期权与证券交易所 |
| `Exchange.EUREX` | `"EUX"` | 欧洲期货交易所 |
| `Exchange.IDEALPRO` / `OTC` / `IBKRATS` | 同成员名 | 外汇与场外市场 |
| `Exchange.LOCAL` | `"LOCAL"` | 本地生成的合成或价差合约 |
| `Exchange.GLOBAL` | `"GLOBAL"` | 其他未单列全球市场 |
