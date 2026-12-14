"""
Run an RPC service over the CTP gateway with or without a GUI.
"""

from time import sleep

from vnpy.event import EventEngine, Event
from vnpy.trader.engine import MainEngine
from vnpy.trader.ui import MainWindow, create_qapp
from vnpy.trader.event import EVENT_LOG
from vnpy.trader.object import LogData
from vnpy.trader.utility import load_json
from vnpy_ctp import CtpGateway
from vnpy_rpcservice import RpcServiceApp
from vnpy_rpcservice.rpc_service.engine import RpcEngine, EVENT_RPC_LOG


def main_ui() -> None:
    """
    Open the main window with the CTP gateway and the RPC service app.
    """
    qapp = create_qapp()

    event_engine = EventEngine()

    main_engine = MainEngine(event_engine)

    main_engine.add_gateway(CtpGateway)
    main_engine.add_app(RpcServiceApp)

    main_window = MainWindow(main_engine, event_engine)
    main_window.showMaximized()

    qapp.exec()


def process_log_event(event: Event) -> None:
    """
    Print a log event as a timestamp and a message.
    """
    log: LogData = event.data
    msg: str = f"{log.time}\t{log.msg}"
    print(msg)


def main_terminal() -> None:
    """
    Connect to CTP and start the RPC service from the terminal.
    """
    event_engine: EventEngine = EventEngine()
    event_engine.register(EVENT_LOG, process_log_event)
    event_engine.register(EVENT_RPC_LOG, process_log_event)

    main_engine: MainEngine = MainEngine(event_engine)
    main_engine.add_gateway(CtpGateway)
    rpc_engine: RpcEngine = main_engine.add_app(RpcServiceApp)

    # connect_ctp.json 字段：用户名、密码、经纪商代码、交易服务器、行情服务器、
    # 产品名称、授权编码、产品信息。柜台环境填“实盘”或“测试”，省略时按实盘连接。
    setting: dict = load_json("connect_ctp.json")
    main_engine.connect(setting, "CTP")
    sleep(60)

    rep_address: str = "tcp://127.0.0.1:2014"
    pub_address: str = "tcp://127.0.0.1:4102"
    rpc_engine.start(rep_address, pub_address)

    while True:
        sleep(1)


if __name__ == "__main__":
    # Run in GUI mode
    # main_ui()

    # Run in CLI mode
    main_terminal()
