# 事件驱动与引擎架构

VeighNa采用事件驱动架构来处理实时行情、委托回报与定时任务，框架内部由`EventEngine`（事件驱动引擎）、`MainEngine`（主引擎）、`OmsEngine`（订单管理引擎）与`BaseGateway`（交易接口）四个核心组件协同工作。

---

## 核心引擎协作

![VeighNa核心引擎协作架构](https://vnpy-doc.oss-cn-shanghai.aliyuncs.com/concept/architecture_engine.png)

以策略发出一笔委托到收到成交回报为例，这四个组件的协作分为主动调用与异步事件两条路径：

1. 策略触发交易信号后发出委托请求，先交由`MainEngine`统一处理。
2. 若系统加载了事前风控模块（`RiskManagerApp`），委托会先经过风控检查，通过后再由`MainEngine`按接口名称路由给对应的`BaseGateway`，发往外部柜台。
3. 柜台返回委托确认或成交回报时，`BaseGateway`将其解析为标准数据对象（如`OrderData`、`TradeData`），推入`EventEngine`的事件队列。
4. `EventEngine`按顺序取出事件，先通知`OmsEngine`更新内存缓存，再依次触发策略回调与图形界面刷新。

---

## `EventEngine`：事件驱动引擎

`EventEngine`是框架内部的消息总线，后台线程从事件队列中依次取出事件，按注册顺序分发给对应的监听函数。此外，事件引擎默认每隔1秒（可通过`interval`参数调整）生成一次`EVENT_TIMER`定时事件，方便用户或功能模块按需监听并实现定时逻辑。

所有事件回调都在同一条线程中依次执行，同一时刻只会处理一个事件，不会出现多个回调同时修改策略数据的情况。不过，**不要在`on_tick`、`on_bar`等回调函数中执行耗时阻塞操作**（如网络请求、慢速磁盘读写或重型模型计算），否则会堵塞事件队列，导致后续行情与成交回报延迟；耗时任务应放到独立线程或进程中异步处理。

---

## `MainEngine`：主引擎

`MainEngine`是交易程序的顶层入口。创建主引擎时，系统会自动启动`EventEngine`并加载日志、订单管理等内置基础引擎；随后再调用`add_gateway`函数挂载交易接口（如`CtpGateway`、`ToraStockGateway`），调用`add_app`函数加载策略或工具模块（如`CtaStrategyApp`、`RiskManagerApp`）。因为各市场底层API的连接管理、断线重连和回报解析都封装在各自的`BaseGateway`中，上层策略只面对统一接口，切换交易通道时无需改动策略代码。

策略或界面发起行情订阅、委托、撤单等主动请求时，`MainEngine`默认按接口名称将请求路由给对应的`BaseGateway`。此外，用户还可以按需加载以下模块来扩展发单流程：

- 事前风控模块（`RiskManagerApp`）：加载后，委托在发往柜台前会先经过已启用的风控规则检查，全部通过后才放行（详见[RiskManager使用说明](../app/risk_manager.md)）。
- 本地模拟交易模块（`PaperAccountApp`）：加载后，交易委托与撤单会由本地模拟引擎接管，基于实时行情盘口进行本地撮合，方便在连接行情后直接开展模拟测试（详见[PaperAccount使用说明](../app/paper_account.md)）。

---

## `OmsEngine`：状态缓存

系统运行期间收到的最新行情、委托、成交、持仓与合约信息，统一由内置的`OmsEngine`在内存中维护。调用`MainEngine`的`get_tick`、`get_order`、`get_all_positions`、`get_contract`等查询函数时，返回的是`OmsEngine`缓存中的最新数据。

因为`OmsEngine`在`MainEngine`创建时就已完成事件监听注册，早于后续加载的各类策略引擎，所以每当收到柜台回报时，系统总是先更新`OmsEngine`缓存和`OffsetConverter`的持仓冻结状态，再触发策略回调。因此在`on_tick`、`on_order`或`on_trade`回调中查询缓存时，读取到的始终是已同步更新后的最新状态。

需要注意，`OmsEngine`仅缓存本次运行期间收到的最新状态（例如每个合约只保留最新一笔`TickData`），不负责历史数据存储；程序重启后，账户的委托、成交与持仓需在重新连接接口后由柜台重新推送恢复。

---

核心引擎与事件引擎的完整类和方法签名见[核心引擎API参考](../api_reference/engine.md)与[事件引擎API参考](../api_reference/event.md)。
