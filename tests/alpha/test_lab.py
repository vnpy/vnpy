from datetime import datetime
from math import isnan
from pathlib import Path

import polars as pl
import pytest

from vnpy.alpha.lab import AlphaLab
from vnpy.alpha.logger import logger
from vnpy.trader.constant import Exchange, Interval
from vnpy.trader.object import BarData


def test_load_bar_df_suspended_days(tmp_path: Path) -> None:
    lab = AlphaLab(str(tmp_path))
    dates = [datetime(2025, 1, day) for day in range(1, 5)]
    prices = [0.0, 10.0, 0.0, 15.0]
    bars = pl.DataFrame({
        "datetime": dates,
        "open": prices,
        "high": prices,
        "low": prices,
        "close": prices,
        "volume": [0.0, 2.0, 0.0, 0.0],
        "turnover": [0.0, 20.0, 0.0, 0.0],
        "open_interest": [0.0] * 4,
    })
    bars.write_parquet(lab.daily_path / "A.SSE.parquet")
    bars.head(1).write_parquet(lab.daily_path / "B.SSE.parquet")

    df = lab.load_bar_df(["A.SSE", "B.SSE"], Interval.DAILY, dates[0], dates[-1], 0)

    assert df is not None
    assert df["vt_symbol"].to_list() == ["A.SSE"] * 4 + ["B.SSE"]
    assert df["datetime"].to_list() == dates + dates[:1]
    for i in (0, 2, 4):
        assert all(isnan(value) for value in df.drop("datetime", "vt_symbol").row(i))

    for column in ("open", "high", "low", "close"):
        assert df[column][1] == 1.0
        assert df[column][3] == 1.5
    assert df["vwap"][1] == 10.0
    assert df["volume"][3] == 0.0


@pytest.mark.parametrize("close", [None, float("nan"), 0.0, float("inf")])
def test_load_bar_df_before_first_valid_close(tmp_path: Path, close: float | None) -> None:
    lab = AlphaLab(str(tmp_path))
    start = datetime(2025, 1, 2)
    bars = pl.DataFrame({
        "datetime": [start, datetime(2025, 1, 3)],
        "open": [8.0, 9.0],
        "high": [10.0, 11.0],
        "low": [7.0, 8.0],
        "close": [close, 10.0],
        "volume": [2.0, 2.0],
        "turnover": [16.0, 20.0],
        "open_interest": [0.0, 0.0],
    })
    bars.write_parquet(lab.daily_path / "A.SSE.parquet")

    for extended_days in (0, 10):
        df = lab.load_bar_df(["A.SSE"], Interval.DAILY, start, start, extended_days)

        assert df is not None
        assert all(isnan(value) for value in df.select("open", "high", "low", "close").row(0))
        assert df["vwap"][0] == 8.0
        if extended_days:
            assert df["close"][1] == 1.0


def test_load_bar_df_unsorted_bars(tmp_path: Path) -> None:
    lab = AlphaLab(str(tmp_path))
    dates = [datetime(2025, 1, 2, 9, minute) for minute in (30, 31)]
    bars = [
        BarData(
            symbol="A",
            exchange=Exchange.SSE,
            datetime=dt,
            interval=Interval.MINUTE,
            close_price=price,
            gateway_name="DB",
        )
        for dt, price in zip(dates, [10.0, 20.0], strict=True)
    ]
    lab.save_bar_data(bars[::-1])

    df = lab.load_bar_df(["A.SSE"], Interval.MINUTE, dates[0], dates[1], 0)

    assert df is not None
    assert df["datetime"].to_list() == dates
    assert df["close"].to_list() == [1.0, 2.0]


def test_save_bar_data_interval_none(tmp_path: Path) -> None:
    lab = AlphaLab(str(tmp_path))
    messages: list[str] = []
    sink_id = logger.add(messages.append, level="ERROR", format="{message}")
    try:
        bar = BarData(
            symbol="A",
            exchange=Exchange.SSE,
            datetime=datetime(2025, 1, 2),
            close_price=10.0,
            gateway_name="DB",
        )
        assert bar.interval is None

        lab.save_bar_data([bar])
    finally:
        logger.remove(sink_id)

    assert any("Unsupported interval None" in message for message in messages)
    assert list(lab.daily_path.glob("*.parquet")) == []
    assert list(lab.minute_path.glob("*.parquet")) == []


@pytest.mark.parametrize("interval", [Interval.HOUR, Interval.WEEKLY, Interval.TICK])
def test_save_bar_data_unsupported_interval(tmp_path: Path, interval: Interval) -> None:
    lab = AlphaLab(str(tmp_path))
    messages: list[str] = []
    sink_id = logger.add(messages.append, level="ERROR", format="{message}")
    try:
        bar = BarData(
            symbol="A",
            exchange=Exchange.SSE,
            datetime=datetime(2025, 1, 2),
            interval=interval,
            close_price=10.0,
            gateway_name="DB",
        )

        lab.save_bar_data([bar])
    finally:
        logger.remove(sink_id)

    assert any(f"Unsupported interval {interval.value}" in message for message in messages)
    assert list(lab.daily_path.glob("*.parquet")) == []
    assert list(lab.minute_path.glob("*.parquet")) == []


@pytest.mark.parametrize(
    ("interval", "expected_dir", "dts"),
    [
        (
            Interval.DAILY,
            "daily",
            [datetime(2025, 1, 2), datetime(2025, 1, 3)],
        ),
        (
            Interval.MINUTE,
            "minute",
            [datetime(2025, 1, 2, 9, 30), datetime(2025, 1, 2, 9, 31)],
        ),
    ],
)
def test_save_bar_data_daily_and_minute(
    tmp_path: Path,
    interval: Interval,
    expected_dir: str,
    dts: list[datetime],
) -> None:
    lab = AlphaLab(str(tmp_path))
    first_bar = BarData(
        symbol="A",
        exchange=Exchange.SSE,
        datetime=dts[0],
        interval=interval,
        open_price=10.0,
        high_price=11.0,
        low_price=9.5,
        close_price=10.5,
        volume=100.0,
        turnover=1050.0,
        open_interest=50.0,
        gateway_name="DB",
    )
    second_bar = BarData(
        symbol="A",
        exchange=Exchange.SSE,
        datetime=dts[1],
        interval=interval,
        open_price=10.5,
        high_price=12.0,
        low_price=10.0,
        close_price=11.5,
        volume=200.0,
        turnover=2300.0,
        open_interest=60.0,
        gateway_name="DB",
    )

    lab.save_bar_data([first_bar])
    lab.save_bar_data([second_bar])

    parquet_path = tmp_path / expected_dir / "A.SSE.parquet"
    assert parquet_path.exists()

    loaded = lab.load_bar_data("A.SSE", interval, dts[0], dts[1])
    assert len(loaded) == 2
    assert [bar.datetime for bar in loaded] == dts
    assert [bar.interval for bar in loaded] == [interval, interval]
    assert [bar.close_price for bar in loaded] == [10.5, 11.5]
    assert [bar.volume for bar in loaded] == [100.0, 200.0]
