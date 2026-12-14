# 读写数据库

调用数据库接口前，请先完成[数据库配置](../info/database.md)。

## 加载所需的包和数据结构

```python
from datetime import datetime

from vnpy.trader.constant import Exchange, Interval
from vnpy.trader.database import BaseDatabase, get_database
from vnpy.trader.object import BarData, TickData

# 获取数据库实例
database: BaseDatabase = get_database()
```

## 配置合约与时间参数

```python
# 合约代码，888为米筐的连续合约，仅用于示范，具体合约代码请根据需求自行更改
symbol: str = "cu888"

# 交易所，目标合约的交易所
exchange: Exchange = Exchange.SHFE

# 历史数据开始时间，精确到日
start: datetime = datetime(2026, 1, 1)

# 历史数据结束时间，精确到日
end: datetime = datetime(2026, 4, 30)

# 数据的时间粒度，这里示例采用日级别
interval: Interval = Interval.DAILY
```

## 读取数据

如数据库指定时间段没有数据，返回空列表。

```python
# 读取数据库中K线数据
bars: list[BarData] = database.load_bar_data(
    symbol=symbol,
    exchange=exchange,
    interval=interval,
    start=start,
    end=end
)

# 读取数据库中Tick数据
ticks: list[TickData] = database.load_tick_data(
    symbol=symbol,
    exchange=exchange,
    start=start,
    end=end
)
```

## 写入数据

准备好`BarData`或`TickData`列表后（例如通过[查询历史数据](datafeed.md)调用`datafeed.query_bar_history`拉取，或由外部CSV文件转换生成），可调用`save_bar_data`与`save_tick_data`批量写入数据库：

```python
from vnpy.trader.datafeed import BaseDatafeed, get_datafeed
from vnpy.trader.object import HistoryRequest

# 示例：先从数据服务拉取历史K线，再写入本地数据库
datafeed: BaseDatafeed = get_datafeed()
req: HistoryRequest = HistoryRequest(
    symbol=symbol,
    exchange=exchange,
    start=start,
    end=end,
    interval=interval,
)
bar_data: list[BarData] = datafeed.query_bar_history(req)
if bar_data:
    database.save_bar_data(bar_data)

# 示例：拉取历史Tick并写入本地数据库
tick_req: HistoryRequest = HistoryRequest(
    symbol=symbol,
    exchange=exchange,
    start=start,
    end=end,
    interval=Interval.TICK,
)
tick_data: list[TickData] = datafeed.query_tick_history(tick_req)
if tick_data:
    database.save_tick_data(tick_data)
```

## 删除数据

注意：删除操作**不可恢复，且不按时间范围过滤**（上文的`start`、`end`仅用于读取）。`delete_bar_data`会清空该合约对应周期的全部K线，`delete_tick_data`会清空该合约的全部Tick，请谨慎调用。

```python
# 删除数据库中K线数据
database.delete_bar_data(
    symbol=symbol,
    exchange=exchange,
    interval=interval
)

# 删除数据库中Tick数据
database.delete_tick_data(
    symbol=symbol,
    exchange=exchange
)
```
