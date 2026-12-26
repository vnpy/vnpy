from datetime import datetime

import numpy as np
import pandas as pd
import polars as pl
import pytest

from vnpy.alpha.dataset.cs_function import cs_mean, cs_rank, cs_scale, cs_std, cs_sum
from vnpy.alpha.dataset.utility import DataProxy


def make_cross_section_df(values: list[float | None]) -> pl.DataFrame:
    """Create a single-datetime cross-sectional dataset."""
    dt = datetime(2025, 1, 1)
    symbols = [f"s{i}" for i in range(len(values))]
    return pl.DataFrame(
        {
            "datetime": [dt] * len(values),
            "vt_symbol": symbols,
            "data": values,
        }
    )


def make_proxy(df: pl.DataFrame) -> DataProxy:
    """Build a DataProxy from a cross-sectional value column."""
    return DataProxy(df.select(["datetime", "vt_symbol", "data"]))


def expected_wq_rank(values: list[float | None]) -> np.ndarray:
    """WorldQuant reference: rank(method='min', pct=True)."""
    ranked: pd.Series = pd.Series(values, dtype="Float64").rank(method="min", pct=True)
    return ranked.to_numpy(dtype=float)


def assert_cs_rank(values: list[float | None]) -> None:
    """Assert cs_rank matches WorldQuant rank on one cross section."""
    df = make_cross_section_df(values)
    actual = cs_rank(make_proxy(df)).df.sort("vt_symbol")["data"].to_numpy()
    expected = expected_wq_rank(values)
    np.testing.assert_allclose(actual, expected, equal_nan=True)


def test_cs_rank_matches_worldquant() -> None:
    """Test cs_rank matches WorldQuant rank across representative cases."""
    assert_cs_rank([1.0, 2.0, 3.0, 4.0, 5.0])
    assert_cs_rank([10.0, 2.0, 7.0, 7.0, 1.0])
    assert_cs_rank([10.0, None, 7.0, None, 1.0])
    assert_cs_rank([10.0, np.nan, 7.0, np.nan, 1.0])
    assert_cs_rank([42.0])


def test_cs_scale_excludes_missing_values_by_datetime() -> None:
    """A missing signal must not invalidate other symbols in its cross section."""
    first = make_cross_section_df([3.0, np.nan, None, -1.0])
    second = make_cross_section_df([-2.0, 2.0, 0.0, None]).with_columns(
        pl.lit(datetime(2025, 1, 2)).alias("datetime")
    )
    df = pl.concat([first, second]).sort(["vt_symbol", "datetime"])

    actual = cs_scale(make_proxy(df)).df

    assert actual["datetime"].equals(df["datetime"])
    assert actual["vt_symbol"].equals(df["vt_symbol"])
    assert actual["data"].to_list() == [0.75, -0.5, None, 0.5, None, 0.0, -0.25, None]


def test_cs_scale_keeps_missing_values_when_the_sum_is_zero() -> None:
    """Zero signals remain zero without imputing a missing signal."""
    df = make_cross_section_df([0.0, None, 0.0])
    actual = cs_scale(make_proxy(df)).df

    assert actual["data"].to_list() == [0.0, None, 0.0]


@pytest.mark.parametrize(
    ("function", "expected"),
    [(cs_mean, 1.0), (cs_std, np.sqrt(8.0)), (cs_sum, 2.0)],
)
def test_cs_aggregations_skip_nan_values(function, expected: float) -> None:
    """A NaN signal must not invalidate its whole cross section."""
    df = make_cross_section_df([3.0, np.nan, None, -1.0])
    actual = function(make_proxy(df)).df

    np.testing.assert_allclose(actual["data"].to_numpy(), [expected] * 4)


@pytest.mark.parametrize("function", [cs_mean, cs_std, cs_sum])
def test_cs_aggregations_stay_missing_without_values(function) -> None:
    """A cross section with no values has no aggregate."""
    df = make_cross_section_df([np.nan, None])
    actual = function(make_proxy(df)).df

    assert actual["data"].to_list() == [None, None]
