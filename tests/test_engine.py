import time
from collections.abc import Callable
from queue import Empty

import pytest

from vnpy.event import EventEngine
from vnpy.trader import engine as engine_module
from vnpy.trader.constant import Direction, Exchange, Offset, OrderType, Product
from vnpy.trader.converter import OffsetConverter, PositionHolding
from vnpy.trader.engine import BaseEngine, MainEngine, OmsEngine, WechatEngine
from vnpy.trader.gateway import BaseGateway
from vnpy.trader.object import (
    CancelRequest,
    ContractData,
    OrderRequest,
    PositionData,
    SubscribeRequest,
)
from vnpy.trader.wechat import Credentials, SessionExpired, WeixinError


class FakeGateway(BaseGateway):
    default_name: str = "FAKE"
    exchanges: list[Exchange] = [Exchange.SHFE]

    def __init__(self, event_engine: EventEngine, gateway_name: str) -> None:
        super().__init__(event_engine, gateway_name)
        self.orders: list[OrderRequest] = []
        self.cancels: list[CancelRequest] = []

    def connect(self, setting: dict[str, str | int | float | bool]) -> None:
        return

    def close(self) -> None:
        return

    def subscribe(self, req: SubscribeRequest) -> None:
        return

    def send_order(self, req: OrderRequest) -> str:
        self.orders.append(req)
        return f"{self.gateway_name}.1"

    def cancel_order(self, req: CancelRequest) -> None:
        self.cancels.append(req)

    def query_account(self) -> None:
        return

    def query_position(self) -> None:
        return


def test_main_engine_routes_send_and_cancel_to_gateway() -> None:
    main_engine: MainEngine = MainEngine()
    try:
        gateway: BaseGateway = main_engine.add_gateway(FakeGateway)
        assert isinstance(gateway, FakeGateway)
        assert main_engine.exchanges == [Exchange.SHFE]

        request: OrderRequest = OrderRequest(
            symbol="rb2410",
            exchange=Exchange.SHFE,
            direction=Direction.LONG,
            type=OrderType.LIMIT,
            volume=1,
            price=3000,
            offset=Offset.OPEN,
        )
        vt_orderid: str = main_engine.send_order(request, FakeGateway.default_name)
        assert vt_orderid == "FAKE.1"
        assert gateway.orders == [request]

        cancel: CancelRequest = CancelRequest(
            orderid="1",
            symbol="rb2410",
            exchange=Exchange.SHFE,
        )
        main_engine.cancel_order(cancel, FakeGateway.default_name)
        assert gateway.cancels == [cancel]

        assert main_engine.send_order(request, "MISSING") == ""
        assert gateway.orders == [request]
    finally:
        main_engine.close()


def wait_until(ready: Callable[[], bool]) -> None:
    deadline: float = time.monotonic() + 2
    while time.monotonic() < deadline:
        if ready():
            return
        time.sleep(0.01)
    raise AssertionError("合约或持仓事件没有进入 OmsEngine")


def publish_shfe_short(gateway: FakeGateway, oms: OmsEngine) -> None:
    contract: ContractData = ContractData(
        gateway_name=FakeGateway.default_name,
        symbol="rb2410",
        exchange=Exchange.SHFE,
        name="rb",
        product=Product.FUTURES,
        size=10,
        pricetick=1,
    )
    position: PositionData = PositionData(
        gateway_name=FakeGateway.default_name,
        symbol="rb2410",
        exchange=Exchange.SHFE,
        direction=Direction.SHORT,
        volume=8,
        yd_volume=5,
    )
    gateway.on_contract(contract)
    gateway.on_position(position)

    def position_loaded() -> bool:
        converter: OffsetConverter | None = oms.get_converter(FakeGateway.default_name)
        if converter is None:
            return False
        holding: PositionHolding | None = converter.get_position_holding(contract.vt_symbol)
        if holding is None:
            return False
        return holding.short_td == 3 and holding.short_yd == 5

    wait_until(position_loaded)


def shfe_close_request() -> OrderRequest:
    return OrderRequest(
        symbol="rb2410",
        exchange=Exchange.SHFE,
        direction=Direction.LONG,
        type=OrderType.LIMIT,
        volume=5,
        price=3500,
        offset=Offset.CLOSE,
    )


def test_oms_convert_order_request_splits_only_after_contract() -> None:
    main_engine: MainEngine = MainEngine()
    try:
        gateway: BaseGateway = main_engine.add_gateway(FakeGateway)
        assert isinstance(gateway, FakeGateway)
        oms_engine: BaseEngine | None = main_engine.get_engine("oms")
        assert isinstance(oms_engine, OmsEngine)
        request: OrderRequest = shfe_close_request()

        # 尚未收到该网关合约事件时，没有转换器，请求原样返回。
        passthrough: list[OrderRequest] = oms_engine.convert_order_request(
            request,
            FakeGateway.default_name,
            False,
            False,
        )
        assert passthrough == [request]
        assert passthrough[0] is request

        publish_shfe_short(gateway, oms_engine)
        converted: list[OrderRequest] = oms_engine.convert_order_request(
            request,
            FakeGateway.default_name,
            False,
            False,
        )
        parts: list[tuple[Offset, float]] = [
            (item.offset, item.volume) for item in converted
        ]
        assert parts == [
            (Offset.CLOSETODAY, 3),
            (Offset.CLOSEYESTERDAY, 2),
        ]
    finally:
        main_engine.close()


def test_send_order_keeps_one_gateway_order_when_conversion_splits() -> None:
    main_engine: MainEngine = MainEngine()
    try:
        gateway: BaseGateway = main_engine.add_gateway(FakeGateway)
        assert isinstance(gateway, FakeGateway)
        oms_engine: BaseEngine | None = main_engine.get_engine("oms")
        assert isinstance(oms_engine, OmsEngine)
        request: OrderRequest = shfe_close_request()
        publish_shfe_short(gateway, oms_engine)

        converted: list[OrderRequest] = oms_engine.convert_order_request(
            request,
            FakeGateway.default_name,
            False,
            False,
        )
        assert len(converted) == 2

        vt_orderid: str = main_engine.send_order(request, FakeGateway.default_name)
        # 转换结果有两腿，send_order 仍只把原始请求交给网关一次。
        assert vt_orderid == "FAKE.1"
        assert gateway.orders == [request]
    finally:
        main_engine.close()


def test_wechat_engine_does_not_update_last_ts_on_send_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    main_engine: MainEngine = MainEngine()
    try:
        wechat_engine: BaseEngine | None = main_engine.get_engine("wechat")
        assert isinstance(wechat_engine, WechatEngine)
        wechat_engine.creds = Credentials(bot_id="bot", token="token")
        wechat_engine.user_id = "user"
        wechat_engine.send_interval = 60

        now: list[float] = [100.0]
        calls: list[str] = []
        last_ts_before_retry: list[float | None] = []
        iterations: int = 0

        def fake_send_text(creds: Credentials, user_id: str, text: str) -> None:
            calls.append(text)
            if len(calls) == 1:
                raise WeixinError("network error")
            wechat_engine.active = False

        def fake_get(block: bool = True, timeout: float | None = None) -> str:
            nonlocal iterations
            if not block:
                raise Empty
            iterations += 1
            if iterations == 2:
                last_ts_before_retry.append(wechat_engine.last_ts)
                now[0] = 101.0
            elif iterations > 3:
                wechat_engine.active = False
            raise Empty

        monkeypatch.setattr(engine_module.time, "monotonic", lambda: now[0])
        monkeypatch.setattr(engine_module, "send_text", fake_send_text)
        monkeypatch.setattr(wechat_engine.queue, "get", fake_get)

        wechat_engine.pending_msgs.append("hello")
        wechat_engine.active = True
        wechat_engine.run()

        assert last_ts_before_retry == [None]
        assert calls == ["hello", "hello"]
        assert wechat_engine.last_ts == 101.0
        assert wechat_engine.pending_msgs == []
    finally:
        main_engine.close()


def test_wechat_engine_preserves_prior_last_ts_on_error_and_throttles_after_success(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    main_engine: MainEngine = MainEngine()
    try:
        wechat_engine: BaseEngine | None = main_engine.get_engine("wechat")
        assert isinstance(wechat_engine, WechatEngine)
        wechat_engine.creds = Credentials(bot_id="bot", token="token")
        wechat_engine.user_id = "user"
        wechat_engine.send_interval = 60
        wechat_engine.last_ts = 100.0

        now: list[float] = [160.0]
        calls: list[str] = []
        last_ts_before_retry: list[float | None] = []
        iterations: int = 0

        def fake_send_text(creds: Credentials, user_id: str, text: str) -> None:
            calls.append(text)
            if len(calls) == 1:
                raise WeixinError("temporary failure")

        def fake_get(block: bool = True, timeout: float | None = None) -> str:
            nonlocal iterations
            if not block:
                raise Empty
            iterations += 1
            if iterations == 2:
                last_ts_before_retry.append(wechat_engine.last_ts)
                now[0] = 161.0
            elif iterations == 3:
                now[0] = 170.0
                return "second"
            elif iterations >= 4:
                wechat_engine.active = False
            raise Empty

        monkeypatch.setattr(engine_module.time, "monotonic", lambda: now[0])
        monkeypatch.setattr(engine_module, "send_text", fake_send_text)
        monkeypatch.setattr(wechat_engine.queue, "get", fake_get)

        wechat_engine.pending_msgs.append("first")
        wechat_engine.active = True
        wechat_engine.run()

        assert last_ts_before_retry == [100.0]
        assert calls == ["first", "first"]
        assert wechat_engine.last_ts == 161.0
        assert wechat_engine.pending_msgs == ["second"]
    finally:
        main_engine.close()


def test_wechat_engine_does_not_update_last_ts_on_session_expired(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    main_engine: MainEngine = MainEngine()
    try:
        wechat_engine: BaseEngine | None = main_engine.get_engine("wechat")
        assert isinstance(wechat_engine, WechatEngine)
        wechat_engine.creds = Credentials(bot_id="bot", token="token")
        wechat_engine.user_id = "user"
        wechat_engine.send_interval = 60

        def fake_send_text(creds: Credentials, user_id: str, text: str) -> None:
            raise SessionExpired("expired")

        def fake_get(block: bool = True, timeout: float | None = None) -> str:
            raise Empty

        monkeypatch.setattr(engine_module.time, "monotonic", lambda: 200.0)
        monkeypatch.setattr(engine_module, "send_text", fake_send_text)
        monkeypatch.setattr(wechat_engine.queue, "get", fake_get)

        wechat_engine.pending_msgs.append("hello")
        wechat_engine.active = True
        wechat_engine.run()

        assert wechat_engine.last_ts is None
        assert wechat_engine.active is False
        assert wechat_engine.pending_msgs == ["hello"]
    finally:
        main_engine.close()
