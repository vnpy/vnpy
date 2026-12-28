from datetime import UTC, datetime
from typing import cast

import polars as pl

from vnpy.alpha.lab import AlphaLab
from vnpy.alpha.strategy.backtesting import BacktestingEngine
from vnpy.alpha.strategy.template import AlphaStrategy
from vnpy.trader.constant import Exchange
from vnpy.trader.object import BarData, TradeData


class SignalRecordingStrategy(AlphaStrategy):
    def on_init(self) -> None:
        self.signals: list[pl.DataFrame] = []

    def on_bars(self, bars: dict[str, BarData]) -> None:
        self.signals.append(self.get_signal())

    def on_trade(self, trade: TradeData) -> None:
        return


def _new_engine(vt_symbols: list[str], signal_df: pl.DataFrame) -> BacktestingEngine:
    engine: BacktestingEngine = BacktestingEngine(cast(AlphaLab, object()))
    engine.vt_symbols = list(vt_symbols)
    engine.capital = 1_000_000
    engine.cash = 1_000_000
    for vt_symbol in vt_symbols:
        engine.long_rates[vt_symbol] = 0
        engine.short_rates[vt_symbol] = 0
        engine.sizes[vt_symbol] = 1
        engine.priceticks[vt_symbol] = 0.01
    engine.add_strategy(SignalRecordingStrategy, {}, signal_df)
    return engine


def test_get_signal_empty_dataframe_returns_empty_and_logs() -> None:
    engine: BacktestingEngine = _new_engine(["000001.SZSE"], pl.DataFrame())
    dt: datetime = datetime(2024, 1, 2)
    engine.datetime = dt

    signal: pl.DataFrame = engine.get_signal()

    assert signal.is_empty()
    assert signal.equals(pl.DataFrame())
    assert len(engine.logs) == 1
    assert f"找不到{dt}对应的信号模型预测值" in engine.logs[0]


def test_get_signal_empty_dataframe_with_schema_preserves_schema() -> None:
    schema: dict[str, type[pl.DataType]] = {
        "datetime": pl.Datetime,
        "vt_symbol": pl.String,
        "signal": pl.Float64,
    }
    empty_typed_df: pl.DataFrame = pl.DataFrame(schema=schema)
    engine: BacktestingEngine = _new_engine(["000001.SZSE"], empty_typed_df)
    dt: datetime = datetime(2024, 1, 2)
    engine.datetime = dt

    signal: pl.DataFrame = engine.get_signal()

    assert signal.is_empty()
    assert signal.columns == ["datetime", "vt_symbol", "signal"]
    assert len(engine.logs) == 1
    assert f"找不到{dt}对应的信号模型预测值" in engine.logs[0]


def test_get_signal_missing_datetime_column_returns_empty_and_logs() -> None:
    signal_df: pl.DataFrame = pl.DataFrame({
        "vt_symbol": ["000001.SZSE"],
        "signal": [0.5],
    })
    engine: BacktestingEngine = _new_engine(["000001.SZSE"], signal_df)
    dt: datetime = datetime(2024, 1, 2)
    engine.datetime = dt

    signal: pl.DataFrame = engine.get_signal()

    assert signal.is_empty()
    assert signal.equals(pl.DataFrame())
    assert len(engine.logs) == 1
    assert f"找不到{dt}对应的信号模型预测值" in engine.logs[0]


def test_get_signal_before_replay_starts_returns_empty() -> None:
    engine: BacktestingEngine = _new_engine(["000001.SZSE"], pl.DataFrame())

    signal: pl.DataFrame = engine.get_signal()

    assert signal.is_empty()
    assert len(engine.logs) == 1
    assert "尚未开始数据回放，无法加载模型预测值" in engine.logs[0]


def test_get_signal_during_backtesting_with_empty_signal_df() -> None:
    vt_symbol: str = "000001.SZSE"
    engine: BacktestingEngine = _new_engine([vt_symbol], pl.DataFrame())
    dts: list[datetime] = [datetime(2024, 1, 2), datetime(2024, 1, 3)]
    for dt in dts:
        bar: BarData = BarData(
            gateway_name="BACKTESTING",
            symbol="000001",
            exchange=Exchange.SZSE,
            datetime=dt,
            open_price=10.0,
            high_price=10.5,
            low_price=9.8,
            close_price=10.2,
        )
        engine.dts.add(dt)
        engine.history_data[(dt, vt_symbol)] = bar

    engine.run_backtesting()

    assert isinstance(engine.strategy, SignalRecordingStrategy)
    assert len(engine.strategy.signals) == 2
    assert all(sig.is_empty() for sig in engine.strategy.signals)
    assert len(engine.logs) == 2
    assert all("找不到" in msg for msg in engine.logs)


def test_get_signal_filters_matching_timestamp_and_logs_missing() -> None:
    dt1: datetime = datetime(2024, 1, 2)
    dt2: datetime = datetime(2024, 1, 3)
    dt_missing: datetime = datetime(2024, 1, 4)
    signal_df: pl.DataFrame = pl.DataFrame({
        "datetime": [dt1, dt1, dt2],
        "vt_symbol": ["000001.SZSE", "000002.SZSE", "000001.SZSE"],
        "signal": [1.0, 2.0, 3.0],
    })
    engine: BacktestingEngine = _new_engine(["000001.SZSE", "000002.SZSE"], signal_df)

    # Matching timestamp (also verifies timezone stripping)
    engine.datetime = dt1.replace(tzinfo=UTC)
    signal: pl.DataFrame = engine.get_signal()
    assert signal.height == 2
    assert signal["vt_symbol"].to_list() == ["000001.SZSE", "000002.SZSE"]
    assert engine.logs == []

    # Non-matching timestamp
    engine.datetime = dt_missing
    missing_signal: pl.DataFrame = engine.get_signal()
    assert missing_signal.is_empty()
    assert missing_signal.columns == ["datetime", "vt_symbol", "signal"]
    assert len(engine.logs) == 1
    assert f"找不到{dt_missing}对应的信号模型预测值" in engine.logs[0]
