from datetime import datetime

import numpy as np
import polars as pl

from vnpy.alpha.dataset.math_function import sign
from vnpy.alpha.dataset.utility import DataProxy, calculate_by_expression


def test_sign_keeps_missing_values_missing() -> None:
    """NaN and null inputs must not become a +1 or 0 signal."""
    df = pl.DataFrame(
        {
            "datetime": [datetime(2024, 1, 2)] * 5,
            "vt_symbol": ["A", "B", "C", "D", "E"],
            "data": [2.5, -0.5, 0.0, float("nan"), None],
        },
        schema={"datetime": pl.Datetime, "vt_symbol": pl.String, "data": pl.Float64},
    )

    result = sign(DataProxy(df)).df["data"].to_list()

    assert result[:3] == [1, -1, 0]
    assert np.isnan(result[3])
    assert result[4] is None


def test_sign_of_suspended_bar_does_not_shift_cross_section_rank() -> None:
    """A suspended bar (NaN prices) must not take part in cs_rank via sign."""
    nan = float("nan")
    d1, d2 = datetime(2024, 1, 2), datetime(2024, 1, 3)
    df = pl.DataFrame(
        {
            "datetime": [d1, d1, d1, d2, d2, d2],
            "vt_symbol": ["A", "B", "C", "A", "B", "C"],
            "close": [10.0, 10.0, 10.0, nan, 9.0, 11.0],
        }
    )

    result = (
        calculate_by_expression(df, "cs_rank(sign(close - ts_delay(close, 1)))")
        .filter(pl.col("datetime") == d2)
        .sort("vt_symbol")
    )

    values = result["data"].to_list()
    assert values[0] is None or np.isnan(values[0])
    assert values[1:] == [0.5, 1.0]
