from datetime import datetime, timedelta

import numpy as np
import polars as pl
import pytest

from vnpy.alpha.dataset.ts_function import (
    ts_argmax,
    ts_argmin,
    ts_corr,
    ts_cov,
    ts_decay_linear,
    ts_mean,
    ts_quantile,
    ts_rank,
    ts_std,
    ts_sum,
)
from vnpy.alpha.dataset.utility import DataProxy, calculate_by_expression


def test_ts_sum_excludes_values_outside_the_window() -> None:
    history = [1e10 + 0.1, 3e9 + 0.3, 1e10 + 0.1, 2e9 + 0.2, 2e9 + 0.2]
    df = pl.DataFrame({
        "datetime": list(range(11)),
        "vt_symbol": ["A"] * 11,
        "volume": history + [0.0] * 5 + [1.0],
    })

    result = ts_sum(DataProxy(df), 5).df["data"]

    # A residual in the zero window is amplified by the VSUM denominator of 1e-12.
    assert result.tail(2).to_list() == [0.0, 1.0]


def test_ts_sum_requires_complete_windows_by_symbol() -> None:
    df = pl.DataFrame({
        "datetime": [0, 0, 1, 1, 2, 2, 3, 3],
        "vt_symbol": ["A", "B"] * 4,
        "value": pl.Series([1, 10, None, 20, 3, 30, 4, 40], dtype=pl.Float32),
    })

    result = ts_sum(DataProxy(df), 2).df["data"]

    assert result.dtype == pl.Float64
    assert result.to_list() == [None, None, None, 30.0, None, 50.0, 7.0, 70.0]


def test_ts_sum_preserves_large_integers() -> None:
    df = pl.DataFrame({
        "datetime": [0, 1],
        "vt_symbol": ["A", "A"],
        "value": [2**53, 1],
    })

    result = ts_sum(DataProxy(df), 2).df["data"]

    assert result.dtype == pl.Int64
    assert result.to_list() == [None, 2**53 + 1]


def test_ts_corr_ignores_non_finite_values() -> None:
    df: pl.DataFrame = pl.DataFrame({
        "datetime": list(range(5)),
        "vt_symbol": ["A"] * 5,
        "x": [1.0, np.inf, 3.0, 4.0, 5.0],
        "y": [2.0, 4.0, 6.0, np.nan, 2.0],
    })
    x: DataProxy = DataProxy(df.select("datetime", "vt_symbol", "x"))
    y: DataProxy = DataProxy(df.select("datetime", "vt_symbol", "y"))

    result: pl.Series = ts_corr(x, y, 3).df["data"]

    assert result.to_list() == [None, None, 1.0, None, -1.0]


def test_ts_corr_checks_each_series_independently() -> None:
    df: pl.DataFrame = pl.DataFrame({
        "datetime": [0, 1, 2],
        "vt_symbol": ["A"] * 3,
        "x": [0.0, 0.00001, 1.0],
        "y": [1.0, 2.0, None],
    })
    x: DataProxy = DataProxy(df.select("datetime", "vt_symbol", "x"))
    y: DataProxy = DataProxy(df.select("datetime", "vt_symbol", "y"))

    result: pl.Series = ts_corr(x, y, 3).df["data"]

    # The third x raises its standard deviation without adding a complete pair.
    assert result.head(2).to_list() == [None, None]
    assert result[2] == pytest.approx(1.0)


def test_ts_cov_by_symbol_with_constant_windows() -> None:
    dates = [datetime(2025, 1, 1) + timedelta(days=i) for i in range(3)]
    df = pl.DataFrame({
        "datetime": [dt for dt in dates for _ in range(2)],
        "vt_symbol": ["A.LOCAL", "B.LOCAL"] * 3,
        "price": [10.0, 20.0, 10.0, 22.0, 12.0, 24.0],
        "volume": [1.0, 7.0, 3.0, 4.0, 3.0, 1.0],
    })
    keys = ["datetime", "vt_symbol"]
    price = DataProxy(df.select(*keys, "price"))
    volume = DataProxy(df.select(*keys, "volume").reverse())

    result = ts_cov(price, volume, 2).df

    # A has constant price in the first window and constant volume in the second.
    assert result.select(keys).equals(df.select(keys))
    np.testing.assert_allclose(result["data"].to_numpy(), [np.nan, np.nan, 0, -3, 0, -3])


def test_ts_cov_uses_only_complete_pairs() -> None:
    df = pl.DataFrame({
        "datetime": [datetime(2025, 1, 1) + timedelta(days=i) for i in range(3)],
        "vt_symbol": ["A.LOCAL"] * 3,
        "price": [10.0, 50.0, 12.0],
        "volume": [1.0, None, 5.0],
    })
    price = DataProxy(df.select("datetime", "vt_symbol", "price"))
    volume = DataProxy(df.select("datetime", "vt_symbol", "volume"))

    result = ts_cov(price, volume, 3).df

    # The two complete pairs are (10, 1) and (12, 5), with sample covariance 4.
    np.testing.assert_allclose(result["data"].to_numpy(), [np.nan, np.nan, 4])


def test_ts_cov_preserves_missing_rows_and_uses_paired_values() -> None:
    df: pl.DataFrame = pl.DataFrame({
        "datetime": list(range(7)),
        "vt_symbol": ["A"] * 7,
        "x": [10.0, 50.0, 12.0, np.nan, 14.0, 15.0, 16.0],
        "y": [1.0, np.nan, 5.0, 7.0, 9.0, 11.0, 13.0],
    })
    keys: list[str] = ["datetime", "vt_symbol"]
    x: DataProxy = DataProxy(df.select(*keys, "x"))
    y: DataProxy = DataProxy(df.filter(pl.col("datetime") != 4).select(*keys, "y").reverse())
    result: pl.DataFrame = ts_cov(x, y, 3).df

    assert result.select(keys).equals(df.select(keys))
    prefix: DataProxy = DataProxy(x.df.head(5))
    assert ts_cov(prefix, y, 3).df.equals(result.head(5))
    assert result["data"].to_list() == [None, None, 4.0, None, None, None, 1.0]
    assert ts_cov(x, y, 1).df["data"].to_list() == [None] * 7


def test_ts_cov_constant_ranks_tie_in_alpha13() -> None:
    df: pl.DataFrame = pl.DataFrame({
        "datetime": [day for day in range(5) for _ in range(3)],
        "vt_symbol": ["A", "B", "C"] * 5,
        "close": [1.0, 2.0, 3.0] * 5,
        "volume": [1.0, 2.0, 3.0] * 4 + [1.0, 3.0, 2.0],
    })
    expression: str = "ts_cov(cs_rank(close), cs_rank(volume), 5)"
    cov: pl.DataFrame = calculate_by_expression(df, expression)
    alpha: pl.DataFrame = calculate_by_expression(df, f"-1 * cs_rank({expression})")

    assert cov["data"].tail(3).to_list() == [0.0] * 3
    assert alpha["data"].tail(3).to_list() == [-1 / 3] * 3


def test_ts_cov_preserves_large_offsets_and_small_variations() -> None:
    df: pl.DataFrame = pl.DataFrame({
        "datetime": list(range(5)),
        "vt_symbol": ["A"] * 5,
        "price": [100_000_000.0 + i for i in range(5)],
        "change": [i * 1e-12 for i in range(5)],
    })
    price: DataProxy = DataProxy(df.select("datetime", "vt_symbol", "price"))
    change: DataProxy = DataProxy(df.select("datetime", "vt_symbol", "change"))

    np.testing.assert_allclose(ts_cov(price, price, 3).df["data"], [np.nan, 0.5, 1, 1, 1])
    np.testing.assert_allclose(
        ts_cov(change, change, 3).df["data"], [np.nan, 5e-25, 1e-24, 1e-24, 1e-24]
    )


def test_ts_cov_requires_two_pairs() -> None:
    df: pl.DataFrame = pl.DataFrame({
        "datetime": list(range(6)),
        "vt_symbol": ["A"] * 6,
        "price": pl.Series([10_000, 10_001, 10_002, None, 10_004, 10_005], dtype=pl.Float32),
    })
    price: DataProxy = DataProxy(df)
    result: pl.Series = ts_cov(price, price, 2).df["data"]

    assert result.dtype == pl.Float64
    assert result.to_list() == [None, 0.5, 0.5, None, None, 0.5]


def test_ts_cov_rejects_duplicate_observations() -> None:
    df: pl.DataFrame = pl.DataFrame({
        "datetime": [1, 2],
        "vt_symbol": ["A", "A"],
        "value": [1.0, 2.0],
    })
    feature: DataProxy = DataProxy(df)
    repeated: DataProxy = DataProxy(pl.concat([df, df.head(1)]))

    with pytest.raises(pl.exceptions.ComputeError):
        ts_cov(feature, repeated, 2)
    with pytest.raises(pl.exceptions.ComputeError):
        ts_cov(repeated, feature, 2)


@pytest.mark.parametrize("dtype", [pl.Int16, pl.Int32, pl.Float32, pl.Float64])
def test_ts_rolling_dtype(dtype: type[pl.DataType]) -> None:
    df: pl.DataFrame = pl.DataFrame({
        "datetime": list(range(5)),
        "vt_symbol": ["A"] * 5,
        "flag": pl.Series([0, 1, 0, 1, 1], dtype=dtype),
    })
    feature: DataProxy = DataProxy(df)

    empty: DataProxy = DataProxy(df.head(0))
    for operator in (ts_mean, ts_std, ts_rank, ts_decay_linear):
        assert operator(feature, 2).df["data"].dtype == pl.Float64
        assert operator(empty, 2).df["data"].dtype == pl.Float64
    index_dtype = pl.Float64 if dtype == pl.Float32 else dtype
    for operator in (ts_argmax, ts_argmin):
        assert operator(feature, 2).df["data"].dtype == index_dtype
        assert operator(empty, 2).df["data"].dtype == index_dtype

    quantile: pl.Series = ts_quantile(feature, 2, 0.5).df["data"]
    assert quantile.dtype == pl.Float64
    np.testing.assert_allclose(quantile, [np.nan, 0.5, 0.5, 0.5, 1.0])
    np.testing.assert_allclose(ts_mean(feature, 3).df["data"], [0.0, 0.5, 1 / 3, 2 / 3, 2 / 3])
    np.testing.assert_allclose(ts_std(feature, 3).df["data"], np.sqrt([np.nan, 1 / 2, 1 / 3, 1 / 3, 1 / 3]))
    np.testing.assert_allclose(ts_rank(feature, 3).df["data"], [np.nan, np.nan, 0.5, 5 / 6, 5 / 6])
    np.testing.assert_allclose(ts_decay_linear(feature, 2).df["data"], [np.nan, 2 / 3, 1 / 3, 2 / 3, 1.0])


def test_float32_regression_preserves_small_price_changes() -> None:
    days = np.arange(60)
    prices = (100 + days * 0.01).astype(np.float32)
    df = pl.DataFrame({"datetime": days, "vt_symbol": ["A"] * len(days), "close": prices})

    result = calculate_by_expression(df, "ts_rsquare(close, 60)")["data"]
    expected = np.corrcoef(days, prices)[0, 1] ** 2
    assert result.dtype == pl.Float64
    assert result[-1] == pytest.approx(expected, abs=1e-8)


def test_ts_mean_comparison_expression() -> None:
    df: pl.DataFrame = pl.DataFrame({
        "datetime": list(range(5)),
        "vt_symbol": ["A"] * 5,
        "close": [10.0, 11.0, 10.5, 12.0, 11.5],
    })
    result: pl.DataFrame = calculate_by_expression(df, "ts_mean(close > ts_delay(close, 1), 3)")

    assert result["data"].dtype == pl.Float64
    np.testing.assert_allclose(result["data"].to_numpy(), [np.nan, 1.0, 0.5, 2 / 3, 1 / 3])
