from datetime import datetime, timedelta

import numpy as np
import polars as pl
import pytest

from vnpy.alpha.dataset.ts_function import ts_cov, ts_quantile
from vnpy.alpha.dataset.utility import DataProxy, calculate_by_expression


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
    np.testing.assert_allclose(result["data"].to_numpy(), [np.nan, np.nan, 0, -1.5, 0, -1.5])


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

    # The two complete pairs are (10, 1) and (12, 5), with population covariance 2.
    np.testing.assert_allclose(result["data"].to_numpy(), [np.nan, np.nan, 2])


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
    assert result["data"].to_list() == [None, None, 2.0, None, None, None, 0.5]
    assert ts_cov(x, y, 1).df["data"].to_list() == [0.0, None, 0.0, None, None, 0.0, 0.0]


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

    np.testing.assert_allclose(ts_cov(price, price, 3).df["data"], [np.nan, 0.25, 2 / 3, 2 / 3, 2 / 3])
    np.testing.assert_allclose(
        ts_cov(change, change, 3).df["data"], [np.nan, 2.5e-25, 2e-24 / 3, 2e-24 / 3, 2e-24 / 3]
    )


def test_ts_cov_requires_two_pairs_in_nontrivial_windows() -> None:
    df: pl.DataFrame = pl.DataFrame({
        "datetime": list(range(6)),
        "vt_symbol": ["A"] * 6,
        "price": pl.Series([10_000, 10_001, 10_002, None, 10_004, 10_005], dtype=pl.Float32),
    })
    price: DataProxy = DataProxy(df)
    result: pl.Series = ts_cov(price, price, 2).df["data"]

    assert result.dtype == pl.Float32
    assert result.to_list() == [None, 0.25, 0.25, None, None, 0.25]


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


@pytest.mark.parametrize("dtype", [pl.Int64, pl.Int32])
def test_ts_quantile_preserves_fractional_values_for_integer_inputs(
    dtype: pl.DataType,
) -> None:
    dates = [datetime(2025, 1, 1) + timedelta(days=i) for i in range(4)]
    df: pl.DataFrame = pl.DataFrame({
        "datetime": dates + dates,
        "vt_symbol": ["A.LOCAL"] * 4 + ["B.LOCAL"] * 4,
        "volume": pl.Series([1, 2, 3, 4, 0, 1, 0, 1], dtype=dtype),
    })
    feature: DataProxy = DataProxy(df)

    median: pl.Series = ts_quantile(feature, 2, 0.5).df["data"]
    assert median.dtype == pl.Float64
    np.testing.assert_allclose(
        median.to_numpy(),
        [np.nan, 1.5, 2.5, 3.5, np.nan, 0.5, 0.5, 0.5],
    )

    q25: pl.Series = ts_quantile(feature, 4, 0.25).df["data"]
    assert q25.dtype == pl.Float64
    np.testing.assert_allclose(
        q25.to_numpy(),
        [np.nan, np.nan, np.nan, 1.75, np.nan, np.nan, np.nan, 0.0],
    )

    q80: pl.Series = calculate_by_expression(df, "ts_quantile(volume, 2, 0.8)")["data"]
    assert q80.dtype == pl.Float64
    np.testing.assert_allclose(
        q80.to_numpy(),
        [np.nan, 1.8, 2.8, 3.8, np.nan, 0.8, 0.8, 0.8],
    )


@pytest.mark.parametrize("dtype", [pl.Float64, pl.Float32])
def test_ts_quantile_preserves_float_dtypes(dtype: pl.DataType) -> None:
    df: pl.DataFrame = pl.DataFrame({
        "datetime": [datetime(2025, 1, 1) + timedelta(days=i) for i in range(4)],
        "vt_symbol": ["A.LOCAL"] * 4,
        "price": pl.Series([1.0, 2.0, 3.0, 4.0], dtype=dtype),
    })
    feature: DataProxy = DataProxy(df)

    median: pl.Series = ts_quantile(feature, 2, 0.5).df["data"]
    assert median.dtype == dtype
    np.testing.assert_allclose(median.to_numpy(), [np.nan, 1.5, 2.5, 3.5])

    q25: pl.Series = ts_quantile(feature, 4, 0.25).df["data"]
    assert q25.dtype == dtype
    np.testing.assert_allclose(q25.to_numpy(), [np.nan, np.nan, np.nan, 1.75])
