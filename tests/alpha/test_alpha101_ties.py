from datetime import datetime, timedelta

import polars as pl
import pytest

from vnpy.alpha.dataset.datasets.alpha_101 import Alpha101
from vnpy.alpha.dataset.utility import calculate_by_expression


def make_frame(closes: dict[str, list[float]]) -> pl.DataFrame:
    rows: dict[str, list] = {"datetime": [], "vt_symbol": [], "close": []}
    for vt_symbol, values in closes.items():
        rows["datetime"] += [datetime(2024, 1, 1) + timedelta(days=i) for i in range(len(values))]
        rows["vt_symbol"] += [vt_symbol] * len(values)
        rows["close"] += values

    return pl.DataFrame(rows).with_columns(
        open=pl.col("close"),
        high=pl.col("close"),
        low=pl.col("close"),
        volume=pl.lit(1.0),
        vwap=pl.col("close"),
    )


def last_values(df: pl.DataFrame, name: str) -> dict[str, float]:
    period: tuple[str, str] = ("2024-01-01", "2024-12-31")
    dataset: Alpha101 = Alpha101(df, period, period, period)
    expression = dataset.feature_expressions[name]
    assert isinstance(expression, str)

    result: pl.DataFrame = calculate_by_expression(df, expression)
    last: pl.DataFrame = result.group_by("vt_symbol").agg(pl.col("data").sort_by("datetime").last())
    return dict(last.iter_rows())


def test_alpha1_uses_close_on_zero_return() -> None:
    # (returns < 0) ? stddev(returns, 20) : close, so a flat day takes the close.
    # A's last five closes are 11, 10, 9, 9, 9: the maximum is on the flat days (position 4),
    # after C's maximum (position 3), so A ranks above C.
    df: pl.DataFrame = make_frame({
        "A": [10.0, 12.0, 11.0, 10.0, 9.0, 9.0, 9.0],
        "C": [10.0, 10.0, 10.0, 10.0, 13.0, 12.0, 12.0],
    })

    values: dict[str, float] = last_values(df, "alpha1")

    assert values["A"] > values["C"]


def test_alpha9_when_max_change_is_zero() -> None:
    # ts_max(delta(close, 1), 5) is 0, not < 0, so the result is -1 * delta(close, 1).
    df: pl.DataFrame = make_frame({"A": [10.0, 10.0, 9.0, 8.0, 7.0, 6.0]})

    assert last_values(df, "alpha9")["A"] == 1.0


@pytest.mark.parametrize(
    ("name", "closes"),
    [
        # x == 0 is not < 0
        ("alpha46", [10.0] * 21),
        # x == -0.1 is not < -0.1
        ("alpha49", [10.0] + [11.0] * 20),
        # x == -0.05 is not < -0.05
        ("alpha51", [10.0] + [10.5] * 20),
    ],
)
def test_threshold_tie_takes_price_change(name: str, closes: list[float]) -> None:
    df: pl.DataFrame = make_frame({"A": closes})

    assert last_values(df, name)["A"] == 0.0


def test_alpha21_volume_ratio_of_one() -> None:
    # (1 < volume / adv20) || (volume / adv20 == 1) ? 1 : -1
    df: pl.DataFrame = make_frame({"A": [10.0] * 20})

    assert last_values(df, "alpha21")["A"] == 1.0
