from datetime import datetime, timedelta
from math import isnan
from pathlib import Path

import polars as pl
import pytest

from vnpy.alpha.lab import AlphaLab
from vnpy.trader.constant import Exchange, Interval
from vnpy.trader.object import BarData

NUMERIC_COLUMNS = (
    "open",
    "high",
    "low",
    "close",
    "volume",
    "turnover",
    "open_interest",
)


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


def test_save_bar_data_enforces_float64_schema(tmp_path: Path) -> None:
    lab = AlphaLab(str(tmp_path))
    bar = BarData(
        symbol="A",
        exchange=Exchange.SSE,
        datetime=datetime(2025, 1, 2),
        interval=Interval.DAILY,
        open_price=10,
        high_price=12,
        low_price=9,
        close_price=11,
        volume=100,
        turnover=1100,
        open_interest=0,
        gateway_name="DB",
    )

    lab.save_bar_data([bar])

    df = pl.read_parquet(lab.daily_path / "A.SSE.parquet")
    for column in NUMERIC_COLUMNS:
        assert df.schema[column] == pl.Float64


def test_save_bar_data_int_then_float_batches(tmp_path: Path) -> None:
    lab = AlphaLab(str(tmp_path))
    dt1 = datetime(2025, 1, 2)
    dt2 = datetime(2025, 1, 3)

    int_bar = BarData(
        symbol="A",
        exchange=Exchange.SSE,
        datetime=dt1,
        interval=Interval.DAILY,
        open_price=10,
        high_price=12,
        low_price=9,
        close_price=11,
        volume=100,
        turnover=1100,
        open_interest=0,
        gateway_name="DB",
    )
    float_bar = BarData(
        symbol="A",
        exchange=Exchange.SSE,
        datetime=dt2,
        interval=Interval.DAILY,
        open_price=11.5,
        high_price=13.25,
        low_price=10.75,
        close_price=12.5,
        volume=100.5,
        turnover=1005.5,
        open_interest=5.5,
        gateway_name="DB",
    )

    lab.save_bar_data([int_bar])
    lab.save_bar_data([float_bar])

    df = pl.read_parquet(lab.daily_path / "A.SSE.parquet")
    for column in NUMERIC_COLUMNS:
        assert df.schema[column] == pl.Float64

    loaded = lab.load_bar_data("A.SSE", Interval.DAILY, dt1, dt2)
    assert len(loaded) == 2
    assert loaded[0].volume == 100.0
    assert loaded[0].turnover == 1100.0
    assert loaded[1].volume == 100.5
    assert loaded[1].turnover == 1005.5
    assert loaded[1].open_interest == 5.5


def test_save_bar_data_upgrades_legacy_int64_parquet(tmp_path: Path) -> None:
    lab = AlphaLab(str(tmp_path))
    dt1 = datetime(2025, 1, 2)
    dt2 = datetime(2025, 1, 3)

    legacy_df = pl.DataFrame({
        "datetime": [dt1],
        "open": [10],
        "high": [12],
        "low": [9],
        "close": [11],
        "volume": [100],
        "turnover": [1100],
        "open_interest": [0],
    })
    assert all(legacy_df.schema[column] == pl.Int64 for column in NUMERIC_COLUMNS)
    legacy_df.write_parquet(lab.daily_path / "A.SSE.parquet")

    float_bar = BarData(
        symbol="A",
        exchange=Exchange.SSE,
        datetime=dt2,
        interval=Interval.DAILY,
        open_price=11.5,
        high_price=13.0,
        low_price=10.5,
        close_price=12.5,
        volume=100.5,
        turnover=1005.5,
        open_interest=2.5,
        gateway_name="DB",
    )
    lab.save_bar_data([float_bar])

    upgraded_df = pl.read_parquet(lab.daily_path / "A.SSE.parquet")
    for column in NUMERIC_COLUMNS:
        assert upgraded_df.schema[column] == pl.Float64

    loaded = lab.load_bar_data("A.SSE", Interval.DAILY, dt1, dt2)
    assert len(loaded) == 2
    assert loaded[0].close_price == 11.0
    assert loaded[0].volume == 100.0
    assert loaded[1].close_price == 12.5
    assert loaded[1].volume == 100.5
    assert loaded[1].turnover == 1005.5
    assert loaded[1].open_interest == 2.5


def test_save_bar_data_mixed_int_and_float_beyond_infer_length(tmp_path: Path) -> None:
    lab = AlphaLab(str(tmp_path))
    start = datetime(2025, 1, 1, 9, 30)
    bars = [
        BarData(
            symbol="A",
            exchange=Exchange.SSE,
            datetime=start + timedelta(minutes=i),
            interval=Interval.MINUTE,
            open_price=10,
            high_price=12,
            low_price=9,
            close_price=11,
            volume=100,
            turnover=1100,
            open_interest=0,
            gateway_name="DB",
        )
        for i in range(110)
    ]
    bars.append(
        BarData(
            symbol="A",
            exchange=Exchange.SSE,
            datetime=start + timedelta(minutes=110),
            interval=Interval.MINUTE,
            open_price=11.5,
            high_price=12.5,
            low_price=10.5,
            close_price=12.0,
            volume=100.5,
            turnover=1005.5,
            open_interest=3.5,
            gateway_name="DB",
        )
    )

    lab.save_bar_data(bars)

    df = pl.read_parquet(lab.minute_path / "A.SSE.parquet")
    assert len(df) == 111
    for column in NUMERIC_COLUMNS:
        assert df.schema[column] == pl.Float64
    assert df["volume"][-1] == 100.5
    assert df["turnover"][-1] == 1005.5
