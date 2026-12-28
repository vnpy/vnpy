from datetime import datetime
from typing import cast

import polars as pl
import pytest

from vnpy.alpha.strategy.backtesting import BacktestingEngine
from vnpy.alpha.strategy.strategies.equity_demo_strategy import EquityDemoStrategy
from vnpy.trader.constant import Direction, Offset
from vnpy.trader.object import BarData
from vnpy.trader.utility import extract_vt_symbol


class StubStrategyEngine:
    def __init__(self, signal_df: pl.DataFrame, cash: float = 100_000.0) -> None:
        self._signal_df: pl.DataFrame = signal_df
        self._cash: float = cash
        self.orders: list[tuple[str, Direction, Offset, float, float]] = []

    def get_signal(self) -> pl.DataFrame:
        return self._signal_df

    def get_cash_available(self) -> float:
        return self._cash

    def send_order(
        self,
        strategy: EquityDemoStrategy,
        vt_symbol: str,
        direction: Direction,
        offset: Offset,
        price: float,
        volume: float,
    ) -> list[str]:
        self.orders.append((vt_symbol, direction, offset, price, volume))
        return [f"order.{len(self.orders)}"]

    def cancel_order(self, strategy: EquityDemoStrategy, vt_orderid: str) -> None:
        return

    def write_log(self, msg: str, strategy: EquityDemoStrategy) -> None:
        return


def make_bars(vt_symbols: list[str], close_price: float = 10.0) -> dict[str, BarData]:
    dt: datetime = datetime(2025, 1, 2)
    bars: dict[str, BarData] = {}
    for vt_symbol in vt_symbols:
        symbol, exchange = extract_vt_symbol(vt_symbol)
        bars[vt_symbol] = BarData(
            gateway_name="BACKTESTING",
            symbol=symbol,
            exchange=exchange,
            datetime=dt,
            close_price=close_price,
        )
    return bars


def make_strategy(
    signal_df: pl.DataFrame,
    positions: dict[str, float],
    setting: dict[str, int | float],
    cash: float = 100_000.0,
) -> tuple[EquityDemoStrategy, StubStrategyEngine]:
    engine: StubStrategyEngine = StubStrategyEngine(signal_df, cash=cash)
    vt_symbols: list[str] = list(
        dict.fromkeys([*signal_df["vt_symbol"].to_list(), *positions.keys()])
    )
    strategy: EquityDemoStrategy = EquityDemoStrategy(
        cast(BacktestingEngine, engine),
        "equity_demo",
        vt_symbols,
        setting,
    )
    strategy.on_init()

    for vt_symbol, volume in positions.items():
        strategy.pos_data[vt_symbol] = volume
        strategy.target_data[vt_symbol] = volume
        strategy.holding_days[vt_symbol] = 5

    return strategy, engine


@pytest.mark.parametrize("n_drop", [0, -1])
def test_non_positive_n_drop_skips_drop_selling(n_drop: int) -> None:
    signal_df: pl.DataFrame = pl.DataFrame({
        "vt_symbol": ["000001.SZSE", "000002.SZSE", "000003.SZSE"],
        "signal": [0.9, 0.5, 0.1],
    })
    strategy, engine = make_strategy(
        signal_df=signal_df,
        positions={"000001.SZSE": 1000.0, "000002.SZSE": 1000.0},
        setting={"top_k": 2, "n_drop": n_drop, "min_days": 1},
    )

    strategy.on_bars(make_bars(["000001.SZSE", "000002.SZSE", "000003.SZSE"]))

    assert strategy.get_target("000001.SZSE") == 1000.0
    assert strategy.get_target("000002.SZSE") == 1000.0
    assert strategy.get_target("000003.SZSE") == 0.0
    assert engine.orders == []


def test_n_drop_zero_still_sells_removed_components() -> None:
    signal_df: pl.DataFrame = pl.DataFrame({
        "vt_symbol": ["000001.SZSE", "000003.SZSE"],
        "signal": [0.9, 0.5],
    })
    strategy, engine = make_strategy(
        signal_df=signal_df,
        positions={"000001.SZSE": 1000.0, "000002.SZSE": 1000.0},
        setting={"top_k": 2, "n_drop": 0, "min_days": 1},
    )

    strategy.on_bars(make_bars(["000001.SZSE", "000002.SZSE", "000003.SZSE"]))

    assert strategy.get_target("000001.SZSE") == 1000.0
    assert strategy.get_target("000002.SZSE") == 0.0
    assert strategy.get_target("000003.SZSE") > 0.0

    order_sides: dict[str, tuple[Direction, Offset]] = {
        vt_symbol: (direction, offset)
        for vt_symbol, direction, offset, _, _ in engine.orders
    }
    assert order_sides == {
        "000002.SZSE": (Direction.SHORT, Offset.CLOSE),
        "000003.SZSE": (Direction.LONG, Offset.OPEN),
    }


def test_positive_n_drop_sells_lowest_signal_position() -> None:
    signal_df: pl.DataFrame = pl.DataFrame({
        "vt_symbol": ["000001.SZSE", "000002.SZSE", "000003.SZSE"],
        "signal": [0.9, 0.5, 0.1],
    })
    strategy, engine = make_strategy(
        signal_df=signal_df,
        positions={"000001.SZSE": 1000.0, "000003.SZSE": 1000.0},
        setting={"top_k": 2, "n_drop": 1, "min_days": 1},
    )

    strategy.on_bars(make_bars(["000001.SZSE", "000002.SZSE", "000003.SZSE"]))

    assert strategy.get_target("000001.SZSE") == 1000.0
    assert strategy.get_target("000003.SZSE") == 0.0
    assert strategy.get_target("000002.SZSE") > 0.0

    order_sides: dict[str, tuple[Direction, Offset]] = {
        vt_symbol: (direction, offset)
        for vt_symbol, direction, offset, _, _ in engine.orders
    }
    assert order_sides == {
        "000003.SZSE": (Direction.SHORT, Offset.CLOSE),
        "000002.SZSE": (Direction.LONG, Offset.OPEN),
    }
