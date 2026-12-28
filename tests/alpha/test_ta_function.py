from datetime import datetime, timedelta

import numpy as np
import polars as pl
import pytest

from vnpy.alpha.dataset.ta_function import ta_atr, ta_rsi, to_feature_df
from vnpy.alpha.dataset.utility import DataProxy


def make_interleaved_df() -> pl.DataFrame:
    """Create interleaved multi-symbol OHLC data for TA function tests."""
    dates = [datetime(2025, 1, 1) + timedelta(days=i) for i in range(6)]
    close_values = {
        "A.LOCAL": [10, 11, 12, 11, 13, 14],
        "B.LOCAL": [100, 98, 99, 97, 96, 101],
    }
    rows = []
    for i, dt in enumerate(dates):
        for symbol, closes in close_values.items():
            close = closes[i]
            rows.append(
                {
                    "datetime": dt,
                    "vt_symbol": symbol,
                    "high": close + 2,
                    "low": close - 2,
                    "close": close,
                }
            )
    return pl.DataFrame(rows)


def make_proxy(df: pl.DataFrame, column: str) -> DataProxy:
    """Build a DataProxy from a single value column."""
    return DataProxy(df.select(["datetime", "vt_symbol", column]))


def assert_array(actual: np.ndarray, expected: np.ndarray) -> None:
    """Assert that two arrays match, treating NaN as equal."""
    np.testing.assert_allclose(actual, expected, equal_nan=True)


def test_ta_rsi_by_contract() -> None:
    """Test ta_rsi by contract"""
    talib = pytest.importorskip("talib")
    df = make_interleaved_df()
    window = 2

    actual = ta_rsi(make_proxy(df, "close"), window).df["data"].to_numpy()

    pdf = df.to_pandas()
    expected = np.full(len(pdf), np.nan)
    for positions in pdf.groupby("vt_symbol", sort=False).indices.values():
        group = pdf.iloc[positions]
        expected[positions] = np.asarray(talib.RSI(group["close"], timeperiod=window))

    assert np.isnan(actual).sum() == 4
    assert_array(actual, expected)


def test_ta_atr_by_contract() -> None:
    """Test ta_atr by contract"""
    talib = pytest.importorskip("talib")
    df = make_interleaved_df()
    window = 2

    actual = ta_atr(
        make_proxy(df, "high"),
        make_proxy(df, "low"),
        make_proxy(df, "close"),
        window,
    ).df["data"].to_numpy()

    pdf = df.to_pandas()
    expected = np.full(len(pdf), np.nan)
    for positions in pdf.groupby("vt_symbol", sort=False).indices.values():
        group = pdf.iloc[positions]
        expected[positions] = np.asarray(
            talib.ATR(
                group["high"],
                group["low"],
                group["close"],
                timeperiod=window,
            )
        )

    assert np.isnan(actual).sum() == 4
    assert_array(actual, expected)


def test_ta_rsi_with_interior_nulls() -> None:
    """Interior nulls/NaNs must stay null without poisoning subsequent RSI values."""
    talib = pytest.importorskip("talib")
    window = 3
    dates = [datetime(2025, 1, 1) + timedelta(days=i) for i in range(9)]
    # Interleave a symbol with interior null & NaN and a clean symbol
    a_closes: list[float | None] = [10.0, 12.0, 11.0, 13.0, None, 15.0, float("nan"), 14.0, 17.0]
    b_closes: list[float | None] = [50.0, 52.0, 51.0, 53.0, 55.0, 54.0, 56.0, 58.0, 57.0]

    rows = []
    for i, dt in enumerate(dates):
        rows.append({"datetime": dt, "vt_symbol": "A.LOCAL", "close": a_closes[i]})
        rows.append({"datetime": dt, "vt_symbol": "B.LOCAL", "close": b_closes[i]})
    df = pl.DataFrame(rows)

    result_df = ta_rsi(make_proxy(df, "close"), window).df
    assert result_df.select(["datetime", "vt_symbol"]).equals(
        df.select(["datetime", "vt_symbol"])
    )

    # Check A.LOCAL: suspended bars remain None, valid bars match compacted talib.RSI
    a_actual = result_df.filter(pl.col("vt_symbol") == "A.LOCAL")["data"]
    assert a_actual[4] is None
    assert a_actual[6] is None

    a_valid_values = np.array([10.0, 12.0, 11.0, 13.0, 15.0, 14.0, 17.0], dtype=np.float64)
    a_expected = np.full(len(a_closes), np.nan, dtype=np.float64)
    a_expected[[0, 1, 2, 3, 5, 7, 8]] = talib.RSI(a_valid_values, timeperiod=window)
    assert_array(a_actual.to_numpy(), a_expected)
    assert np.isfinite(a_actual.to_numpy()[[3, 5, 7, 8]]).all()

    # Check B.LOCAL is unaffected
    b_actual = result_df.filter(pl.col("vt_symbol") == "B.LOCAL")["data"].to_numpy()
    b_expected = np.asarray(talib.RSI(np.array(b_closes, dtype=np.float64), timeperiod=window))
    assert_array(b_actual, b_expected)


def test_ta_atr_with_interior_and_partial_nulls() -> None:
    """Interior all-null and single-column-null bars must not poison subsequent ATR values."""
    talib = pytest.importorskip("talib")
    window = 3
    dates = [datetime(2025, 1, 1) + timedelta(days=i) for i in range(9)]
    # Bar 4: full suspension (all null); Bar 6: partial missing high (only high is null)
    highs: list[float | None] = [12.0, 14.0, 13.5, 16.0, None, 18.0, None, 19.0, 21.5]
    lows: list[float | None] = [9.0, 10.5, 10.0, 12.0, None, 14.0, 15.0, 15.5, 17.0]
    closes: list[float | None] = [11.0, 13.0, 11.5, 15.0, None, 17.0, 16.0, 18.0, 20.0]

    df = pl.DataFrame(
        {
            "datetime": dates,
            "vt_symbol": ["A.LOCAL"] * len(dates),
            "high": highs,
            "low": lows,
            "close": closes,
        }
    )

    result_df = ta_atr(
        make_proxy(df, "high"),
        make_proxy(df, "low"),
        make_proxy(df, "close"),
        window,
    ).df
    actual = result_df["data"]
    assert actual[4] is None
    assert actual[6] is None

    valid_idx = [0, 1, 2, 3, 5, 7, 8]
    expected = np.full(len(dates), np.nan, dtype=np.float64)
    expected[valid_idx] = talib.ATR(
        np.array([highs[i] for i in valid_idx], dtype=np.float64),
        np.array([lows[i] for i in valid_idx], dtype=np.float64),
        np.array([closes[i] for i in valid_idx], dtype=np.float64),
        timeperiod=window,
    )
    assert_array(actual.to_numpy(), expected)
    assert np.isfinite(actual.to_numpy()[[3, 5, 7, 8]]).all()


def test_ta_preserves_leading_and_trailing_nulls() -> None:
    """Leading/trailing nulls keep exact TA-Lib behavior when there are no interior nulls."""
    talib = pytest.importorskip("talib")
    window = 2
    dates = [datetime(2025, 1, 1) + timedelta(days=i) for i in range(8)]
    closes: list[float | None] = [None, None, 10.0, 12.0, 11.0, 14.0, 13.0, None]
    highs: list[float | None] = [None, 11.0, 12.0, 14.5, 13.0, 16.0, 15.0, None]
    lows: list[float | None] = [None, None, 8.5, 10.0, 9.5, 12.0, 11.0, None]

    df = pl.DataFrame(
        {
            "datetime": dates,
            "vt_symbol": ["A.LOCAL"] * len(dates),
            "high": highs,
            "low": lows,
            "close": closes,
        }
    )

    rsi_actual = ta_rsi(make_proxy(df, "close"), window).df["data"].to_numpy()
    rsi_expected = np.full(len(dates), np.nan, dtype=np.float64)
    rsi_expected[:7] = talib.RSI(
        np.array([np.nan, np.nan, 10.0, 12.0, 11.0, 14.0, 13.0], dtype=np.float64),
        timeperiod=window,
    )
    assert_array(rsi_actual, rsi_expected)

    atr_actual = ta_atr(
        make_proxy(df, "high"),
        make_proxy(df, "low"),
        make_proxy(df, "close"),
        window,
    ).df["data"].to_numpy()
    atr_expected = np.full(len(dates), np.nan, dtype=np.float64)
    atr_expected[:7] = talib.ATR(
        np.array([np.nan, 11.0, 12.0, 14.5, 13.0, 16.0, 15.0], dtype=np.float64),
        np.array([np.nan, np.nan, 8.5, 10.0, 9.5, 12.0, 11.0], dtype=np.float64),
        np.array([np.nan, np.nan, 10.0, 12.0, 11.0, 14.0, 13.0], dtype=np.float64),
        timeperiod=window,
    )
    assert_array(atr_actual, atr_expected)


def test_to_feature_df_stateful_indicator_and_empty_slices() -> None:
    """to_feature_df compacts finite rows, skips all-null symbols, and handles empty frames."""
    calls: list[int] = []

    def stateful_recursive_ema(values: np.ndarray, timeperiod: int) -> np.ndarray:
        """Stateful mock indicator that permanently poisons to NaN on any non-finite input."""
        calls.append(len(values))
        assert len(values) > 0, "func must not be called on empty valid slices"
        out = np.full(len(values), np.nan, dtype=np.float64)
        state = np.nan
        for i, v in enumerate(values):
            if not np.isfinite(v):
                state = np.nan
            elif i == 0:
                state = v
            else:
                state = (state * (timeperiod - 1) + v) / timeperiod
            out[i] = state
        return out

    dates = [datetime(2025, 1, 1) + timedelta(days=i) for i in range(5)]
    df = pl.DataFrame(
        {
            "datetime": [dt for dt in dates for _ in range(2)],
            "vt_symbol": ["A.LOCAL", "ALLNULL.LOCAL"] * 5,
            "x": [
                10.0, None,
                20.0, None,
                None, float("nan"),
                float("inf"), None,
                30.0, None,
            ],
        }
    )

    result_df = to_feature_df(df, 2, stateful_recursive_ema, "x")
    # Only A.LOCAL (3 finite rows) should be passed; ALLNULL.LOCAL must be skipped cleanly
    assert calls == [3]
    assert result_df.select(["datetime", "vt_symbol"]).equals(
        df.select(["datetime", "vt_symbol"])
    )

    a_values = result_df.filter(pl.col("vt_symbol") == "A.LOCAL")["data"].to_list()
    # EMA(timeperiod=2) on [10, 20, 30]: [10.0, 15.0, 22.5]
    assert a_values == [10.0, 15.0, None, None, 22.5]

    null_values = result_df.filter(pl.col("vt_symbol") == "ALLNULL.LOCAL")["data"].to_list()
    assert null_values == [None, None, None, None, None]

    # Empty DataFrame
    empty_df = df.head(0)
    empty_result = to_feature_df(empty_df, 2, stateful_recursive_ema, "x")
    assert empty_result.height == 0
    assert empty_result.columns == ["datetime", "vt_symbol", "data"]
    assert calls == [3]


def test_to_feature_df_multi_input_stateful_indicator() -> None:
    """Multi-column to_feature_df masks any row where any input column is non-finite."""

    def spread_running_mean(
        high: np.ndarray, low: np.ndarray, timeperiod: int
    ) -> np.ndarray:
        assert np.all(np.isfinite(high)) and np.all(np.isfinite(low))
        spread = high - low
        out = np.empty(len(spread), dtype=np.float64)
        state = spread[0]
        out[0] = state
        for i in range(1, len(spread)):
            state = (state * (timeperiod - 1) + spread[i]) / timeperiod
            out[i] = state
        return out

    dates = [datetime(2025, 1, 1) + timedelta(days=i) for i in range(4)]
    df = pl.DataFrame(
        {
            "datetime": dates,
            "vt_symbol": ["A.LOCAL"] * 4,
            "high": [12.0, None, 16.0, 20.0],
            "low": [10.0, 11.0, float("-inf"), 14.0],
        }
    )

    result_df = to_feature_df(df, 2, spread_running_mean, "high", "low")
    # Valid rows: index 0 (spread=2.0) and index 3 (spread=6.0) -> [2.0, None, None, 4.0]
    assert result_df["data"].to_list() == [2.0, None, None, 4.0]
