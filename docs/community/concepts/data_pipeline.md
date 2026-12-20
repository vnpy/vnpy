# 行情、K线合成与序列容器

VeighNa中常用的行情数据分为Tick数据（`TickData`）和K线数据（`BarData`），同时提供K线生成模块（`BarGenerator`）和K线时间序列管理模块（`ArrayManager`），分别用于多周期K线合成和指标计算。

---

## 行情数据

`TickData`是储存行情快照信息的数据容器，记录最新价、买卖盘口以及当日累计的成交量与成交额；`BarData`是储存K线信息的数据容器，记录某个周期内的开高低收价格以及该周期内的新增成交量与成交额。两者的完整字段见[数据对象API参考](../api_reference/object.md)。

---

## K线生成模块（`BarGenerator`）

`BarGenerator`是K线生成模块，可将Tick数据合成为1分钟K线，也可将1分钟K线继续合成为更长周期的K线。大部分接口都只推送Tick数据；即使一部分平台提供K线推送支持，因为需要平台先完成合成，数据到达本地的速度依然慢于Tick数据，因此实盘中通常基于Tick数据在本地实时合成K线。

![Tick合成1分钟与5分钟K线的时间关系](https://vnpy-doc.oss-cn-shanghai.aliyuncs.com/concept/bar_synthesis_timeline.png)

调用`update_tick`函数传入Tick数据合成1分钟K线时，有三个关键规则：

- 跨分钟推送与开始时间：分钟线与小时线均以**K线开始时间**标记。`BarGenerator`并不是在整点时钟到达时自动推送，而是在收到下一分钟的第一笔有效Tick后，才将上一分钟合成完毕的K线推送出去（若某分钟无行情推送，上一根K线会等到下一笔有效Tick到达时再推送）。
- 成交量与成交额差值累加：柜台推送的Tick成交量与成交额通常为当日累计值，`BarGenerator`通过相邻两笔Tick的累计值之差，累加得到当前1分钟K线内的成交量与成交额。
- 日内极值补齐：国内期货行情为定时快照，两笔快照之间可能出现更高或更低的成交价。当最新Tick刷新当日最高价或最低价时，`BarGenerator`会将其同步更新到当前1分钟K线的最高价或最低价中，避免遗漏盘中极值。

> 注意：生成器启动后的首笔有效Tick（尚无上一笔基准），以及跨交易日后累计成交量回落的首笔Tick，无法区分当前是开盘首笔还是盘中接入/断线重连。为避免将此前全天的累计量额或极值错误并入当前分钟，此时仅使用最新价初始化K线，不吸收当日累计高低价、成交量与成交额。如需完整还原开盘首分钟，请提前接入连续行情或直接使用数据源提供的分钟K线。

如需将1分钟K线合成为更长周期的K线，可在创建`BarGenerator`实例时传入`window`、`on_window_bar`等参数，再调用`update_bar`函数持续传入实时合成或历史加载的1分钟K线。不同周期的切分规则如下：

- N分钟线：按时钟整点切分，`window`参数必须能整除60（60除外，即2、3、4、5、6、10、12、15、20、30），在每个周期的最后一根1分钟K线走完时推送。
- 小时线：需传入`interval=Interval.HOUR`。小时线并非固定累计满60根1分钟线，而是在收到第59分钟K线或下一小时的1分钟K线时推送1小时K线；多小时周期（`window > 1`）则每合成满`window`根1小时K线推送一次。
- 日线：需传入`interval=Interval.DAILY`与每日收盘时间`daily_end`，通过匹配每日收盘前最后一根1分钟K线的时间戳触发推送，并将日K线时间戳设为收盘当日的`00:00:00`。因为1分钟K线采用开始时间标记，国内市场下午`15:00`收盘对应的最后一根1分钟K线时间为`14:59:00`，因此合成日线时需传入`daily_end=time(14, 59)`。

---

## 多合约K线合成（`PortfolioBarGenerator`）

`PortfolioBarGenerator`是多合约组合模块（`vnpy_portfoliostrategy`）提供的多合约K线合成示例，调用`update_tick`函数传入Tick数据后，会按分钟将同一时间点有行情的多个合约以`vt_symbol`为键打包成`dict[str, BarData]`字典同步推送。

如果某个合约在当前分钟没有行情，则不会出现在本次推送的`bars`字典中；读取指定合约的K线前，应先检查该合约是否存在（如通过`bars.get(vt_symbol)`获取），避免遇到不活跃合约时直接取值报错。如需合成更长周期的多合约K线，可在创建实例时传入`window`、`on_window_bars`、`interval`等参数，并调用`update_bars`函数持续传入1分钟K线数据，周期切分规则与`BarGenerator`一致。

---

## K线时间序列管理模块（`ArrayManager`）

![从原始行情到K线与指标序列](https://vnpy-doc.oss-cn-shanghai.aliyuncs.com/concept/data_overview.png)

`ArrayManager`是K线时间序列管理模块，用于将持续传入的K线维护为固定长度的`NumPy`数组，并内置了基于`TA-Lib`的常用技术指标函数。数组默认长度为100，如需调整可在创建实例时传入`size`参数（`size`不能小于指标计算所需的周期长度）。

每次调用`update_bar`函数传入新K线时，`ArrayManager`会将最新数据写入序列末尾`[-1]`，同时移除最早的一根K线，保持窗口长度固定。

因为很多技术指标对最少K线数量有要求，数据不足时计算结果会不准确或无效，所以只有累计传入的K线数量达到`size`后，`am.inited`才会变为`True`。需要注意，`am.inited`只反映`ArrayManager`内K线数量是否达到初始化要求，与策略实例自身的`inited`状态不同。如果策略初始化加载的历史数据换算成目标周期后不足`size`根，策略虽已完成初始化，但`am.inited`仍为`False`，要等后续新K线补齐后指标计算才会生效。

调用内置指标函数时，默认只返回最新一根K线的计算结果；传入`array=True`参数则会返回完整的历史指标数组，便于对比前值或判断交叉。另外，同一个`ArrayManager`实例只用来维护同一种周期的K线，如果需要同时参考多个周期，应分别创建对应的`BarGenerator`与`ArrayManager`实例。

---

`BarGenerator`与`ArrayManager`的完整签名见[工具组件API参考](../api_reference/utility.md)。
