from datetime import datetime
from typing import cast

import polars as pl
import pytest

from vnpy.alpha.lab import AlphaLab
from vnpy.alpha.strategy.backtesting import BacktestingEngine
from vnpy.alpha.strategy.strategies.equity_demo_strategy import EquityDemoStrategy
from vnpy.trader.constant import Direction, Interval, Offset
from vnpy.trader.object import BarData
from vnpy.trader.utility import extract_vt_symbol


class StubEngine:
    """Minimal strategy engine stub for unit-testing EquityDemoStrategy."""

    def __init__(self, signal_df: pl.DataFrame, cash: float = 100_000.0) -> None:
        self.signal_df: pl.DataFrame = signal_df
        self.cash: float = cash
        self.orders: list[tuple[str, Direction, Offset, float, float]] = []
        self.logs: list[str] = []

    def get_signal(self) -> pl.DataFrame:
        return self.signal_df

    def get_cash_available(self) -> float:
        return self.cash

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
        return [f"ORDER.{len(self.orders)}"]

    def cancel_order(self, strategy: EquityDemoStrategy, vt_orderid: str) -> None:
        return

    def write_log(self, msg: str, strategy: EquityDemoStrategy | None = None) -> None:
        self.logs.append(msg)


def make_bar(
    vt_symbol: str,
    close_price: float,
    dt: datetime = datetime(2025, 1, 2),
) -> BarData:
    symbol, exchange = extract_vt_symbol(vt_symbol)
    return BarData(
        symbol=symbol,
        exchange=exchange,
        datetime=dt,
        interval=Interval.DAILY,
        open_price=close_price,
        high_price=close_price,
        low_price=close_price,
        close_price=close_price,
        volume=10_000,
        turnover=max(close_price, 0.0) * 10_000,
        gateway_name="TEST",
    )


def make_strategy(
    signal_df: pl.DataFrame,
    vt_symbols: list[str],
    cash: float = 100_000.0,
    setting: dict | None = None,
) -> tuple[EquityDemoStrategy, StubEngine]:
    engine = StubEngine(signal_df=signal_df, cash=cash)
    strategy = EquityDemoStrategy(
        cast(BacktestingEngine, engine),
        "EquityDemoStrategy",
        vt_symbols,
        setting or {},
    )
    strategy.on_init()
    return strategy, engine


@pytest.mark.parametrize(
    "empty_signal",
    [
        pl.DataFrame(),
        pl.DataFrame(schema={"vt_symbol": pl.String, "signal": pl.Float64}),
    ],
)
def test_empty_signal_returns_early_without_crashing_or_selling(
    empty_signal: pl.DataFrame,
) -> None:
    strategy, engine = make_strategy(
        signal_df=empty_signal,
        vt_symbols=["600000.SSE"],
        cash=50_000.0,
        setting={"top_k": 1, "n_drop": 1, "min_days": 1},
    )
    strategy.pos_data["600000.SSE"] = 200.0
    strategy.target_data["600000.SSE"] = 200.0
    strategy.holding_days["600000.SSE"] = 5

    strategy.on_bars({"600000.SSE": make_bar("600000.SSE", 10.0)})

    assert engine.orders == []
    assert strategy.get_target("600000.SSE") == 200.0
    assert strategy.holding_days["600000.SSE"] == 5


def test_missing_bar_for_top_signal_symbol_skips_and_selects_next_buyable() -> None:
    signal_df = pl.DataFrame({
        "vt_symbol": ["600000.SSE", "600001.SSE", "600002.SSE"],
        "signal": [0.9, 0.8, 0.7],
    })
    strategy, engine = make_strategy(
        signal_df=signal_df,
        vt_symbols=["600000.SSE", "600001.SSE", "600002.SSE"],
        cash=10_000.0,
        setting={"top_k": 1, "n_drop": 1, "cash_ratio": 1.0, "min_volume": 100},
    )

    bars = {
        "600001.SSE": make_bar("600001.SSE", 20.0),
        "600002.SSE": make_bar("600002.SSE", 20.0),
    }
    strategy.on_bars(bars)

    # Top symbol 600000.SSE has no bar, so 600001.SSE is selected and receives full cash budget
    assert strategy.get_target("600000.SSE") == 0.0
    assert strategy.get_target("600001.SSE") == 500.0
    assert strategy.get_target("600002.SSE") == 0.0
    assert len(engine.orders) == 1
    assert engine.orders[0][0] == "600001.SSE"
    assert engine.orders[0][1] == Direction.LONG
    assert engine.orders[0][4] == 500.0


def test_all_buyable_symbols_missing_bars_places_no_orders() -> None:
    signal_df = pl.DataFrame({
        "vt_symbol": ["600000.SSE", "600001.SSE"],
        "signal": [0.9, 0.8],
    })
    strategy, engine = make_strategy(
        signal_df=signal_df,
        vt_symbols=["600000.SSE", "600001.SSE"],
        cash=50_000.0,
        setting={"top_k": 2, "n_drop": 1},
    )

    strategy.on_bars({})

    assert engine.orders == []
    assert strategy.get_target("600000.SSE") == 0.0
    assert strategy.get_target("600001.SSE") == 0.0


def test_buy_loop_skips_non_positive_close_price() -> None:
    signal_df = pl.DataFrame({
        "vt_symbol": ["600000.SSE", "600001.SSE", "600002.SSE"],
        "signal": [0.9, 0.8, 0.7],
    })
    strategy, engine = make_strategy(
        signal_df=signal_df,
        vt_symbols=["600000.SSE", "600001.SSE", "600002.SSE"],
        cash=30_000.0,
        setting={"top_k": 3, "n_drop": 1, "cash_ratio": 1.0, "min_volume": 100},
    )

    bars = {
        "600000.SSE": make_bar("600000.SSE", 0.0),
        "600001.SSE": make_bar("600001.SSE", -5.0),
        "600002.SSE": make_bar("600002.SSE", 10.0),
    }
    strategy.on_bars(bars)

    assert strategy.get_target("600000.SSE") == 0.0
    assert strategy.get_target("600001.SSE") == 0.0
    assert strategy.get_target("600002.SSE") == 1000.0
    assert len(engine.orders) == 1
    assert engine.orders[0][0] == "600002.SSE"


def test_buy_volume_floors_to_min_volume_without_exceeding_cash() -> None:
    signal_df = pl.DataFrame({
        "vt_symbol": ["600000.SSE"],
        "signal": [0.9],
    })
    strategy, engine = make_strategy(
        signal_df=signal_df,
        vt_symbols=["600000.SSE"],
        cash=10_000.0,
        setting={"top_k": 1, "n_drop": 1, "cash_ratio": 1.0, "min_volume": 100},
    )

    # 10_000 / 60 = 166.67 -> round_to would buy 200 shares (12_000 > 10_000); floor_to buys 100 (6_000)
    strategy.on_bars({"600000.SSE": make_bar("600000.SSE", 60.0)})

    assert strategy.get_target("600000.SSE") == 100.0
    assert strategy.get_target("600000.SSE") * 60.0 <= 10_000.0
    assert len(engine.orders) == 1
    assert engine.orders[0][4] == 100.0


def test_buy_volume_floors_to_zero_when_cash_below_one_lot() -> None:
    signal_df = pl.DataFrame({
        "vt_symbol": ["600000.SSE"],
        "signal": [0.9],
    })
    strategy, engine = make_strategy(
        signal_df=signal_df,
        vt_symbols=["600000.SSE"],
        cash=5_900.0,
        setting={"top_k": 1, "n_drop": 1, "cash_ratio": 1.0, "min_volume": 100},
    )

    # 5_900 / 60 = 98.33 -> round_to would buy 100 shares (6_000 > 5_900); floor_to gives 0
    strategy.on_bars({"600000.SSE": make_bar("600000.SSE", 60.0)})

    assert strategy.get_target("600000.SSE") == 0.0
    assert engine.orders == []


def test_non_positive_cash_does_not_produce_negative_buy_volume() -> None:
    signal_df = pl.DataFrame({
        "vt_symbol": ["600000.SSE"],
        "signal": [0.9],
    })
    strategy, engine = make_strategy(
        signal_df=signal_df,
        vt_symbols=["600000.SSE"],
        cash=-500.0,
        setting={"top_k": 1, "n_drop": 1, "cash_ratio": 1.0, "min_volume": 100},
    )

    strategy.on_bars({"600000.SSE": make_bar("600000.SSE", 10.0)})

    assert strategy.get_target("600000.SSE") == 0.0
    assert engine.orders == []


def test_backtesting_engine_handles_missing_bar_and_floors_lot_size() -> None:
    vt_symbols = ["600000.SSE", "600001.SSE"]
    engine = BacktestingEngine(cast(AlphaLab, object()))
    engine.vt_symbols = list(vt_symbols)
    engine.capital = 10_000.0
    engine.cash = 10_000.0
    for vt_symbol in vt_symbols:
        engine.long_rates[vt_symbol] = 0.0
        engine.short_rates[vt_symbol] = 0.0
        engine.sizes[vt_symbol] = 1.0
        engine.priceticks[vt_symbol] = 0.01

    dt1 = datetime(2025, 1, 2)
    dt2 = datetime(2025, 1, 3)
    signal_df = pl.DataFrame({
        "datetime": [dt1, dt1, dt2, dt2],
        "vt_symbol": ["600000.SSE", "600001.SSE", "600000.SSE", "600001.SSE"],
        "signal": [0.9, 0.8, 0.9, 0.8],
    })

    # On dt1, top signal 600000.SSE has no bar; 600001.SSE trades at 60.0
    bar_day1 = make_bar("600001.SSE", 60.0, dt=dt1)
    bar_day2 = make_bar("600001.SSE", 60.0, dt=dt2)
    for bar in (bar_day1, bar_day2):
        engine.dts.add(bar.datetime)
        engine.history_data[(bar.datetime, bar.vt_symbol)] = bar

    engine.add_strategy(
        EquityDemoStrategy,
        {"top_k": 1, "n_drop": 1, "cash_ratio": 1.0, "min_volume": 100},
        signal_df,
    )
    engine.run_backtesting()

    trades = engine.get_all_trades()
    assert len(trades) == 1
    assert trades[0].vt_symbol == "600001.SSE"
    assert trades[0].volume == 100.0
    assert engine.cash == pytest.approx(4_000.0)
