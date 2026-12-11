# 脚本策略开发教程（`ScriptEngine`）

与事件回调驱动的`CtaTemplate`、`StrategyTemplate`不同，`vnpy_scripttrader`提供的`ScriptEngine`采用**主动轮询与交互式调用**模式。它不绑定单一合约或单一接口，适合编写篮子委托执行、组合行情监控与消息通知、多账户/跨接口查询以及Jupyter交互式交易脚本，不提供历史回测引擎。

`ScriptEngine`支持图形界面托管与Jupyter/命令行交互两种运行方式，底层调用的是同一套接口。

## 前置条件与文件约定

- 环境依赖：Python 3.13，已安装`vnpy`、`vnpy_scripttrader`以及需要连接的交易接口模块（如`vnpy_ctp`）。
- 脚本文件位置与入口：
  - 托管脚本不限存放目录，在[ScriptTrader模块](../app/script_trader.md)中点击【打开】选择对应的`.py`文件即可加载。
  - 托管脚本需定义入口函数`def run(engine: ScriptEngine) -> None:`；文件名建议采用下划线风格（如`demo_script.py`），避免与Python标准库或第三方包重名。
- 合约就绪前提：`subscribe`、发单、`get_position_by_symbol`、`get_bars`均依赖合约缓存，请确保接口已登录并完成合约查询后再执行。

## 方式一：图形界面托管运行（`ScriptTraderApp`）

先在VeighNa Trader主界面连接好交易接口，再在[ScriptTrader模块](../app/script_trader.md)中选择脚本并点击【启动】/【停止】（托管模式下无需在脚本内调用`connect_gateway`）。

下面以[demo_script.py](https://github.com/vnpy/vnpy/blob/master/examples/veighna_trader/demo_script.py)为例，演示托管脚本的基本结构：订阅行情、打印合约信息，并在循环中每隔3秒轮询一次最新行情。

```python
from time import sleep

from vnpy_scripttrader import ScriptEngine


def run(engine: ScriptEngine):
    """订阅合约、打印合约信息并每3秒轮询最新行情。"""
    vt_symbols = ["IF2506.CFFEX", "rb2510.SHFE"]

    # 订阅行情
    engine.subscribe(vt_symbols)

    # 获取合约信息
    for vt_symbol in vt_symbols:
        contract = engine.get_contract(vt_symbol)
        msg = f"合约信息，{contract}"
        engine.write_log(msg)

    # 持续运行，使用strategy_active来判断是否要退出程序
    while engine.strategy_active:
        # 轮询获取行情
        for vt_symbol in vt_symbols:
            tick = engine.get_tick(vt_symbol)
            msg = f"最新行情, {tick}"
            engine.write_log(msg)

        # 等待3秒进入下一轮
        sleep(3)
```

要点说明：

- 引擎会在独立线程中执行`run(engine)`；`while`循环必须通过`engine.strategy_active`判断是否继续，并在每轮适当`sleep`。
- 点击【停止】后`engine.strategy_active`变为`False`，线程退出循环后结束；引擎停止时不会自动撤单，如脚本内有挂单需在循环结束后自行处理。

## 方式二：Jupyter/命令行交互运行（`init_cli_trading`）

下面以[demo_notebook.ipynb](https://github.com/vnpy/vnpy/blob/master/examples/notebook_trading/demo_notebook.ipynb)为例，演示在Jupyter Notebook中通过`init_cli_trading`交互式连接接口、查询数据与报撤单的完整流程。

### 1. 初始化引擎并连接接口

`init_cli_trading`会一次性创建事件引擎、主引擎、目标接口与`ScriptEngine`（支持传入多个接口类）：

```python
from vnpy.trader.utility import load_json

from vnpy_scripttrader import init_cli_trading
from vnpy_ctp import CtpGateway

# 连接到服务器
setting = load_json("connect_ctp.json")
engine = init_cli_trading([CtpGateway])
engine.connect_gateway(setting, "CTP")
```

> `connect_ctp.json`位于`.vntrader`目录下，包含用户名、密码、经纪商代码、交易服务器、行情服务器、产品名称、授权编码、产品信息等字段；柜台环境填“实盘”或“测试”，省略时按实盘连接。其他接口的配置字段可参考对应接口类的`default_setting`。调用`connect_gateway`后请等待登录与合约查询完成，再执行后续单元格。

### 2. 查询全量数据与实时行情

`ScriptEngine`的查询接口支持传入`use_df=True`，将返回结果转为`pandas.DataFrame`，便于在Notebook中查看和分析：

```python
# 查询所有合约
engine.get_all_contracts(use_df=True)

# 查询资金
engine.get_all_accounts(use_df=True)

# 查询持仓
engine.get_all_positions(use_df=True)

# 查询活动委托
engine.get_all_active_orders(use_df=True)

# 订阅行情
engine.subscribe(["sc2209.INE"])

# 查询行情
engine.get_tick("sc2209.INE", use_df=True)
```

### 3. 下单、查单与撤单

发单函数返回本地委托号`vt_orderid`，可据此查询委托状态或发起撤单：

```python
# 委托下单
vt_orderid = engine.buy("sc2209.INE", 32, 1000)
print(vt_orderid)

# 查询特定委托
engine.get_order(vt_orderid)

# 委托撤单
engine.cancel_order(vt_orderid)
```

## 常用接口补充说明

上面两个示例覆盖了最核心的用法，下面补充说明`ScriptEngine`其余常用接口与注意事项。

### 查询接口

连接上交易接口并成功订阅数据后：

- 底层接口不停向主引擎推送新的数据；
- 主引擎里维护着一个`ticks`字典用于缓存不同标的的最新Tick数据（仅能缓存最新数据）；
- 所有查询接口均支持`use_df: bool = False`，默认返回数据对象或列表，设为`True`时转为`pandas.DataFrame`（无数据时返回`None`），便于数据分析。

常用查询接口按查询范围分为三类：

- 单条查询：`get_tick(vt_symbol)`、`get_contract(vt_symbol)`、`get_order(vt_orderid)`、`get_account(vt_accountid)`、`get_position(vt_positionid)`、`get_position_by_symbol(vt_symbol, direction)`。其中`vt_accountid`格式为`接口名.资金账号`，`vt_positionid`格式为`接口名.合约.交易所.方向`（方向为`多`/`空`/`净`）。
- 批量查询：`get_ticks(vt_symbols)`、`get_orders(vt_orderids)`、`get_trades(vt_orderid)`（返回该委托号对应的全部成交）。
- 全量查询：`get_all_contracts()`、`get_all_active_orders()`（含提交中、未成交、部分成交）、`get_all_accounts()`、`get_all_positions()`。

配置好全局数据服务后，也可以通过`get_bars`拉取从指定起始日期至今的历史K线（`start_date`格式为`YYYYMMDD`；在Jupyter或命令行模式下使用前，需先调用一次`engine.init()`初始化数据服务）：

```python
from vnpy.trader.constant import Interval

bars = engine.get_bars(
    vt_symbol="rb2610.SHFE",
    start_date="20260101",
    interval=Interval.MINUTE,
    use_df=False,
)
```

### 交易与通知接口

- 快捷下单：`buy`、`sell`、`short`、`cover`均接收`(vt_symbol, price, volume, order_type=OrderType.LIMIT)`，返回本地委托号`vt_orderid`。四个下单指令的开平语义与委托类型详见[委托流转与持仓管理](../concepts/order_and_position.md)。
- 底层下单：`send_order(vt_symbol, price, volume, direction, offset, order_type)`，用于显式指定方向与开平发单。`ScriptEngine`发单**不经过`OffsetConverter`转换**，上期所/上期能源平仓请直接使用该方法。
- 撤单、日志与通知：`cancel_order(vt_orderid)`按本地委托号撤单；`write_log(msg)`输出日志；`send_notification(msg)`通过全局配置的邮箱或微信推送通知（兼容`send_email`）。

## 延伸阅读

- [ScriptTrader应用模块](../app/script_trader.md)：图形界面加载、启动、停止与清空日志操作。
- [无界面实盘运行](../howto/no_ui_trading.md)：按期货交易时段自动启停的无界面守护脚本。
- [核心数据对象API参考](../api_reference/object.md)：查阅`TickData`、`BarData`、`OrderData`、`PositionData`等数据类字段。
