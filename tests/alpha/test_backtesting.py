from datetime import datetime
from typing import cast

import polars as pl
import pytest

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
        engine.priceticks[vt_symbol] = 1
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
    direction: Direction = Direction.LONG
    order_price: float = 105.0
    order_volume: float = 1.0

    def on_init(self) -> None:
        vt_symbol: str = self.vt_symbols[0]
        if self.direction == Direction.LONG:
            self.buy(vt_symbol, self.order_price, self.order_volume)
        else:
            self.short(vt_symbol, self.order_price, self.order_volume)

    def on_bars(self, bars: dict[str, BarData]) -> None:
        return

    def on_trade(self, trade: TradeData) -> None:
        return


class FirstBarOrderStrategy(AlphaStrategy):
    direction: Direction = Direction.LONG
    order_price: float = 105.0
    order_volume: float = 1.0

    def on_init(self) -> None:
        self.sent: bool = False

    def on_bars(self, bars: dict[str, BarData]) -> None:
        vt_symbol: str = self.vt_symbols[0]
        if self.sent or vt_symbol not in bars:
            return
        if self.direction == Direction.LONG:
            self.buy(vt_symbol, self.order_price, self.order_volume)
        else:
            self.short(vt_symbol, self.order_price, self.order_volume)
        self.sent = True

    def on_trade(self, trade: TradeData) -> None:
        return


@pytest.mark.parametrize(
    ("direction", "order_price", "expected_price"),
    [
        (Direction.LONG, 105.0, 100.0),
        (Direction.SHORT, 95.0, 100.0),
    ],
)
def test_cross_order_fills_on_first_bar_when_pre_close_is_zero(
    direction: Direction,
    order_price: float,
    expected_price: float,
) -> None:
    vt_symbol: str = "rb2410.SHFE"
    dt: datetime = datetime(2024, 1, 2, 9, 0)
    engine: BacktestingEngine = new_engine([vt_symbol])
    add_history(engine, [make_bar(vt_symbol, dt, 100, 101, 99, 100)])

    engine.add_strategy(
        InitOrderStrategy,
        {"direction": direction, "order_price": order_price, "order_volume": 1.0},
        pl.DataFrame(),
    )
    engine.run_backtesting()

    orders: list[OrderData] = engine.get_all_orders()
    trades: list[TradeData] = engine.get_all_trades()

    assert len(orders) == 1
    assert orders[0].status == Status.ALLTRADED
    assert orders[0].traded == 1.0
    assert len(trades) == 1
    assert trades[0].direction == direction
    assert trades[0].price == expected_price
    assert trades[0].datetime == dt


@pytest.mark.parametrize("pre_close", [0.0, -10.0])
@pytest.mark.parametrize(
    ("direction", "order_price"),
    [
        (Direction.LONG, 105.0),
        (Direction.SHORT, 95.0),
    ],
)
def test_cross_order_does_not_apply_price_limits_when_pre_close_non_positive(
    pre_close: float,
    direction: Direction,
    order_price: float,
) -> None:
    vt_symbol: str = "rb2410.SHFE"
    dt: datetime = datetime(2024, 1, 2, 9, 0)
    engine: BacktestingEngine = new_engine([vt_symbol])
    engine.pre_closes[vt_symbol] = pre_close
    add_history(engine, [make_bar(vt_symbol, dt, 100, 101, 99, 100)])

    engine.add_strategy(
        InitOrderStrategy,
        {"direction": direction, "order_price": order_price, "order_volume": 1.0},
        pl.DataFrame(),
    )
    engine.run_backtesting()

    trades: list[TradeData] = engine.get_all_trades()
    assert len(trades) == 1
    assert trades[0].direction == direction
    assert trades[0].price == 100.0


def test_cross_order_fills_long_order_after_zero_close_bar() -> None:
    vt_symbol: str = "rb2410.SHFE"
    first_dt: datetime = datetime(2024, 1, 2, 9, 0)
    second_dt: datetime = datetime(2024, 1, 2, 9, 1)
    engine: BacktestingEngine = new_engine([vt_symbol])
    add_history(
        engine,
        [
            make_bar(vt_symbol, first_dt, 0, 0, 0, 0),
            make_bar(vt_symbol, second_dt, 100, 101, 99, 100),
        ],
    )

    engine.add_strategy(
        FirstBarOrderStrategy,
        {"direction": Direction.LONG, "order_price": 105.0, "order_volume": 1.0},
        pl.DataFrame(),
    )
    engine.run_backtesting()

    trades: list[TradeData] = engine.get_all_trades()
    assert len(trades) == 1
    assert trades[0].direction == Direction.LONG
    assert trades[0].datetime == second_dt
    assert trades[0].price == 100.0


def test_cross_order_rejects_long_on_full_limit_up_and_fills_below_limit_up() -> None:
    vt_symbol: str = "rb2410.SHFE"
    first_dt: datetime = datetime(2024, 1, 2, 9, 0)
    second_dt: datetime = datetime(2024, 1, 2, 9, 1)

    # Full-day limit-up (pre_close=100 -> limit_up=110, bar.low_price=110): reject long
    blocked_engine: BacktestingEngine = new_engine([vt_symbol])
    add_history(
        blocked_engine,
        [
            make_bar(vt_symbol, first_dt, 100, 101, 99, 100),
            make_bar(vt_symbol, second_dt, 110, 110, 110, 110),
        ],
    )
    blocked_engine.add_strategy(
        FirstBarOrderStrategy,
        {"direction": Direction.LONG, "order_price": 115.0, "order_volume": 1.0},
        pl.DataFrame(),
    )
    blocked_engine.run_backtesting()

    assert blocked_engine.get_all_trades() == []
    blocked_orders: list[OrderData] = blocked_engine.get_all_orders()
    assert len(blocked_orders) == 1
    assert blocked_orders[0].status == Status.NOTTRADED

    # Bar low below limit_up (109 < 110): fill long
    filled_engine: BacktestingEngine = new_engine([vt_symbol])
    add_history(
        filled_engine,
        [
            make_bar(vt_symbol, first_dt, 100, 101, 99, 100),
            make_bar(vt_symbol, second_dt, 110, 110, 109, 110),
        ],
    )
    filled_engine.add_strategy(
        FirstBarOrderStrategy,
        {"direction": Direction.LONG, "order_price": 115.0, "order_volume": 1.0},
        pl.DataFrame(),
    )
    filled_engine.run_backtesting()

    filled_trades: list[TradeData] = filled_engine.get_all_trades()
    assert len(filled_trades) == 1
    assert filled_trades[0].direction == Direction.LONG
    assert filled_trades[0].price == 110.0


def test_cross_order_rejects_short_on_full_limit_down_and_fills_above_limit_down() -> None:
    vt_symbol: str = "rb2410.SHFE"
    first_dt: datetime = datetime(2024, 1, 2, 9, 0)
    second_dt: datetime = datetime(2024, 1, 2, 9, 1)

    # Full-day limit-down (pre_close=100 -> limit_down=90, bar.high_price=90): reject short
    blocked_engine: BacktestingEngine = new_engine([vt_symbol])
    add_history(
        blocked_engine,
        [
            make_bar(vt_symbol, first_dt, 100, 101, 99, 100),
            make_bar(vt_symbol, second_dt, 90, 90, 90, 90),
        ],
    )
    blocked_engine.add_strategy(
        FirstBarOrderStrategy,
        {"direction": Direction.SHORT, "order_price": 85.0, "order_volume": 1.0},
        pl.DataFrame(),
    )
    blocked_engine.run_backtesting()

    assert blocked_engine.get_all_trades() == []
    blocked_orders: list[OrderData] = blocked_engine.get_all_orders()
    assert len(blocked_orders) == 1
    assert blocked_orders[0].status == Status.NOTTRADED

    # Bar high above limit_down (91 > 90): fill short
    filled_engine: BacktestingEngine = new_engine([vt_symbol])
    add_history(
        filled_engine,
        [
            make_bar(vt_symbol, first_dt, 100, 101, 99, 100),
            make_bar(vt_symbol, second_dt, 90, 91, 90, 90),
        ],
    )
    filled_engine.add_strategy(
        FirstBarOrderStrategy,
        {"direction": Direction.SHORT, "order_price": 85.0, "order_volume": 1.0},
        pl.DataFrame(),
    )
    filled_engine.run_backtesting()

    filled_trades: list[TradeData] = filled_engine.get_all_trades()
    assert len(filled_trades) == 1
    assert filled_trades[0].direction == Direction.SHORT
    assert filled_trades[0].price == 90.0
