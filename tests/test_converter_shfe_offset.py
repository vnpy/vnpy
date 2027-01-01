from typing import TYPE_CHECKING, cast

from vnpy.trader.constant import Direction, Exchange, Offset, OrderType, Product
from vnpy.trader.converter import OffsetConverter, PositionHolding
from vnpy.trader.object import ContractData, OrderRequest

if TYPE_CHECKING:
    from vnpy.trader.engine import OmsEngine


class ContractBook:
    def __init__(self, contract: ContractData | None) -> None:
        self.contract: ContractData | None = contract

    def get_contract(self, vt_symbol: str) -> ContractData | None:
        if self.contract is not None and vt_symbol == self.contract.vt_symbol:
            return self.contract
        return None


def make_contract(exchange: Exchange) -> ContractData:
    return ContractData(
        gateway_name="FAKE",
        symbol="rb2410",
        exchange=exchange,
        name="rb",
        product=Product.FUTURES,
        size=10,
        pricetick=1,
    )


def make_request(exchange: Exchange, volume: float, offset: Offset) -> OrderRequest:
    return OrderRequest(
        symbol="rb2410",
        exchange=exchange,
        direction=Direction.LONG,
        type=OrderType.LIMIT,
        volume=volume,
        price=3500,
        offset=offset,
    )


def make_converter(exchange: Exchange, short_td: float, short_yd: float) -> OffsetConverter:
    contract: ContractData = make_contract(exchange)
    converter: OffsetConverter = OffsetConverter(cast("OmsEngine", ContractBook(contract)))
    holding: PositionHolding | None = converter.get_position_holding(contract.vt_symbol)
    assert holding is not None
    holding.short_td = short_td
    holding.short_yd = short_yd
    holding.short_pos = short_td + short_yd
    return converter


def test_shfe_close_preserves_explicit_close_yesterday() -> None:
    converter: OffsetConverter = make_converter(Exchange.SHFE, short_td=3, short_yd=5)
    request: OrderRequest = make_request(Exchange.SHFE, volume=2, offset=Offset.CLOSEYESTERDAY)

    converted: list[OrderRequest] = converter.convert_order_request(request, lock=False)

    assert [(req.offset, req.volume) for req in converted] == [(Offset.CLOSEYESTERDAY, 2)]


def test_shfe_close_preserves_explicit_close_yesterday_without_today_position() -> None:
    converter: OffsetConverter = make_converter(Exchange.SHFE, short_td=3, short_yd=0)
    request: OrderRequest = make_request(Exchange.SHFE, volume=2, offset=Offset.CLOSEYESTERDAY)

    converted: list[OrderRequest] = converter.convert_order_request(request, lock=False)

    assert [(req.offset, req.volume) for req in converted] == [(Offset.CLOSEYESTERDAY, 2)]


def test_shfe_close_preserves_explicit_close_today_when_volume_exceeds_td() -> None:
    converter: OffsetConverter = make_converter(Exchange.SHFE, short_td=2, short_yd=5)
    request: OrderRequest = make_request(Exchange.SHFE, volume=3, offset=Offset.CLOSETODAY)

    converted: list[OrderRequest] = converter.convert_order_request(request, lock=False)

    assert [(req.offset, req.volume) for req in converted] == [(Offset.CLOSETODAY, 3)]


def test_ine_close_preserves_explicit_close_offsets() -> None:
    converter: OffsetConverter = make_converter(Exchange.INE, short_td=2, short_yd=5)

    cyd_req: OrderRequest = make_request(Exchange.INE, volume=2, offset=Offset.CLOSEYESTERDAY)
    ctd_req: OrderRequest = make_request(Exchange.INE, volume=3, offset=Offset.CLOSETODAY)

    assert [(req.offset, req.volume) for req in converter.convert_order_request(cyd_req, lock=False)] == [
        (Offset.CLOSEYESTERDAY, 2)
    ]
    assert [(req.offset, req.volume) for req in converter.convert_order_request(ctd_req, lock=False)] == [
        (Offset.CLOSETODAY, 3)
    ]


def test_shfe_close_still_splits_generic_close_and_none_offsets() -> None:
    holding: PositionHolding = PositionHolding(make_contract(Exchange.SHFE))
    holding.short_td = 2
    holding.short_yd = 5
    holding.short_pos = 7

    for offset in (Offset.CLOSE, Offset.NONE):
        request: OrderRequest = make_request(Exchange.SHFE, volume=4, offset=offset)
        converted: list[OrderRequest] = holding.convert_order_request_shfe(request)
        assert [(req.offset, req.volume) for req in converted] == [
            (Offset.CLOSETODAY, 2),
            (Offset.CLOSEYESTERDAY, 2),
        ]
