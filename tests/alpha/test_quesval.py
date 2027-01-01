from datetime import datetime, timedelta

import polars as pl
import pytest

from vnpy.alpha.dataset.math_function import quesval, quesval2
from vnpy.alpha.dataset.utility import DataProxy, calculate_by_expression


def test_quesval_preserves_missing_values_for_nan_and_null_conditions() -> None:
    dates: list[datetime] = [datetime(2024, 1, 1) + timedelta(days=i) for i in range(6)]
    df: pl.DataFrame = pl.DataFrame({
        "datetime": dates,
        "vt_symbol": ["A"] * 6,
        "cond": [-1.0, 0.0, 2.0, float("nan"), None, 3.0],
        "true_val": [10.0, 20.0, 30.0, 40.0, 50.0, 60.0],
        "false_val": [-10.0, -20.0, -30.0, -40.0, -50.0, -60.0],
    })
    cond: DataProxy = DataProxy(df.select("datetime", "vt_symbol", "cond"))
    true_val: DataProxy = DataProxy(df.select("datetime", "vt_symbol", "true_val"))
    false_val: DataProxy = DataProxy(df.select("datetime", "vt_symbol", "false_val"))

    result_proxy: list[float | None] = quesval(0.0, cond, true_val, false_val).df["data"].to_list()
    assert result_proxy == [-10.0, -20.0, 30.0, None, None, 60.0]

    result_scalar: list[int | None] = quesval(0.0, cond, 1, -1).df["data"].to_list()
    assert result_scalar == [-1, -1, 1, None, None, 1]


def test_quesval2_preserves_missing_values_when_either_condition_side_is_nan_or_null() -> None:
    dates: list[datetime] = [datetime(2024, 1, 1) + timedelta(days=i) for i in range(7)]
    df: pl.DataFrame = pl.DataFrame({
        "datetime": dates,
        "vt_symbol": ["A"] * 7,
        "threshold": [1.0, 3.0, 1.0, float("nan"), 2.0, None, 1.0],
        "feature": [2.0, 2.0, 2.0, 2.0, float("nan"), 2.0, None],
        "true_val": [10.0, 10.0, 10.0, 10.0, 10.0, 10.0, 10.0],
        "false_val": [-10.0, -10.0, -10.0, -10.0, -10.0, -10.0, -10.0],
    })
    threshold: DataProxy = DataProxy(df.select("datetime", "vt_symbol", "threshold"))
    feature: DataProxy = DataProxy(df.select("datetime", "vt_symbol", "feature"))
    true_val: DataProxy = DataProxy(df.select("datetime", "vt_symbol", "true_val"))
    false_val: DataProxy = DataProxy(df.select("datetime", "vt_symbol", "false_val"))

    result_proxy: list[float | None] = quesval2(threshold, feature, true_val, false_val).df["data"].to_list()
    assert result_proxy == [10.0, -10.0, 10.0, None, None, None, None]

    result_scalar: list[int | None] = quesval2(threshold, feature, 1, 0).df["data"].to_list()
    assert result_scalar == [1, 0, 1, None, None, None, None]


def test_quesval_missing_conditions_do_not_contaminate_cs_rank() -> None:
    dates: list[datetime] = [datetime(2024, 1, 1) + timedelta(days=i) for i in range(2)]
    df: pl.DataFrame = pl.DataFrame({
        "datetime": [dates[0]] * 3 + [dates[1]] * 3,
        "vt_symbol": ["A", "B", "C"] * 2,
        "volume": [
            100.0, float("nan"), 200.0,
            100.0, None, 200.0,
        ],
        "avg_volume": [150.0, 150.0, 150.0, 150.0, 150.0, 150.0],
    })

    # Suspended (NaN) and warmup (None) rows must stay missing instead of taking the -1 fallback and entering cs_rank.
    ranked: pl.DataFrame = calculate_by_expression(
        df,
        "cs_rank(quesval2(avg_volume, volume, 1, -1))",
    )

    day0: list[float | None] = ranked.filter(pl.col("datetime") == dates[0])["data"].to_list()
    day1: list[float | None] = ranked.filter(pl.col("datetime") == dates[1])["data"].to_list()
    assert day0[1] is None
    assert day0[0] == pytest.approx(0.5)
    assert day0[2] == pytest.approx(1.0)
    assert day1[1] is None
    assert day1[0] == pytest.approx(0.5)
    assert day1[2] == pytest.approx(1.0)

    # Also verify integer and float32 condition dtypes keep nulls cleanly.
    int_dates: list[datetime] = [dates[0] + timedelta(days=i) for i in range(4)]
    int_df: pl.DataFrame = pl.DataFrame({
        "datetime": int_dates,
        "vt_symbol": ["A"] * 4,
        "cond": pl.Series([1, 0, None, 2], dtype=pl.Int32),
    })
    assert quesval(0.0, DataProxy(int_df), 1, -1).df["data"].to_list() == [1, -1, None, 1]

    nan_df: pl.DataFrame = pl.DataFrame({
        "datetime": int_dates[:3],
        "vt_symbol": ["A"] * 3,
        "cond": [1.0, float("nan"), -1.0],
    })
    assert quesval(0.0, DataProxy(nan_df), 1.0, -1.0).df["data"].to_list() == [1.0, None, -1.0]
