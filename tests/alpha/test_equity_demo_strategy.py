from datetime import datetime
from typing import cast

import polars as pl

from vnpy.alpha.strategy.backtesting import BacktestingEngine
from vnpy.alpha.strategy.strategies.equity_demo_strategy import EquityDemoStrategy
from vnpy.alpha.strategy.template import AlphaStrategy
from vnpy.trader.constant import Direction, Exchange, Interval, Offset
from vnpy.trader.object import BarData


class DummyEngine:
    def __init__(self, signal_df: pl.DataFrame, cash: float = 100_000.0) -> None:
        self.signal_df: pl.DataFrame = signal_df
        self.cash: float = cash
        self.orders: list[tuple[str, Direction, Offset, float, float]] = []

    def get_signal(self) -> pl.DataFrame:
        return self.signal_df

    def get_cash_available(self) -> float:
        return self.cash

    def write_log(self, msg: str, strategy: AlphaStrategy | None = None) -> None:
        pass

    def cancel_order(self, strategy: AlphaStrategy, vt_orderid: str) -> None:
        pass

    def send_order(
        self,
        strategy: AlphaStrategy,
        vt_symbol: str,
        direction: Direction,
        offset: Offset,
        price: float,
        volume: float,
    ) -> list[str]:
        self.orders.append((vt_symbol, direction, offset, price, volume))
        return [f"order_{len(self.orders)}"]


def make_bar(vt_symbol: str, close_price: float = 10.0) -> BarData:
    symbol, exchange = vt_symbol.split(".")
    return BarData(
        symbol=symbol,
        exchange=Exchange(exchange),
        datetime=datetime(2025, 1, 2),
        interval=Interval.DAILY,
        close_price=close_price,
        gateway_name="test",
    )


def make_strategy(
    signal_df: pl.DataFrame,
    vt_symbols: list[str],
    setting: dict[str, int | float],
    held_symbols: list[str],
    holding_days: dict[str, int] | None = None,
    cash: float = 100_000.0,
) -> tuple[EquityDemoStrategy, DummyEngine]:
    engine = DummyEngine(signal_df, cash=cash)
    strategy = EquityDemoStrategy(
        cast(BacktestingEngine, engine),
        "equity_demo",
        vt_symbols,
        setting,
    )
    strategy.on_init()

    for vt_symbol in held_symbols:
        strategy.pos_data[vt_symbol] = 100
        strategy.target_data[vt_symbol] = 100

    if holding_days:
        for vt_symbol, days in holding_days.items():
            strategy.holding_days[vt_symbol] = days

    return strategy, engine


def test_over_top_k_negative_buy_quantity_buys_nothing() -> None:
    symbols = ["A.SSE", "B.SSE", "C.SSE", "D.SSE", "E.SSE"]
    signal_df = pl.DataFrame({
        "vt_symbol": ["D.SSE", "E.SSE", "A.SSE", "B.SSE", "C.SSE"],
        "signal": [5.0, 4.0, 3.0, 2.0, 1.0],
    })
    strategy, engine = make_strategy(
        signal_df=signal_df,
        vt_symbols=symbols,
        setting={"top_k": 1, "n_drop": 1, "min_days": 1},
        held_symbols=["A.SSE", "B.SSE", "C.SSE"],
    )
    bars = {s: make_bar(s) for s in symbols}

    strategy.on_bars(bars)

    assert strategy.target_data["C.SSE"] == 0
    assert strategy.target_data["A.SSE"] == 100
    assert strategy.target_data["B.SSE"] == 100
    assert strategy.target_data["D.SSE"] == 0
    assert strategy.target_data["E.SSE"] == 0
    assert [(s, d) for s, d, _, _, _ in engine.orders] == [("C.SSE", Direction.SHORT)]


def test_over_top_k_with_no_sells_buys_nothing() -> None:
    symbols = ["A.SSE", "B.SSE", "C.SSE", "D.SSE", "E.SSE", "F.SSE"]
    signal_df = pl.DataFrame({
        "vt_symbol": ["D.SSE", "E.SSE", "F.SSE", "A.SSE", "B.SSE", "C.SSE"],
        "signal": [6.0, 5.0, 4.0, 3.0, 2.0, 1.0],
    })
    strategy, engine = make_strategy(
        signal_df=signal_df,
        vt_symbols=symbols,
        setting={"top_k": 1, "n_drop": 1, "min_days": 5},
        held_symbols=["A.SSE", "B.SSE", "C.SSE"],
    )
    bars = {s: make_bar(s) for s in symbols}

    strategy.on_bars(bars)

    assert engine.orders == []
    assert strategy.target_data["D.SSE"] == 0
    assert strategy.target_data["E.SSE"] == 0
    assert strategy.target_data["F.SSE"] == 0


def test_sell_blocked_by_min_days_does_not_buy_replacement() -> None:
    symbols = ["A.SSE", "B.SSE", "C.SSE", "D.SSE"]
    signal_df = pl.DataFrame({
        "vt_symbol": ["C.SSE", "D.SSE", "A.SSE", "B.SSE"],
        "signal": [4.0, 3.0, 2.0, 1.0],
    })
    strategy, engine = make_strategy(
        signal_df=signal_df,
        vt_symbols=symbols,
        setting={"top_k": 2, "n_drop": 1, "min_days": 3},
        held_symbols=["A.SSE", "B.SSE"],
        holding_days={"A.SSE": 3, "B.SSE": 0},
    )
    bars = {s: make_bar(s) for s in symbols}

    strategy.on_bars(bars)

    assert engine.orders == []
    assert strategy.target_data["B.SSE"] == 100
    assert strategy.target_data["C.SSE"] == 0


def test_sell_skipped_by_missing_bar_does_not_buy_replacement() -> None:
    symbols = ["A.SSE", "B.SSE", "C.SSE", "D.SSE"]
    signal_df = pl.DataFrame({
        "vt_symbol": ["C.SSE", "D.SSE", "A.SSE", "B.SSE"],
        "signal": [4.0, 3.0, 2.0, 1.0],
    })
    strategy, engine = make_strategy(
        signal_df=signal_df,
        vt_symbols=symbols,
        setting={"top_k": 2, "n_drop": 1, "min_days": 1},
        held_symbols=["A.SSE", "B.SSE"],
    )
    bars = {s: make_bar(s) for s in ["A.SSE", "C.SSE", "D.SSE"]}

    strategy.on_bars(bars)

    assert engine.orders == []
    assert strategy.target_data["B.SSE"] == 100
    assert strategy.target_data["C.SSE"] == 0


def test_partial_sells_count_only_actually_sold_positions() -> None:
    symbols = ["A.SSE", "B.SSE", "C.SSE", "D.SSE", "E.SSE"]
    signal_df = pl.DataFrame({
        "vt_symbol": ["D.SSE", "E.SSE", "A.SSE", "B.SSE", "C.SSE"],
        "signal": [5.0, 4.0, 3.0, 2.0, 1.0],
    })
    strategy, engine = make_strategy(
        signal_df=signal_df,
        vt_symbols=symbols,
        setting={"top_k": 3, "n_drop": 2, "min_days": 3},
        held_symbols=["A.SSE", "B.SSE", "C.SSE"],
        holding_days={"A.SSE": 3, "B.SSE": 3, "C.SSE": 1},
    )
    bars = {s: make_bar(s) for s in symbols}

    strategy.on_bars(bars)

    assert strategy.target_data["B.SSE"] == 0
    assert strategy.target_data["C.SSE"] == 100
    assert strategy.target_data["D.SSE"] > 0
    assert strategy.target_data["E.SSE"] == 0
    assert [(s, d) for s, d, _, _, _ in engine.orders] == [
        ("B.SSE", Direction.SHORT),
        ("D.SSE", Direction.LONG),
    ]


def test_normal_rebalance_sells_and_buys_expected_slots() -> None:
    symbols = ["A.SSE", "B.SSE", "C.SSE", "D.SSE"]
    signal_df = pl.DataFrame({
        "vt_symbol": ["C.SSE", "D.SSE", "A.SSE", "B.SSE"],
        "signal": [4.0, 3.0, 2.0, 1.0],
    })
    strategy, engine = make_strategy(
        signal_df=signal_df,
        vt_symbols=symbols,
        setting={"top_k": 2, "n_drop": 1, "min_days": 1},
        held_symbols=["A.SSE", "B.SSE"],
    )
    bars = {s: make_bar(s) for s in symbols}

    strategy.on_bars(bars)

    assert strategy.target_data["A.SSE"] == 100
    assert strategy.target_data["B.SSE"] == 0
    assert strategy.target_data["C.SSE"] == 9600.0
    assert strategy.target_data["D.SSE"] == 0
    assert [(s, d) for s, d, _, _, _ in engine.orders] == [
        ("B.SSE", Direction.SHORT),
        ("C.SSE", Direction.LONG),
    ]


def test_empty_portfolio_buys_up_to_top_k() -> None:
    symbols = ["A.SSE", "B.SSE", "C.SSE"]
    signal_df = pl.DataFrame({
        "vt_symbol": ["A.SSE", "B.SSE", "C.SSE"],
        "signal": [3.0, 2.0, 1.0],
    })
    strategy, engine = make_strategy(
        signal_df=signal_df,
        vt_symbols=symbols,
        setting={"top_k": 2, "n_drop": 1, "min_days": 1},
        held_symbols=[],
    )
    bars = {s: make_bar(s) for s in symbols}

    strategy.on_bars(bars)

    assert strategy.target_data["A.SSE"] > 0
    assert strategy.target_data["B.SSE"] > 0
    assert strategy.target_data["C.SSE"] == 0
    assert [(s, d) for s, d, _, _, _ in engine.orders] == [
        ("A.SSE", Direction.LONG),
        ("B.SSE", Direction.LONG),
    ]
