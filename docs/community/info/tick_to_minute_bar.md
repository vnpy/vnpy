# 从两条 tick 到一根分钟线

假设你在 10:15:30 开始订阅一个合约。第一条行情的最新价是 100，累计成交量是 1,000 手；15 秒后，最新价变成 101，累计成交量增至 1,003 手。这一分钟已经观测到的开、高、低、收分别是多少？成交量该记多少手？

每条 `TickData` 表示一次行情更新。在本例的快照行情中，`last_price` 是最近一次成交的价格，`volume` 是行情源报告的累计成交量。“上一笔 tick”指同一个 `BarGenerator` 上一次处理并保存的有效行情。两条快照之间可能有多笔成交，也可能只有挂单变化。

## 离线运行示例

在已安装 vn.py 的 Python 环境中，将下面的代码保存为 `tick_to_bar.py`，运行 `python tick_to_bar.py`。示例使用合成行情，无需连接交易账户。

```python
from datetime import datetime

from vnpy.trader.constant import Exchange
from vnpy.trader.object import BarData, TickData
from vnpy.trader.utility import BarGenerator


def on_bar(bar: BarData) -> None:
    print(f"{bar.datetime:%H:%M} 开={bar.open_price:g} 高={bar.high_price:g} "
          f"低={bar.low_price:g} 收={bar.close_price:g} 成交量={bar.volume:g}")


bg = BarGenerator(on_bar)
for second, price, volume in [(30, 100, 1000), (45, 101, 1003)]:
    tick = TickData(
        symbol="DEMO",
        exchange=Exchange.LOCAL,
        gateway_name="DEMO",
        datetime=datetime(2026, 11, 4, 10, 15, second),
        last_price=price,
        volume=volume,
        high_price=120,  # 当天早些时候的最高价
        low_price=80,    # 当天早些时候的最低价
    )
    bg.update_tick(tick)

bg.generate()  # 离线数据到此结束，立即将当前分钟线交给 on_bar
```

输出如下。

```text
10:15 开=100 高=101 低=100 收=101 成交量=3
```

## 为什么成交量是 3 手

第一条行情到达时，生成器用最新价 100 初始化开、高、低、收，并保存这条行情。此时还没有上一笔可供比较，无法知道累计的 1,000 手中有多少发生在当前分钟。第二条到达时，最高价和收盘价更新为 101，成交量增加 `1003 - 1000 = 3` 手。这两条快照无法告诉我们这 3 手分成了几笔成交。

两条快照的日内高低价都为 120 和 80，期间没有刷新日内极值。示例中的 10:15 分钟线因此只覆盖接入后观测到的 100 和 101。如果恰好在开盘接入，首条快照携带的日内低价也可能出现在开盘这一分钟。仅凭首条快照，无法还原每笔成交的时刻。

## 接到实盘策略里

在 CTA 策略初始化时为每个合约创建一个生成器，在 `on_tick` 中持续调用同一实例的 `self.bg.update_tick(tick)`。例中两条行情属于同一分钟，第二条到达后分钟线仍在形成。实盘连续接收行情时，例如下一条有效 tick 在 10:16 到达，生成器会先把 10:15 的线交给 `on_bar`，再开始 10:16 的线。若行情暂停，墙上时钟走到整分钟也不会触发这个回调。

示例末尾的 `generate()` 用于取出并清空正在形成的分钟线。在每笔 tick 后调用它，会把同一分钟提前拆成多根线。上例从 10:15:30 才开始观测，输出的成交量和价格范围也只能代表已观测的部分。
