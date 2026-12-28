import math
from datetime import date, datetime
from typing import cast

import plotly.graph_objects as go  # type: ignore[import-untyped]
import polars as pl
import pytest

from vnpy.alpha.lab import AlphaLab
from vnpy.alpha.strategy.backtesting import BacktestingEngine
from vnpy.trader.constant import Exchange, Interval
from vnpy.trader.object import BarData
from vnpy.trader.utility import extract_vt_symbol


class StubBenchmarkLab:
    def __init__(self, benchmark_bars: list[BarData]) -> None:
        self.benchmark_bars: list[BarData] = benchmark_bars

    def load_bar_data(
        self,
        vt_symbol: str,
        interval: Interval,
        start: datetime,
        end: datetime,
    ) -> list[BarData]:
        return self.benchmark_bars


def make_bar(vt_symbol: str, dt: datetime, close_price: float) -> BarData:
    symbol: str
    exchange: Exchange
    symbol, exchange = extract_vt_symbol(vt_symbol)
    return BarData(
        gateway_name="BACKTESTING",
        symbol=symbol,
        exchange=exchange,
        datetime=dt,
        open_price=close_price,
        high_price=close_price,
        low_price=close_price,
        close_price=close_price,
    )


def make_engine(
    dates: list[date],
    benchmark_bars: list[BarData],
    interval: Interval = Interval.DAILY,
    total_pnls: list[float] | None = None,
    commissions: list[float] | None = None,
) -> BacktestingEngine:
    count: int = len(dates)
    if total_pnls is None:
        total_pnls = [0.0] * count
    if commissions is None:
        commissions = [0.0] * count
    net_pnls: list[float] = [
        pnl - fee for pnl, fee in zip(total_pnls, commissions, strict=True)
    ]

    engine: BacktestingEngine = BacktestingEngine(
        cast(AlphaLab, StubBenchmarkLab(benchmark_bars))
    )
    engine.capital = 100.0
    engine.annual_days = 240
    engine.interval = interval
    engine.start = datetime(dates[0].year, dates[0].month, dates[0].day)
    engine.end = datetime(dates[-1].year, dates[-1].month, dates[-1].day)
    engine.daily_df = pl.DataFrame(
        {
            "date": dates,
            "trade_count": [1] * count,
            "turnover": [50.0] * count,
            "commission": commissions,
            "trading_pnl": total_pnls,
            "holding_pnl": [0.0] * count,
            "total_pnl": total_pnls,
            "net_pnl": net_pnls,
        }
    )
    engine.calculate_statistics()
    return engine


def capture_figure(
    engine: BacktestingEngine,
    benchmark_symbol: str,
    monkeypatch: pytest.MonkeyPatch,
) -> list[go.Figure]:
    captured: list[go.Figure] = []

    def fake_show(fig: go.Figure, *args: object, **kwargs: object) -> None:
        captured.append(fig)

    monkeypatch.setattr(go.Figure, "show", fake_show)
    engine.show_performance(benchmark_symbol)
    return captured


def extract_traces(fig: go.Figure) -> dict[str, list[float | None]]:
    return {
        trace.name: [
            None if isinstance(v, float) and math.isnan(v) else v for v in trace.y
        ]
        for trace in fig.data
    }


def test_show_performance_fewer_benchmark_dates_forward_fills(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    benchmark_symbol: str = "000300.SSE"
    dates: list[date] = [
        date(2024, 1, 2),
        date(2024, 1, 3),
        date(2024, 1, 4),
        date(2024, 1, 5),
    ]
    # Benchmark is missing 2024-01-03.
    benchmark_bars: list[BarData] = [
        make_bar(benchmark_symbol, datetime(2024, 1, 2), 100.0),
        make_bar(benchmark_symbol, datetime(2024, 1, 4), 110.0),
        make_bar(benchmark_symbol, datetime(2024, 1, 5), 121.0),
    ]
    engine: BacktestingEngine = make_engine(
        dates,
        benchmark_bars,
        interval=Interval.DAILY,
        total_pnls=[0.0, 10.0, 0.0, 11.0],
    )

    figures: list[go.Figure] = capture_figure(engine, benchmark_symbol, monkeypatch)
    assert len(figures) == 1

    traces: dict[str, list[float | None]] = extract_traces(figures[0])
    assert traces["Benchmark"] == pytest.approx([0.0, 0.0, 0.10, 0.20])
    assert traces["Strategy"] == pytest.approx([0.0, 0.10, 0.10, 0.20])
    assert traces["Alpha"] == pytest.approx([0.0, 0.10, 0.0, 0.0])
    for trace in figures[0].data:
        assert list(trace.x) == dates


def test_show_performance_intraday_minute_uses_last_close_per_day(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    benchmark_symbol: str = "000300.SSE"
    dates: list[date] = [
        date(2024, 1, 2),
        date(2024, 1, 3),
        date(2024, 1, 4),
    ]
    # Multiple intraday minute bars per day, intentionally out of order within a day.
    benchmark_bars: list[BarData] = [
        make_bar(benchmark_symbol, datetime(2024, 1, 2, 15, 0), 100.0),
        make_bar(benchmark_symbol, datetime(2024, 1, 2, 9, 30), 98.0),
        make_bar(benchmark_symbol, datetime(2024, 1, 2, 11, 30), 99.0),
        make_bar(benchmark_symbol, datetime(2024, 1, 3, 9, 30), 101.0),
        make_bar(benchmark_symbol, datetime(2024, 1, 3, 15, 0), 105.0),
        make_bar(benchmark_symbol, datetime(2024, 1, 4, 10, 0), 106.0),
        make_bar(benchmark_symbol, datetime(2024, 1, 4, 15, 0), 110.25),
    ]
    engine: BacktestingEngine = make_engine(
        dates,
        benchmark_bars,
        interval=Interval.MINUTE,
        total_pnls=[0.0, 10.0, 0.0],
    )

    figures: list[go.Figure] = capture_figure(engine, benchmark_symbol, monkeypatch)
    assert len(figures) == 1

    traces: dict[str, list[float | None]] = extract_traces(figures[0])
    assert traces["Benchmark"] == pytest.approx([0.0, 0.05, 0.10])
    assert traces["Alpha"] == pytest.approx([0.0, 0.05, 0.0])
    for trace in figures[0].data:
        assert list(trace.x) == dates


def test_show_performance_aligns_by_date_not_position(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    benchmark_symbol: str = "000300.SSE"
    dates: list[date] = [
        date(2024, 1, 2),
        date(2024, 1, 3),
        date(2024, 1, 4),
    ]
    # Same length (3 bars) as daily_df, but shifted by one day: Jan 1, Jan 2, Jan 3.
    # Positional assignment would misalign all three dates; date join aligns Jan 2 and Jan 3
    # and forward-fills Jan 4.
    benchmark_bars: list[BarData] = [
        make_bar(benchmark_symbol, datetime(2024, 1, 1), 90.0),
        make_bar(benchmark_symbol, datetime(2024, 1, 2), 100.0),
        make_bar(benchmark_symbol, datetime(2024, 1, 3), 110.0),
    ]
    engine: BacktestingEngine = make_engine(dates, benchmark_bars)

    figures: list[go.Figure] = capture_figure(engine, benchmark_symbol, monkeypatch)
    assert len(figures) == 1

    traces: dict[str, list[float | None]] = extract_traces(figures[0])
    assert traces["Benchmark"] == pytest.approx([0.0, 0.10, 0.10])


def test_show_performance_handles_missing_leading_benchmark_date(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    benchmark_symbol: str = "000300.SSE"
    dates: list[date] = [
        date(2024, 1, 2),
        date(2024, 1, 3),
        date(2024, 1, 4),
    ]
    # Benchmark starts on the second backtest day.
    benchmark_bars: list[BarData] = [
        make_bar(benchmark_symbol, datetime(2024, 1, 3), 100.0),
        make_bar(benchmark_symbol, datetime(2024, 1, 4), 110.0),
    ]
    engine: BacktestingEngine = make_engine(dates, benchmark_bars)

    figures: list[go.Figure] = capture_figure(engine, benchmark_symbol, monkeypatch)
    assert len(figures) == 1

    traces: dict[str, list[float | None]] = extract_traces(figures[0])
    assert traces["Benchmark"][0] is None
    assert traces["Benchmark"][1:] == pytest.approx([0.0, 0.10])


def test_show_performance_empty_benchmark_bars_returns_cleanly(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    benchmark_symbol: str = "000300.SSE"
    dates: list[date] = [date(2024, 1, 2), date(2024, 1, 3)]
    engine: BacktestingEngine = make_engine(dates, benchmark_bars=[])

    figures: list[go.Figure] = capture_figure(engine, benchmark_symbol, monkeypatch)
    assert figures == []
