import math
from datetime import datetime, timedelta

import polars as pl
import pytest

from vnpy.alpha.dataset.math_function import pow1
from vnpy.alpha.dataset.utility import DataProxy, calculate_by_expression


def test_pow1_preserves_null_and_nan_and_maps_zero_only_to_zero() -> None:
    df: pl.DataFrame = pl.DataFrame({
        "datetime": [datetime(2024, 1, 1) + timedelta(days=i) for i in range(6)],
        "vt_symbol": ["A"] * 6,
        "value": [2.0, -2.0, 0.0, -0.0, None, float("nan")],
    })
    feature: DataProxy = DataProxy(df)

    result_sq: list[float | None] = pow1(feature, 2.0).df["data"].to_list()
    assert result_sq[:4] == [4.0, -4.0, 0.0, 0.0]
    assert result_sq[4] is None
    assert result_sq[5] is not None and math.isnan(result_sq[5])

    result_zero_exp: list[float | None] = pow1(feature, 0.0).df["data"].to_list()
    assert result_zero_exp[:4] == [1.0, -1.0, 0.0, 0.0]
    assert result_zero_exp[4] is None
    assert result_zero_exp[5] is not None and math.isnan(result_zero_exp[5])

    result_neg_exp: list[float | None] = pow1(feature, -1.0).df["data"].to_list()
    assert result_neg_exp[:4] == [0.5, -0.5, 0.0, 0.0]
    assert result_neg_exp[4] is None
    assert result_neg_exp[5] is not None and math.isnan(result_neg_exp[5])


def test_pow1_preserves_nulls_for_integer_and_float32_inputs() -> None:
    dates: list[datetime] = [datetime(2024, 1, 1) + timedelta(days=i) for i in range(4)]

    int_df: pl.DataFrame = pl.DataFrame({
        "datetime": dates,
        "vt_symbol": ["A"] * 4,
        "value": pl.Series([2, -2, 0, None], dtype=pl.Int64),
    })
    assert pow1(DataProxy(int_df), 2.0).df["data"].to_list() == [4.0, -4.0, 0.0, None]

    f32_df: pl.DataFrame = pl.DataFrame({
        "datetime": dates,
        "vt_symbol": ["A"] * 4,
        "value": pl.Series([2.0, -2.0, 0.0, None], dtype=pl.Float32),
    })
    f32_result: pl.Series = pow1(DataProxy(f32_df), 2.0).df["data"]
    assert f32_result.dtype == pl.Float32
    assert f32_result.to_list() == [4.0, -4.0, 0.0, None]


def test_pow1_missing_values_do_not_contaminate_ts_argmax_or_cs_rank() -> None:
    dates: list[datetime] = [datetime(2024, 1, 1) + timedelta(days=i) for i in range(4)]
    df: pl.DataFrame = pl.DataFrame({
        "datetime": [dt for dt in dates for _ in range(3)],
        "vt_symbol": ["A", "B", "C"] * 4,
        "close": [
            # Day 0: A is null (missing/warmup), B is -2, C is 2
            None, -2.0, 2.0,
            # Day 1: A is NaN, B is -3, C is 3
            float("nan"), -3.0, 3.0,
            # Day 2: all valid
            -4.0, -1.0, 1.0,
            # Day 3: all valid
            -1.0, -5.0, 4.0,
        ],
    })

    # cs_rank should ignore A's null/NaN rather than ranking a fabricated 0.0 between B and C.
    ranked: pl.DataFrame = calculate_by_expression(df, "cs_rank(pow1(close, 2.0))")
    day0_ranks: list[float | None] = ranked.filter(pl.col("datetime") == dates[0])["data"].to_list()
    assert day0_ranks[0] is None
    assert day0_ranks[1:] == [pytest.approx(0.5), pytest.approx(1.0)]

    day1_ranks: list[float | None] = ranked.filter(pl.col("datetime") == dates[1])["data"].to_list()
    assert day1_ranks[0] is None
    assert day1_ranks[1:] == [pytest.approx(0.5), pytest.approx(1.0)]

    # ts_argmax(pow1(ts_delay(close, 1), 2.0), 3): on day 2, window for B is [None, -4.0, -9.0].
    # With null preserved, ts_argmax returns null rather than selecting the warmup row as a 0.0 max.
    delay_argmax: pl.DataFrame = calculate_by_expression(
        df,
        "ts_argmax(pow1(ts_delay(close, 1), 2.0), 3)",
    )
    b_argmax: list[float | None] = delay_argmax.filter(pl.col("vt_symbol") == "B")["data"].to_list()
    assert b_argmax == [None, None, None, 3.0]
