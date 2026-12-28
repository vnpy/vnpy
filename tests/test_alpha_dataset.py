from datetime import datetime, timedelta

import numpy as np
import polars as pl
import pytest

from vnpy.alpha.dataset.math_function import greater, less, pow2, quesval, quesval2
from vnpy.alpha.dataset.ta_function import ta_atr
from vnpy.alpha.dataset.ts_function import ts_greater, ts_less
from vnpy.alpha.dataset.utility import DataProxy


KEYS: list[str] = ["datetime", "vt_symbol"]


def make_interleaved_df() -> pl.DataFrame:
    """Create a deterministic multi-symbol, multi-day DataFrame."""
    dates: list[datetime] = [datetime(2025, 1, 1) + timedelta(days=i) for i in range(5)]
    return pl.DataFrame(
        {
            "datetime": [dt for dt in dates for _ in range(2)],
            "vt_symbol": ["A.LOCAL", "B.LOCAL"] * 5,
            "a": [10.0, 100.0, 12.0, 98.0, 11.0, 102.0, 13.0, 99.0, 14.0, 105.0],
            "b": [9.0, 101.0, 13.0, 97.0, 10.0, 103.0, 14.0, 96.0, 15.0, 104.0],
            "c": [8.0, 99.0, 11.0, 96.0, 9.0, 101.0, 12.0, 95.0, 13.0, 102.0],
            "high": [12.0, 104.0, 14.0, 102.0, 13.0, 106.0, 15.0, 103.0, 16.0, 108.0],
            "low": [8.0, 96.0, 10.0, 94.0, 9.0, 98.0, 11.0, 95.0, 12.0, 100.0],
            "close": [10.0, 100.0, 12.0, 98.0, 11.0, 102.0, 13.0, 99.0, 14.0, 105.0],
        }
    )


def make_proxy(df: pl.DataFrame, column: str) -> DataProxy:
    """Build a DataProxy from a single value column."""
    return DataProxy(df.select(*KEYS, column))


@pytest.mark.parametrize("func", [less, ts_less])
def test_less_operators_preserve_left_order_and_keys(func: object) -> None:
    """less and ts_less should preserve left row order and keep missing-RHS rows."""
    df: pl.DataFrame = make_interleaved_df()
    missing_dt: datetime = datetime(2025, 1, 3)

    pa: DataProxy = make_proxy(df, "a")
    pb_aligned: DataProxy = make_proxy(df, "b")
    pb_reversed: DataProxy = make_proxy(df.reverse(), "b")
    pb_missing: DataProxy = make_proxy(df.filter(pl.col("datetime") != missing_dt).reverse(), "b")

    assert callable(func)
    expected: DataProxy = func(pa, pb_aligned)
    reordered: DataProxy = func(pa, pb_reversed)

    assert reordered.df.select(KEYS).equals(pa.df.select(KEYS))
    assert reordered.df["data"].to_list() == expected.df["data"].to_list()

    with_missing: DataProxy = func(pa, pb_missing)
    assert with_missing.df.select(KEYS).equals(pa.df.select(KEYS))
    assert with_missing.df["data"].to_list() == [
        9.0, 100.0,
        12.0, 97.0,
        11.0, 102.0,
        13.0, 96.0,
        14.0, 104.0,
    ]


@pytest.mark.parametrize("func", [greater, ts_greater])
def test_greater_operators_preserve_left_order_and_keys(func: object) -> None:
    """greater and ts_greater should preserve left row order and keep missing-RHS rows."""
    df: pl.DataFrame = make_interleaved_df()
    missing_dt: datetime = datetime(2025, 1, 3)

    pa: DataProxy = make_proxy(df, "a")
    pb_aligned: DataProxy = make_proxy(df, "b")
    pb_reversed: DataProxy = make_proxy(df.reverse(), "b")
    pb_missing: DataProxy = make_proxy(df.filter(pl.col("datetime") != missing_dt).reverse(), "b")

    assert callable(func)
    expected: DataProxy = func(pa, pb_aligned)
    reordered: DataProxy = func(pa, pb_reversed)

    assert reordered.df.select(KEYS).equals(pa.df.select(KEYS))
    assert reordered.df["data"].to_list() == expected.df["data"].to_list()

    with_missing: DataProxy = func(pa, pb_missing)
    assert with_missing.df.select(KEYS).equals(pa.df.select(KEYS))
    assert with_missing.df["data"].to_list() == [
        10.0, 101.0,
        13.0, 98.0,
        11.0, 102.0,
        14.0, 99.0,
        15.0, 105.0,
    ]


def test_quesval_preserves_left_order_and_keys() -> None:
    """quesval should preserve feature1 order and not drop rows missing in branches."""
    df: pl.DataFrame = make_interleaved_df()
    missing_dt: datetime = datetime(2025, 1, 4)

    pa: DataProxy = make_proxy(df, "a")
    pb_rev: DataProxy = make_proxy(df.reverse(), "b")
    pc_missing_rev: DataProxy = make_proxy(df.filter(pl.col("datetime") != missing_dt).reverse(), "c")

    # Condition: 50.0 < a -> False for A.LOCAL (uses c), True for B.LOCAL (uses b).
    result: DataProxy = quesval(50.0, pa, pb_rev, pc_missing_rev)

    assert result.df.select(KEYS).equals(pa.df.select(KEYS))
    assert result.df["data"].to_list() == [
        8.0, 101.0,
        11.0, 97.0,
        9.0, 103.0,
        None, 96.0,
        13.0, 104.0,
    ]


def test_quesval2_preserves_left_order_and_keys() -> None:
    """quesval2 should preserve threshold order and align all reordered/missing inputs."""
    df: pl.DataFrame = make_interleaved_df()
    missing_true_dt: datetime = datetime(2025, 1, 2)
    missing_false_dt: datetime = datetime(2025, 1, 4)

    threshold: DataProxy = make_proxy(df, "a")
    feature1_rev: DataProxy = make_proxy(df.reverse(), "b")
    feature2_missing: DataProxy = make_proxy(
        df.filter(pl.col("datetime") != missing_true_dt).reverse(), "c"
    )
    feature3_missing: DataProxy = make_proxy(
        df.filter(pl.col("datetime") != missing_false_dt).reverse(), "high"
    )

    # Condition: a < b -> [F, T, T, F, F, T, T, F, T, F]
    result: DataProxy = quesval2(threshold, feature1_rev, feature2_missing, feature3_missing)

    assert result.df.select(KEYS).equals(threshold.df.select(KEYS))
    assert result.df["data"].to_list() == [
        12.0, 99.0,
        None, 102.0,
        13.0, 101.0,
        12.0, None,
        13.0, 108.0,
    ]


def test_pow2_preserves_left_order_with_reordered_and_missing_exponent() -> None:
    """pow2 should preserve base order even when exponent is reordered or missing keys."""
    dates: list[datetime] = [datetime(2025, 1, 1) + timedelta(days=i) for i in range(3)]
    df: pl.DataFrame = pl.DataFrame(
        {
            "datetime": [dt for dt in dates for _ in range(2)],
            "vt_symbol": ["A.LOCAL", "B.LOCAL"] * 3,
            "base": [2.0, 3.0, 4.0, 5.0, 6.0, 7.0],
            "exp": [3.0, 2.0, 1.0, 2.0, 2.0, 1.0],
        }
    )
    base: DataProxy = make_proxy(df, "base")
    exp_missing_rev: DataProxy = make_proxy(
        df.filter(pl.col("datetime") != dates[1]).reverse(), "exp"
    )

    result: DataProxy = pow2(base, exp_missing_rev)

    assert result.df.select(KEYS).equals(base.df.select(KEYS))
    assert result.df["data"].to_list() == [8.0, 9.0, 0.0, 0.0, 36.0, 7.0]


def test_ta_atr_preserves_left_order_and_values_with_reordered_and_missing_inputs() -> None:
    """ta_atr should match aligned ATR when inputs are reordered and keep keys when missing."""
    df: pl.DataFrame = make_interleaved_df()
    window: int = 2

    high: DataProxy = make_proxy(df, "high")
    low: DataProxy = make_proxy(df, "low")
    close: DataProxy = make_proxy(df, "close")

    expected: DataProxy = ta_atr(high, low, close, window)

    low_rev: DataProxy = make_proxy(df.reverse(), "low")
    close_sorted: DataProxy = make_proxy(df.sort(["vt_symbol", "datetime"], descending=[True, False]), "close")
    reordered: DataProxy = ta_atr(high, low_rev, close_sorted, window)

    assert reordered.df.select(KEYS).equals(high.df.select(KEYS))
    np.testing.assert_allclose(
        reordered.df["data"].to_numpy(),
        expected.df["data"].to_numpy(),
        equal_nan=True,
    )

    missing_dt: datetime = datetime(2025, 1, 3)
    close_missing: DataProxy = make_proxy(df.filter(pl.col("datetime") != missing_dt).reverse(), "close")
    with_missing: DataProxy = ta_atr(high, low_rev, close_missing, window)

    assert with_missing.df.select(KEYS).equals(high.df.select(KEYS))
    assert with_missing.df.height == high.df.height


def test_dataproxy_arithmetic_aligns_reordered_and_missing_keys() -> None:
    """DataProxy arithmetic operators should align by (datetime, vt_symbol) when keys differ."""
    df: pl.DataFrame = make_interleaved_df()
    missing_dt: datetime = datetime(2025, 1, 3)

    pa: DataProxy = make_proxy(df, "a")
    pb_aligned: DataProxy = make_proxy(df, "b")
    pb_rev: DataProxy = make_proxy(df.reverse(), "b")
    pb_missing: DataProxy = make_proxy(df.filter(pl.col("datetime") != missing_dt).reverse(), "b")

    ops = [
        lambda x, y: x + y,
        lambda x, y: x - y,
        lambda x, y: x * y,
        lambda x, y: x / y,
        lambda x, y: x // y,
        lambda x, y: x % y,
        lambda x, y: x**y,
        lambda x, y: x.__radd__(y),
        lambda x, y: x.__rsub__(y),
        lambda x, y: x.__rmul__(y),
        lambda x, y: x.__rtruediv__(y),
    ]

    for op in ops:
        expected: DataProxy = op(pa, pb_aligned)
        actual_rev: DataProxy = op(pa, pb_rev)
        assert actual_rev.df.select(KEYS).equals(pa.df.select(KEYS))
        np.testing.assert_allclose(actual_rev.df["data"].to_numpy(), expected.df["data"].to_numpy())

        actual_missing: DataProxy = op(pa, pb_missing)
        assert actual_missing.df.select(KEYS).equals(pa.df.select(KEYS))
        # Rows 4 and 5 correspond to missing_dt (2025-01-03).
        assert actual_missing.df["data"][4] is None
        assert actual_missing.df["data"][5] is None
        for idx in [0, 1, 2, 3, 6, 7, 8, 9]:
            np.testing.assert_allclose(actual_missing.df["data"][idx], expected.df["data"][idx])


def test_dataproxy_comparisons_align_reordered_and_missing_keys() -> None:
    """DataProxy comparison operators should align by (datetime, vt_symbol) when keys differ."""
    df: pl.DataFrame = make_interleaved_df()
    missing_dt: datetime = datetime(2025, 1, 3)

    pa: DataProxy = make_proxy(df, "a")
    pb_aligned: DataProxy = make_proxy(df, "b")
    pb_rev: DataProxy = make_proxy(df.reverse(), "b")
    pb_missing: DataProxy = make_proxy(df.filter(pl.col("datetime") != missing_dt).reverse(), "b")

    ops = [
        lambda x, y: x > y,
        lambda x, y: x >= y,
        lambda x, y: x < y,
        lambda x, y: x <= y,
        lambda x, y: x == y,
        lambda x, y: x != y,
    ]

    for op in ops:
        expected: DataProxy = op(pa, pb_aligned)
        actual_rev: DataProxy = op(pa, pb_rev)
        assert actual_rev.df.select(KEYS).equals(pa.df.select(KEYS))
        assert actual_rev.df["data"].dtype == pl.Int32
        assert actual_rev.df["data"].to_list() == expected.df["data"].to_list()

        actual_missing: DataProxy = op(pa, pb_missing)
        assert actual_missing.df.select(KEYS).equals(pa.df.select(KEYS))
        assert actual_missing.df["data"].dtype == pl.Int32
        assert actual_missing.df["data"][4] is None
        assert actual_missing.df["data"][5] is None
        for idx in [0, 1, 2, 3, 6, 7, 8, 9]:
            assert actual_missing.df["data"][idx] == expected.df["data"][idx]


def test_dataproxy_alignment_rejects_duplicate_rhs_keys() -> None:
    """Aligning against a right-hand DataProxy with duplicate keys should raise."""
    df: pl.DataFrame = pl.DataFrame(
        {
            "datetime": [datetime(2025, 1, 1), datetime(2025, 1, 2)],
            "vt_symbol": ["A.LOCAL", "A.LOCAL"],
            "value": [1.0, 2.0],
        }
    )
    left: DataProxy = DataProxy(df)
    right_dup: DataProxy = DataProxy(pl.concat([df, df.head(1)]))

    with pytest.raises(pl.exceptions.ComputeError):
        _ = left + right_dup


def test_chained_join_operators_and_dataproxy_arithmetic() -> None:
    """Chaining join-based operators with DataProxy arithmetic should preserve alignment."""
    df: pl.DataFrame = make_interleaved_df()
    missing_dt: datetime = datetime(2025, 1, 3)

    pa: DataProxy = make_proxy(df, "a")
    pb_missing_rev: DataProxy = make_proxy(df.filter(pl.col("datetime") != missing_dt).reverse(), "b")
    pc_rev: DataProxy = make_proxy(df.reverse(), "c")

    combined: DataProxy = less(pa, pb_missing_rev) + greater(pa, pc_rev)
    assert combined.df.select(KEYS).equals(pa.df.select(KEYS))
    assert combined.df["data"].to_list() == [
        19.0, 200.0,
        24.0, 195.0,
        22.0, 204.0,
        26.0, 195.0,
        28.0, 209.0,
    ]
