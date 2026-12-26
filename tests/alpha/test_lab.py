from datetime import datetime
from math import isnan
from pathlib import Path

import polars as pl
import pytest

from vnpy.alpha.lab import AlphaLab
from vnpy.trader.constant import Exchange, Interval
from vnpy.trader.object import BarData


def test_component_filters_follow_recorded_trading_days(tmp_path: Path) -> None:
    """Keep a weekend contiguous but close periods on an empty membership day."""
    lab = AlphaLab(str(tmp_path))
    index = "INDEX.SSE"
    friday, monday, tuesday, wednesday = (datetime(2025, 1, day) for day in (3, 6, 7, 8))
    lab.save_component_data(index, {
        "2025-01-08": ["A.SSE"],
        "2025-01-03": ["A.SSE", "B.SSE"],
        "2025-01-06": ["A.SSE", "A.SSE", "C.SSE"],
        "2025-01-07": [],
    })

    assert lab.load_component_filters(index, friday, wednesday) == {
        "A.SSE": [(friday, monday), (wednesday, wednesday)],
        "B.SSE": [(friday, friday)],
        "C.SSE": [(monday, monday)],
    }
    assert lab.load_component_filters(index, monday, tuesday) == {
        "A.SSE": [(monday, monday)],
        "C.SSE": [(monday, monday)],
    }
    assert lab.load_component_filters(index, "2025-01-09", "2025-01-10") == {}
    assert lab.load_component_data(index, friday, wednesday)[monday] == ["A.SSE", "A.SSE", "C.SSE"]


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
