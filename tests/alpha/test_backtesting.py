from datetime import datetime
from typing import cast

import polars as pl

from vnpy.alpha.lab import AlphaLab
from vnpy.alpha.strategy.backtesting import BacktestingEngine
from vnpy.alpha.strategy.template import AlphaStrategy
from vnpy.trader.constant import Direction, Exchange, Status
from vnpy.trader.object import BarData, OrderData, TradeData
from vnpy.trader.utility import extract_vt_symbol


def new_engine(vt_symbols: list[str], capital: float = 1_000_000) -> BacktestingEngine:
    engine: BacktestingEngine = BacktestingEngine(cast(AlphaLab, object()))
    engine.vt_symbols = list(vt_symbols)
    engine.capital = capital
    engine.cash = capital
    for vt_symbol in vt_symbols:
        engine.long_rates[vt_symbol] = 0
        engine.short_rates[vt_symbol] = 0
        engine.sizes[vt_symbol] = 1
        engine.priceticks[vt_symbol] = 0.01
    return engine


def make_bar(
    vt_symbol: str,
    dt: datetime,
    open_price: float,
    high_price: float,
    low_price: float,
    close_price: float,
) -> BarData:
    symbol: str
    exchange: Exchange
    symbol, exchange = extract_vt_symbol(vt_symbol)
    return BarData(
        gateway_name="BACKTESTING",
        symbol=symbol,
        exchange=exchange,
        datetime=dt,
        open_price=open_price,
        high_price=high_price,
        low_price=low_price,
        close_price=close_price,
    )


def add_history(engine: BacktestingEngine, bars: list[BarData]) -> None:
    for bar in bars:
        engine.dts.add(bar.datetime)
        engine.history_data[(bar.datetime, bar.vt_symbol)] = bar


class InitOrderStrategy(AlphaStrategy):
    order_symbol: str = "A.SSE"
    order_direction: Direction = Direction.LONG
    order_price: float = 10.0
    order_volume: float = 100

    def on_init(self) -> None:
        self.seen_symbols: list[set[str]] = []
        self.order_updates: list[tuple[str, Status]] = []
        if self.order_direction == Direction.LONG:
            self.buy(self.order_symbol, self.order_price, self.order_volume)
        else:
            self.short(self.order_symbol, self.order_price, self.order_volume)

    def on_bars(self, bars: dict[str, BarData]) -> None:
        self.seen_symbols.append(set(bars))

    def on_trade(self, trade: TradeData) -> None:
        return

    def update_order(self, order: OrderData) -> None:
        super().update_order(order)
        self.order_updates.append((order.vt_symbol, order.status))


class MultiSymbolOrderStrategy(AlphaStrategy):
    def on_init(self) -> None:
        self.sent: bool = False
        self.seen_symbols: list[set[str]] = []

    def on_bars(self, bars: dict[str, BarData]) -> None:
        self.seen_symbols.append(set(bars))
        if not self.sent:
            self.short("A.SSE", 10.0, 100)
            self.buy("B.SSE", 21.0, 50)
            self.sent = True

    def on_trade(self, trade: TradeData) -> None:
        return


def test_cross_order_skips_order_when_bar_missing() -> None:
    dt1: datetime = datetime(2024, 1, 2)
    engine: BacktestingEngine = new_engine(["A.SSE", "B.SSE"])
    add_history(engine, [make_bar("B.SSE", dt1, 20.0, 21.0, 19.0, 20.0)])
    engine.add_strategy(InitOrderStrategy, {}, pl.DataFrame())
    assert isinstance(engine.strategy, InitOrderStrategy)

    engine.strategy.on_init()
    engine.new_bars(dt1)

    orders: list[OrderData] = engine.get_all_orders()
    assert len(orders) == 1
    assert orders[0].vt_symbol == "A.SSE"
    assert orders[0].status == Status.SUBMITTING
    assert orders[0].vt_orderid in engine.active_limit_orders
    assert engine.get_all_trades() == []
    assert engine.strategy.seen_symbols == [{"B.SSE"}]
    assert engine.strategy.order_updates == []


def test_run_backtesting_with_on_init_order_and_delayed_start_symbol() -> None:
    dt1: datetime = datetime(2024, 1, 2)
    dt2: datetime = datetime(2024, 1, 3)
    engine: BacktestingEngine = new_engine(["A.SSE", "B.SSE"])
    add_history(
        engine,
        [
            make_bar("B.SSE", dt1, 20.0, 21.0, 19.0, 20.0),
            make_bar("A.SSE", dt2, 10.5, 11.0, 9.5, 10.2),
            make_bar("B.SSE", dt2, 20.0, 21.0, 19.0, 20.5),
        ],
    )
    engine.add_strategy(
        InitOrderStrategy,
        {"order_symbol": "A.SSE", "order_direction": Direction.SHORT, "order_price": 10.0},
        pl.DataFrame(),
    )

    engine.run_backtesting()

    assert isinstance(engine.strategy, InitOrderStrategy)
    assert engine.strategy.seen_symbols == [{"B.SSE"}, {"A.SSE", "B.SSE"}]
    assert engine.active_limit_orders == {}

    trades: list[TradeData] = engine.get_all_trades()
    assert len(trades) == 1
    assert trades[0].vt_symbol == "A.SSE"
    assert trades[0].direction == Direction.SHORT
    assert trades[0].price == 10.5
    assert trades[0].datetime == dt2


def test_cross_order_missing_bar_does_not_block_other_symbol_matching() -> None:
    dt1: datetime = datetime(2024, 1, 2)
    dt2: datetime = datetime(2024, 1, 3)
    dt3: datetime = datetime(2024, 1, 4)
    engine: BacktestingEngine = new_engine(["A.SSE", "B.SSE"])
    add_history(
        engine,
        [
            make_bar("B.SSE", dt1, 20.0, 21.0, 19.0, 20.0),
            make_bar("B.SSE", dt2, 20.0, 21.0, 19.0, 20.5),
            make_bar("A.SSE", dt3, 10.2, 11.0, 9.8, 10.5),
            make_bar("B.SSE", dt3, 20.5, 21.0, 20.0, 20.8),
        ],
    )
    engine.add_strategy(MultiSymbolOrderStrategy, {}, pl.DataFrame())
    assert isinstance(engine.strategy, MultiSymbolOrderStrategy)

    engine.strategy.on_init()

    # dt1: only B.SSE has a bar; strategy submits active orders for both A.SSE and B.SSE.
    engine.new_bars(dt1)
    assert len(engine.active_limit_orders) == 2

    # dt2: A.SSE still has no bar, but B.SSE should still be matched without KeyError.
    engine.new_bars(dt2)
    trades_after_dt2: list[TradeData] = engine.get_all_trades()
    assert len(trades_after_dt2) == 1
    assert trades_after_dt2[0].vt_symbol == "B.SSE"
    assert trades_after_dt2[0].price == 20.0
    assert trades_after_dt2[0].datetime == dt2

    remaining_orders: list[OrderData] = list(engine.active_limit_orders.values())
    assert len(remaining_orders) == 1
    assert remaining_orders[0].vt_symbol == "A.SSE"
    assert remaining_orders[0].status == Status.SUBMITTING

    # dt3: A.SSE starts trading and its pending order now fills.
    engine.new_bars(dt3)
    trades_after_dt3: list[TradeData] = engine.get_all_trades()
    assert len(trades_after_dt3) == 2
    assert trades_after_dt3[1].vt_symbol == "A.SSE"
    assert trades_after_dt3[1].price == 10.2
    assert trades_after_dt3[1].datetime == dt3
    assert engine.active_limit_orders == {}


def test_cross_order_with_empty_bars_leaves_order_active() -> None:
    engine: BacktestingEngine = new_engine(["A.SSE"])
    engine.add_strategy(InitOrderStrategy, {}, pl.DataFrame())
    assert isinstance(engine.strategy, InitOrderStrategy)

    engine.strategy.on_init()
    engine.cross_order()

    orders: list[OrderData] = engine.get_all_orders()
    assert len(orders) == 1
    assert orders[0].status == Status.SUBMITTING
    assert orders[0].vt_orderid in engine.active_limit_orders
    assert engine.get_all_trades() == []
    assert engine.strategy.order_updates == []
