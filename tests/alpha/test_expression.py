import math
from datetime import datetime
from unittest.mock import patch

import polars as pl
import pytest

from vnpy.alpha.dataset import ts_function
from vnpy.alpha.dataset.utility import calculate_by_expression


def sample_frame() -> pl.DataFrame:
    dates: list[datetime] = [
        datetime(2024, 1, 1),
        datetime(2024, 1, 2),
        datetime(2024, 1, 3),
    ]
    return pl.DataFrame(
        {
            "datetime": dates + dates,
            "vt_symbol": ["A", "A", "A", "B", "B", "B"],
            "close": [1.0, 3.0, 5.0, 4.0, 2.0, 8.0],
        }
    )


def data_values(frame: pl.DataFrame) -> list[float | None]:
    values: list[float | None] = []
    value: object
    for value in frame["data"].to_list():
        if value is None:
            values.append(None)
        else:
            values.append(float(value))
    return values


def assert_values(actual: list[float | None], expected: list[float | None]) -> None:
    assert len(actual) == len(expected)
    got: float | None
    want: float | None
    for got, want in zip(actual, expected, strict=True):
        if want is None:
            assert got is None
        else:
            assert got is not None
            assert math.isclose(got, want)


def test_delay_mean_and_rank_on_tiny_frame() -> None:
    frame: pl.DataFrame = sample_frame()

    delayed: pl.DataFrame = calculate_by_expression(frame, "ts_delay(close, 1)")
    averaged: pl.DataFrame = calculate_by_expression(frame, "ts_mean(close, 2)")
    ranked: pl.DataFrame = calculate_by_expression(frame, "cs_rank(close)")

    assert delayed["vt_symbol"].to_list() == ["A", "A", "A", "B", "B", "B"]
    assert_values(data_values(delayed), [None, 1.0, 3.0, None, 4.0, 2.0])
    assert_values(data_values(averaged), [1.0, 2.0, 4.0, 4.0, 3.0, 5.0])
    assert_values(data_values(ranked), [0.5, 1.0, 0.5, 1.0, 0.5, 1.0])


def test_argmax_and_argmin_skip_nan_like_polars() -> None:
    nan: float = float("nan")
    a_close: list[float | None] = [1.0, 3.0, nan, 3.0, 2.0, nan, nan, nan, -math.inf, 5.0]
    b_close: list[float | None] = [2.0, None, 1.0, 1.0, 4.0, 0.0, 7.0, 7.0, nan, 6.0]
    dates: list[datetime] = [datetime(2024, 1, day) for day in range(1, 11)]
    frame: pl.DataFrame = pl.DataFrame(
        {
            "datetime": dates + dates,
            "vt_symbol": ["A"] * 10 + ["B"] * 10,
            "close": a_close + b_close,
        }
    )

    argmax: pl.DataFrame = calculate_by_expression(frame, "ts_argmax(close, 3)")
    argmin: pl.DataFrame = calculate_by_expression(frame, "ts_argmin(close, 3)")

    # Expected values come from Polars Series.arg_max / arg_min on each window:
    # NaN is skipped, ties take the first position, an all-NaN window gives 1,
    # and a window with a null gives null.
    assert_values(
        data_values(argmax),
        [None, None, 2.0, 1.0, 2.0, 1.0, 1.0, 1.0, 3.0, 3.0,
         None, None, None, None, 3.0, 2.0, 3.0, 2.0, 1.0, 1.0],
    )
    assert_values(
        data_values(argmin),
        [None, None, 1.0, 1.0, 3.0, 2.0, 1.0, 1.0, 3.0, 2.0,
         None, None, None, None, 1.0, 3.0, 2.0, 1.0, 1.0, 3.0],
    )


@pytest.mark.parametrize("limit", [2, 6])
def test_arg_extremes_limit_block_size_without_splitting_windows(limit: int) -> None:
    frame: pl.DataFrame = pl.DataFrame({
        "datetime": list(range(9)),
        "vt_symbol": ["A"] * 9,
        "close": [None, 1.0, 1.0, math.nan, -math.inf, -math.inf, 4.0, 5.0, 2.0],
    })

    # A block must fit at least one window, even when the limit is smaller.
    with (
        patch.object(ts_function, "_ARG_EXTREME_BLOCK_ELEMENTS", limit),
        patch.object(
            ts_function, "_reduce_arg_extreme_block", wraps=ts_function._reduce_arg_extreme_block
        ) as block,
    ):
        maxima: pl.DataFrame = calculate_by_expression(frame, "ts_argmax(close, 3)")
        minima: pl.DataFrame = calculate_by_expression(frame, "ts_argmin(close, 3)")

    assert max(call.args[0].size for call in block.call_args_list) <= max(limit, 3)
    assert_values(data_values(maxima), [None, None, None, 1, 1, 2, 3, 3, 2])
    assert_values(data_values(minima), [None, None, None, 1, 3, 2, 1, 1, 3])


def test_decay_linear_weights_latest_value_most() -> None:
    frame: pl.DataFrame = sample_frame()

    decayed: pl.DataFrame = calculate_by_expression(frame, "ts_decay_linear(close, 2)")

    assert_values(data_values(decayed), [None, 7 / 3, 13 / 3, None, 8 / 3, 6.0])


def test_rolling_functions_keep_fractions_of_conditions() -> None:
    frame: pl.DataFrame = sample_frame()

    # close > 2 is 0, 1, 1 for A and 1, 0, 1 for B
    averaged: pl.DataFrame = calculate_by_expression(frame, "ts_mean(close > 2, 3)")
    deviated: pl.DataFrame = calculate_by_expression(frame, "ts_std(close > 2, 2)")
    decayed: pl.DataFrame = calculate_by_expression(frame, "ts_decay_linear(close > 2, 2)")

    assert_values(data_values(averaged), [0, 1 / 2, 2 / 3, 1, 1 / 2, 2 / 3])
    assert_values(data_values(deviated), [0, 1 / 2, 0, 0, 1 / 2, 1 / 2])
    assert_values(data_values(decayed), [None, 2 / 3, 1, None, 1 / 3, 2 / 3])


def test_alpha158_count_features_are_fractions() -> None:
    frame: pl.DataFrame = pl.DataFrame({
        "datetime": [datetime(2024, 1, day) for day in range(1, 7)],
        "vt_symbol": ["A"] * 6,
        "close": [10.0, 11.0, 12.0, 11.0, 13.0, 14.0],
    })

    up: pl.DataFrame = calculate_by_expression(frame, "ts_mean(close > ts_delay(close, 1), 5)")
    down: pl.DataFrame = calculate_by_expression(frame, "ts_mean(close < ts_delay(close, 1), 5)")

    assert data_values(up)[-1] == pytest.approx(0.8)
    assert data_values(down)[-1] == pytest.approx(0.2)
