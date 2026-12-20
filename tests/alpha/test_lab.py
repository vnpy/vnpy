from datetime import datetime
from math import isnan
from pathlib import Path

import polars as pl

from vnpy.alpha.lab import AlphaLab
from vnpy.trader.constant import Interval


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
