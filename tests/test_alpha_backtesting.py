import math
from datetime import date, datetime
from typing import cast

import plotly.graph_objects as go
import polars as pl
import pytest

from vnpy.alpha.lab import AlphaLab
from vnpy.alpha.strategy.backtesting import BacktestingEngine
from vnpy.alpha.strategy.template import AlphaStrategy
from vnpy.trader.constant import Direction, Exchange, Interval, Offset, Status
from vnpy.trader.object import BarData, OrderData, TradeData
from vnpy.trader.utility import extract_vt_symbol, round_to


class RecordingStrategy(AlphaStrategy):
    target_volume: float = 1
    price_add: float = 0

    def on_init(self) -> None:
        self.sent: bool = False
        self.trade_counts: list[int] = []
        self.seen_symbols: list[set[str]] = []
        self.cached_ohlc: list[tuple[float, float, float, float]] = []

    def on_bars(self, bars: dict[str, BarData]) -> None:
        self.trade_counts.append(len(self.strategy_engine.trades))
        self.seen_symbols.append(set(bars))
        vt_symbol: str = self.vt_symbols[0]
        cached: BarData = self.strategy_engine.bars[vt_symbol]
        self.cached_ohlc.append(
            (cached.open_price, cached.high_price, cached.low_price, cached.close_price)
        )
        if self.sent or vt_symbol not in bars:
            return
        self.set_target(vt_symbol, self.target_volume)
        self.execute_trading(bars, self.price_add)
        self.sent = True

    def on_trade(self, trade: TradeData) -> None:
        return


def new_engine(vt_symbols: list[str], capital: float) -> BacktestingEngine:
    engine: BacktestingEngine = BacktestingEngine(cast(AlphaLab, object()))
    engine.vt_symbols = list(vt_symbols)
    engine.capital = capital
    engine.cash = capital
    vt_symbol: str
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
    bar: BarData
    for bar in bars:
        engine.dts.add(bar.datetime)
        engine.history_data[(bar.datetime, bar.vt_symbol)] = bar


def run_recording(
    engine: BacktestingEngine,
    target_volume: float,
    price_add: float,
) -> RecordingStrategy:
    engine.add_strategy(
        RecordingStrategy,
        {"target_volume": target_volume, "price_add": price_add},
        pl.DataFrame(),
    )
    engine.run_backtesting()
    assert isinstance(engine.strategy, RecordingStrategy)
    return engine.strategy


def test_order_from_first_bar_fills_on_second_bar() -> None:
    vt_symbol: str = "rb2410.SHFE"
    first_dt: datetime = datetime(2024, 1, 2, 9, 0)
    second_dt: datetime = datetime(2024, 1, 2, 9, 1)
    engine: BacktestingEngine = new_engine([vt_symbol], 1_000_000)
    add_history(
        engine,
        [
            make_bar(vt_symbol, first_dt, 100, 101, 99, 100),
            make_bar(vt_symbol, second_dt, 100, 101, 99, 100),
        ],
    )

    strategy: RecordingStrategy = run_recording(engine, target_volume=1, price_add=0)
    trades: list[TradeData] = engine.get_all_trades()

    # 第 2 根 on_bars 开始时成交已经在，cross_order 发生在 on_bars 之前。
    assert strategy.trade_counts == [0, 1]
    assert len(trades) == 1
    assert trades[0].datetime == second_dt


def test_on_trade_can_cancel_another_order_in_the_same_bar() -> None:
    class CancelOnTrade(RecordingStrategy):
        def on_bars(self, bars: dict[str, BarData]) -> None:
            if not self.sent:
                self.buy(self.vt_symbols[0], 100, 1)
                self.buy(self.vt_symbols[0], 99, 2)
                self.sent = True

        def on_trade(self, trade: TradeData) -> None:
            self.cancel_all()

    vt_symbol: str = "rb2410.SHFE"
    engine: BacktestingEngine = new_engine([vt_symbol], capital=1_000)
    add_history(engine, [
        make_bar(vt_symbol, datetime(2024, 1, 2), 100, 101, 99, 100),
        make_bar(vt_symbol, datetime(2024, 1, 3), 100, 101, 98, 100),
    ])
    engine.add_strategy(CancelOnTrade, {}, pl.DataFrame())
    engine.run_backtesting()

    first, second = engine.get_all_orders()
    assert [t.vt_orderid for t in engine.get_all_trades()] == [first.vt_orderid]
    assert second.status == Status.CANCELLED
    assert second.traded == 0
    assert engine.strategy.get_pos(vt_symbol) == 1
    assert engine.cash == 900


def test_order_cancelled_on_acknowledgement_does_not_fill() -> None:
    class CancelOnAcknowledgement(RecordingStrategy):
        def update_order(self, order: OrderData) -> None:
            super().update_order(order)
            if order.status == Status.NOTTRADED:
                self.cancel_order(order.vt_orderid)

    vt_symbol: str = "rb2410.SHFE"
    engine: BacktestingEngine = new_engine([vt_symbol], capital=1_000)
    add_history(engine, [
        make_bar(vt_symbol, datetime(2024, 1, 2), 100, 101, 99, 100),
        make_bar(vt_symbol, datetime(2024, 1, 3), 100, 101, 98, 100),
    ])
    engine.add_strategy(CancelOnAcknowledgement, {}, pl.DataFrame())
    engine.run_backtesting()

    assert engine.get_all_trades() == []
    assert engine.get_all_orders()[0].status == Status.CANCELLED
    assert engine.cash == 1_000


def test_long_and_short_cross_prices_use_open() -> None:
    long_symbol: str = "rb2410.SHFE"
    long_first: datetime = datetime(2024, 1, 2, 9, 0)
    long_second: datetime = datetime(2024, 1, 2, 9, 1)
    long_engine: BacktestingEngine = new_engine([long_symbol], 1_000_000)
    add_history(
        long_engine,
        [
            make_bar(long_symbol, long_first, 100, 101, 99, 100),
            make_bar(long_symbol, long_second, 102, 106, 101, 104),
        ],
    )
    run_recording(long_engine, target_volume=1, price_add=0.05)
    long_trades: list[TradeData] = long_engine.get_all_trades()
    # 委托价 105 >= low 101 且 low > 0，多头成交价取 min(委托价, open)。
    assert len(long_trades) == 1
    assert long_trades[0].direction == Direction.LONG
    assert long_trades[0].price == 102

    short_symbol: str = "hc2410.SHFE"
    short_first: datetime = datetime(2024, 1, 2, 9, 0)
    short_second: datetime = datetime(2024, 1, 2, 9, 1)
    short_engine: BacktestingEngine = new_engine([short_symbol], 1_000_000)
    add_history(
        short_engine,
        [
            make_bar(short_symbol, short_first, 100, 101, 99, 100),
            make_bar(short_symbol, short_second, 104, 106, 98, 103),
        ],
    )
    run_recording(short_engine, target_volume=-1, price_add=0)
    short_trades: list[TradeData] = short_engine.get_all_trades()
    # 委托价 100 <= high 106 且 high > 0，空头成交价取 max(委托价, open)。
    assert len(short_trades) == 1
    assert short_trades[0].direction == Direction.SHORT
    assert short_trades[0].price == 104


def test_long_fill_cash_deducts_turnover_and_rate() -> None:
    vt_symbol: str = "rb2410.SHFE"
    capital: float = 1_000_000
    first_dt: datetime = datetime(2024, 1, 2, 9, 0)
    second_dt: datetime = datetime(2024, 1, 2, 9, 1)
    engine: BacktestingEngine = new_engine([vt_symbol], capital)
    engine.long_rates[vt_symbol] = 0.125
    engine.short_rates[vt_symbol] = 0.5
    engine.sizes[vt_symbol] = 10
    add_history(
        engine,
        [
            make_bar(vt_symbol, first_dt, 100, 101, 99, 100),
            make_bar(vt_symbol, second_dt, 100, 101, 99, 100),
        ],
    )

    run_recording(engine, target_volume=2, price_add=0)
    trades: list[TradeData] = engine.get_all_trades()

    assert len(trades) == 1
    assert trades[0].price == 100
    assert trades[0].volume == 2
    # turnover = 100 * 2 * 10；cash = capital - turnover - turnover * long_rate。
    assert engine.cash == 997_750
    assert engine.capital == capital


def test_execute_trading_price_add_rounds_to_tick() -> None:
    vt_symbol: str = "rb2410.SHFE"
    close_price: float = 100.3
    pricetick: float = 0.2
    engine: BacktestingEngine = new_engine([vt_symbol], 1_000_000)
    engine.priceticks[vt_symbol] = pricetick
    add_history(
        engine,
        [make_bar(vt_symbol, datetime(2024, 1, 2, 9, 0), 100, 101, 99, close_price)],
    )

    run_recording(engine, target_volume=1, price_add=0.05)
    orders: list[OrderData] = engine.get_all_orders()

    assert len(orders) == 1
    assert orders[0].offset == Offset.OPEN
    assert orders[0].price == round_to(close_price * 1.05, pricetick)
    assert orders[0].price == 105.4


def test_missing_bar_is_filled_for_cross_but_hidden_from_on_bars() -> None:
    target_symbol: str = "rb2410.SHFE"
    other_symbol: str = "hc2410.SHFE"
    first_dt: datetime = datetime(2024, 1, 2)
    second_dt: datetime = datetime(2024, 1, 3)
    engine: BacktestingEngine = new_engine([target_symbol, other_symbol], 1_000_000)
    add_history(
        engine,
        [
            make_bar(target_symbol, first_dt, 110, 112, 108, 100),
            make_bar(other_symbol, first_dt, 50, 51, 49, 50),
            make_bar(other_symbol, second_dt, 50, 52, 48, 51),
        ],
    )

    strategy: RecordingStrategy = run_recording(engine, target_volume=1, price_add=0.05)
    trades: list[TradeData] = engine.get_all_trades()

    assert strategy.seen_symbols[0] == {target_symbol, other_symbol}
    assert strategy.seen_symbols[1] == {other_symbol}
    assert strategy.cached_ohlc[1] == (100, 100, 100, 100)
    assert len(trades) == 1
    assert trades[0].datetime == second_dt
    assert trades[0].price == 100


def statistics_for(net_pnls: list[float], capital: float = 1_000_000) -> dict:
    engine: BacktestingEngine = new_engine(["rb2410.SHFE"], capital)
    engine.annual_days = 240
    count: int = len(net_pnls)
    engine.daily_df = pl.DataFrame({
        "date": [date(2024, 1, 2 + i) for i in range(count)],
        "trade_count": [1] * count,
        "turnover": [0.0] * count,
        "commission": [0.0] * count,
        "trading_pnl": [0.0] * count,
        "holding_pnl": net_pnls,
        "total_pnl": net_pnls,
        "net_pnl": net_pnls,
    })
    return engine.calculate_statistics()


def test_first_day_loss_counts_as_drawdown_from_capital() -> None:
    statistics: dict = statistics_for([-100_000, 50_000])

    assert statistics["max_drawdown"] == -100_000
    assert round(statistics["max_ddpercent"], 6) == -10
    assert statistics["max_drawdown_duration"] == 0
    # Daily returns are -10% and +50000 / 900000.
    assert round(statistics["daily_return"], 6) == round((-0.1 + 50_000 / 900_000) / 2 * 100, 6)
    assert statistics["return_drawdown_ratio"] == -0.5


def test_backtest_without_drawdown_has_statistics() -> None:
    statistics: dict = statistics_for([10_000, 20_000, 5_000])

    assert statistics["max_drawdown"] == 0
    assert statistics["max_ddpercent"] == 0
    assert statistics["return_drawdown_ratio"] == 0
    assert round(statistics["daily_return"], 6) == round(
        (0.01 + 20_000 / 1_010_000 + 5_000 / 1_030_000) / 3 * 100, 6
    )


@pytest.mark.parametrize("pnl", [-100.0, 0.0, 100.0])
def test_single_day_statistics(pnl: float) -> None:
    statistics = statistics_for([pnl], capital=1000)

    assert statistics["daily_return"] == pytest.approx(pnl / 10)
    assert statistics["max_drawdown"] == min(pnl, 0)
    assert statistics["return_std"] == 0
    assert statistics["sharpe_ratio"] == 0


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


def capture_performance_traces(
    engine: BacktestingEngine,
    benchmark_symbol: str,
    monkeypatch: pytest.MonkeyPatch,
) -> dict[str, list[float | None]]:
    captured: list[go.Figure] = []

    def fake_show(fig: go.Figure, *args: object, **kwargs: object) -> None:
        captured.append(fig)

    monkeypatch.setattr(go.Figure, "show", fake_show)
    engine.show_performance(benchmark_symbol)
    assert len(captured) == 1
    return {
        trace.name: [
            None if isinstance(v, float) and math.isnan(v) else v for v in trace.y
        ]
        for trace in captured[0].data
    }


def test_show_performance_does_not_double_count_commission(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dates: list[date] = [
        date(2024, 1, 2),
        date(2024, 1, 3),
        date(2024, 1, 4),
        date(2024, 1, 5),
    ]
    benchmark_symbol: str = "000300.SSE"
    benchmark_closes: list[float] = [100.0, 105.0, 105.0, 110.25]
    benchmark_bars: list[BarData] = [
        make_bar(
            benchmark_symbol,
            datetime(d.year, d.month, d.day),
            close_price,
            close_price,
            close_price,
            close_price,
        )
        for d, close_price in zip(dates, benchmark_closes, strict=True)
    ]

    engine: BacktestingEngine = BacktestingEngine(
        cast(AlphaLab, StubBenchmarkLab(benchmark_bars))
    )
    engine.capital = 100.0
    engine.annual_days = 240
    engine.interval = Interval.DAILY
    engine.start = datetime(2024, 1, 2)
    engine.end = datetime(2024, 1, 5)
    # Day 1: total_pnl=+10.0, commission=2.0 -> net_pnl=+8.0 (balance=108.0)
    # Day 2: total_pnl=-5.4,  commission=2.16 -> net_pnl=-7.56 (balance=100.44)
    # Day 3: total_pnl=+10.044, commission=1.0044 -> net_pnl=+9.0396 (balance=109.4796)
    engine.daily_df = pl.DataFrame(
        {
            "date": dates,
            "trade_count": [0, 1, 1, 1],
            "turnover": [0.0, 100.0, 108.0, 100.44],
            "commission": [0.0, 2.0, 2.16, 1.0044],
            "trading_pnl": [0.0, 10.0, -5.4, 10.044],
            "holding_pnl": [0.0, 0.0, 0.0, 0.0],
            "total_pnl": [0.0, 10.0, -5.4, 10.044],
            "net_pnl": [0.0, 8.0, -7.56, 9.0396],
        }
    )
    engine.calculate_statistics()

    traces: dict[str, list[float | None]] = capture_performance_traces(
        engine, benchmark_symbol, monkeypatch
    )

    assert traces["Strategy"] == pytest.approx([0.0, 0.10, 0.05, 0.15])
    assert traces["Strategy with Cost"] == pytest.approx([0.0, 0.08, 0.01, 0.10])
    assert traces["Alpha"] == pytest.approx([0.0, 0.05, 0.00, 0.05])
    assert traces["Alpha with Cost"] == pytest.approx([0.0, 0.03, -0.04, 0.00])
    assert traces["Alpha Drawdown"] == pytest.approx([0.0, 0.00, -0.05, 0.00])
    assert traces["Alpha Drawdown with Cost"] == pytest.approx([0.0, 0.00, -0.07, -0.03])


def test_show_performance_end_to_end_reconciles_balance_net_return(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    vt_symbol: str = "rb2410.SHFE"
    benchmark_symbol: str = "000300.SSE"
    dts: list[datetime] = [
        datetime(2024, 1, 2),
        datetime(2024, 1, 3),
        datetime(2024, 1, 4),
    ]
    benchmark_bars: list[BarData] = [
        make_bar(benchmark_symbol, dt, 100, 100, 100, 100) for dt in dts
    ]

    engine: BacktestingEngine = new_engine([vt_symbol], capital=100_000)
    engine.lab = cast(AlphaLab, StubBenchmarkLab(benchmark_bars))
    engine.interval = Interval.DAILY
    engine.annual_days = 240
    engine.start = dts[0]
    engine.end = dts[-1]
    engine.long_rates[vt_symbol] = 0.01
    engine.sizes[vt_symbol] = 10

    add_history(
        engine,
        [
            make_bar(vt_symbol, dts[0], 100, 101, 99, 100),
            make_bar(vt_symbol, dts[1], 100, 111, 99, 110),
            make_bar(vt_symbol, dts[2], 110, 111, 104, 105),
        ],
    )
    run_recording(engine, target_volume=10, price_add=0)
    engine.calculate_result()
    engine.calculate_statistics()

    traces: dict[str, list[float | None]] = capture_performance_traces(
        engine, benchmark_symbol, monkeypatch
    )

    net_balance_cum_return: list[float | None] = engine.daily_df["return"].cum_sum().to_list()
    expected_cost: list[float | None] = (
        (engine.daily_df["commission"] / engine.daily_df["balance"].shift(1, fill_value=engine.capital))
        .cum_sum()
        .to_list()
    )

    # Strategy with Cost must equal cumulative net return derived from balance (single fee deduction).
    assert traces["Strategy with Cost"] == pytest.approx(net_balance_cum_return)

    # Strategy (gross) minus Strategy with Cost (net) must equal cumulative cost.
    gross_minus_net: list[float] = [
        cast(float, g) - cast(float, n)
        for g, n in zip(traces["Strategy"], traces["Strategy with Cost"], strict=True)
    ]
    assert gross_minus_net == pytest.approx(expected_cost)


@pytest.mark.parametrize("pnl, fee", [(5.0, 1.0), (-5.0, 0.0), (0.0, 1.0)])
def test_performance_starts_from_initial_capital(
    monkeypatch: pytest.MonkeyPatch, pnl: float, fee: float
) -> None:
    dt: datetime = datetime(2024, 1, 2)
    benchmark: str = "000300.SSE"
    bar: BarData = make_bar(benchmark, dt, 100, 100, 100, 100)
    engine: BacktestingEngine = new_engine(["rb2410.SHFE"], capital=100)
    engine.lab = cast(AlphaLab, StubBenchmarkLab([bar]))
    engine.start = engine.end = dt
    engine.interval = Interval.DAILY
    engine.annual_days = 240
    engine.daily_df = pl.DataFrame({
        "date": [dt.date()],
        "trade_count": [1],
        "turnover": [50.0],
        "commission": [fee],
        "total_pnl": [pnl],
        "net_pnl": [pnl - fee],
    })
    statistics: dict = engine.calculate_statistics()
    traces: dict[str, list[float | None]] = capture_performance_traces(engine, benchmark, monkeypatch)

    assert traces["Strategy"] == pytest.approx([pnl / 100])
    assert traces["Strategy with Cost"] == pytest.approx([statistics["daily_return"] / 100])
    assert traces["Benchmark"] == [0.0]
    assert traces["Alpha"] == pytest.approx([pnl / 100])
    assert traces["Alpha with Cost"] == pytest.approx([(pnl - fee) / 100])
    assert traces["Turnover"] == [0.5]
    assert traces["Alpha Drawdown"] == pytest.approx([min(pnl, 0) / 100])
    assert traces["Alpha Drawdown with Cost"] == pytest.approx([min(pnl - fee, 0) / 100])
