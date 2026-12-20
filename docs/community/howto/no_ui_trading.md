# 无界面实盘运行

下面以[run.py](https://github.com/vnpy/vnpy/blob/master/examples/no_ui/run.py)为例，介绍如何使用父子进程守护模式在交易时段自动启动`MainEngine`、连接`CTP`接口并运行CTA策略，在非交易时段自动关闭释放资源。

## 工作机制

国内期货市场分为日盘与夜盘，且CTP柜台在夜盘收盘后会关闭并在次日早盘前重启。为了实现开盘前自动启动、收盘后自动退出，`examples/no_ui/run.py`采用了父子双进程结构：

1. 父进程（`run_parent`）：7×24小时常驻，每隔5秒检查一次当前系统时间是否处于交易时段（日盘`08:45 ~ 15:00`、夜盘`20:45 ~ 次日 02:45`）。进入交易时段时拉起子进程，收盘后等待子进程退出并重置状态。
2. 子进程（`run_child`）：创建`EventEngine`与`MainEngine`，加载`CtpGateway`和`CtaStrategyApp`，连接柜台并自动初始化、启动全部已配置的CTA策略；当检测到非交易时段时，主动调用`main_engine.close()`安全退出。

> **前置准备**：无界面脚本会读取运行时目录`.vntrader/`下的接口连接配置（本例为`connect_ctp.json`）与策略实例配置（`cta_strategy_setting.json`）。首次运行前，请先在图形界面中登录一次接口并添加好策略实例，或直接编辑对应的JSON配置文件。

---

## 完整运行脚本

```python
import importlib
import multiprocessing
import sys
from time import sleep
from datetime import datetime, time

from vnpy.event import EventEngine
from vnpy.trader.setting import SETTINGS
from vnpy.trader.engine import MainEngine, LogEngine
from vnpy.trader.logger import INFO, logger
from vnpy.trader.utility import load_json
import vnpy.trader.logger as vnpy_logger

from vnpy_ctp import CtpGateway
from vnpy_ctastrategy import CtaStrategyApp, CtaEngine
from vnpy_ctastrategy.base import EVENT_CTA_LOG


# 日志配置在导入logger模块时读取。覆盖 vt_setting.json 中的配置后，重新加载才会生效。
SETTINGS["log.active"] = True
SETTINGS["log.level"] = INFO
SETTINGS["log.console"] = True
SETTINGS["log.file"] = True
importlib.reload(vnpy_logger)


# connect_ctp.json 字段：用户名、密码、经纪商代码、交易服务器、行情服务器、
# 产品名称、授权编码、产品信息。柜台环境填“实盘”或“测试”，省略时按实盘连接。
ctp_setting: dict = load_json("connect_ctp.json")


# 国内期货日盘与夜盘交易时段
DAY_START = time(8, 45)
DAY_END = time(15, 0)

NIGHT_START = time(20, 45)
NIGHT_END = time(2, 45)


def check_trading_period() -> bool:
    """判断当前时间是否处于日盘或夜盘交易时段"""
    current_time = datetime.now().time()

    trading = False
    if (
        (current_time >= DAY_START and current_time <= DAY_END)
        or (current_time >= NIGHT_START)
        or (current_time <= NIGHT_END)
    ):
        trading = True

    return trading


def run_child() -> None:
    """子进程运行函数"""
    event_engine: EventEngine = EventEngine()
    main_engine: MainEngine = MainEngine(event_engine)
    main_engine.add_gateway(CtpGateway)
    cta_engine: CtaEngine = main_engine.add_app(CtaStrategyApp)
    logger.info("主引擎创建成功")

    log_engine: LogEngine = main_engine.get_engine("log")       # type: ignore
    event_engine.register(EVENT_CTA_LOG, log_engine.process_log_event)
    logger.info("注册日志事件监听")

    main_engine.connect(ctp_setting, "CTP")
    logger.info("连接CTP接口")

    sleep(60)

    cta_engine.init_engine()
    logger.info("CTA策略初始化完成")

    cta_engine.init_all_strategies()
    sleep(60)   # 留出足够时间完成策略初始化
    logger.info("CTA策略全部初始化")

    cta_engine.start_all_strategies()
    logger.info("CTA策略全部启动")

    while True:
        sleep(10)

        trading = check_trading_period()
        if not trading:
            logger.info("关闭子进程")
            main_engine.close()
            sys.exit(0)


def run_parent() -> None:
    """父进程运行函数"""
    print("启动CTA策略守护父进程")

    child_process = None

    while True:
        trading = check_trading_period()

        # 交易时段内启动子进程
        if trading and child_process is None:
            print("启动子进程")
            child_process = multiprocessing.Process(target=run_child)
            child_process.start()
            print("子进程启动成功")

        # 非交易时段等待子进程退出
        if not trading and child_process is not None:
            if not child_process.is_alive():
                child_process = None
                print("子进程关闭成功")

        sleep(5)


if __name__ == "__main__":
    run_parent()
```

---

## 关键步骤说明

1. 日志事件转发：图形界面下CTA策略日志由界面组件监听显示；无界面模式下需手动将`EVENT_CTA_LOG`注册到`log_engine.process_log_event`，策略的`write_log`输出才会写入终端和日志文件。
2. 异步等待（`sleep`）：`main_engine.connect`与`cta_engine.init_all_strategies`在底层均为异步执行。连接后等待`sleep(60)`完成合约信息查询，策略初始化后再等待`sleep(60)`完成历史数据加载。
