# 查询历史数据

调用数据服务接口前，请先完成[数据服务配置](../info/datafeed.md)。

## 加载所需的包和数据结构

```python
from datetime import datetime

from vnpy.trader.constant import Exchange, Interval
from vnpy.trader.datafeed import BaseDatafeed, get_datafeed
from vnpy.trader.object import BarData, HistoryRequest, TickData

# 获取数据服务实例
datafeed: BaseDatafeed = get_datafeed()
```

## 获取K线级别的历史数据

```python
req: HistoryRequest = HistoryRequest(
    # 合约代码（示例cu888为米筐连续合约代码，仅用于示范，具体合约代码请根据需求查询数据服务提供商）
    symbol="cu888",
    # 合约所在交易所
    exchange=Exchange.SHFE,
    # 历史数据开始时间
    start=datetime(2026, 1, 1),
    # 历史数据结束时间
    end=datetime(2026, 4, 30),
    # 数据时间粒度，默认可选分钟级、小时级和日级，具体选择需要结合该数据服务的权限和需求自行选择
    interval=Interval.DAILY
)

# 获取K线历史数据
bars: list[BarData] = datafeed.query_bar_history(req)
```

## 获取Tick级别的历史数据

由于Tick数据量较大，下载前请先确认所配置的数据服务是否提供Tick数据的下载服务。

```python
req: HistoryRequest = HistoryRequest(
    # 合约代码（示例cu888为米筐连续合约代码，仅用于示范，具体合约代码请根据需求查询数据服务提供商）
    symbol="cu888",
    # 合约所在交易所
    exchange=Exchange.SHFE,
    # 历史数据开始时间
    start=datetime(2026, 1, 1),
    # 历史数据结束时间
    end=datetime(2026, 4, 30),
    # 数据时间粒度，为Tick级别
    interval=Interval.TICK
)

# 获取Tick历史数据
ticks: list[TickData] = datafeed.query_tick_history(req)
```
