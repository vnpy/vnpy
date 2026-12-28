from datetime import datetime
from functools import partial

import numpy as np
import pandas as pd
import polars as pl

from vnpy.alpha.dataset.processor import (
    process_cs_norm,
    process_cs_rank_norm,
    process_drop_na,
    process_fill_na,
    process_replace_inf,
)
from vnpy.alpha.dataset.template import AlphaDataset


DATES: list[datetime] = [datetime(2025, 1, 2), datetime(2025, 1, 3), datetime(2025, 1, 6)]


def make_panel(values: dict[str, list[float | None]]) -> pl.DataFrame:
    """Create a datetime x symbol panel with one feature column and a label."""
    rows: dict[str, list] = {"datetime": [], "vt_symbol": [], "feature": [], "label": []}
    for vt_symbol, feature_values in values.items():
        for dt, value in zip(DATES, feature_values, strict=True):
            rows["datetime"].append(dt)
            rows["vt_symbol"].append(vt_symbol)
            rows["feature"].append(value)
            rows["label"].append(0.0)
    return pl.DataFrame(rows)


def test_replace_inf_uses_only_the_same_datetime() -> None:
    """An infinite value never takes a value from a later datetime."""
    df = make_panel({
        "a": [1.0, np.inf, 100.0],
        "b": [2.0, 4.0, 6.0],
        "c": [3.0, 8.0, -np.inf],
    })

    result = process_replace_inf(df).sort("vt_symbol", "datetime")

    # 2025-01-03: finite values are 4 and 8; 2025-01-06: 100 and 6
    assert result["feature"].to_list() == [1.0, 6.0, 100.0, 2.0, 4.0, 6.0, 3.0, 8.0, 53.0]


def test_replace_inf_ignores_nan_in_the_mean() -> None:
    """NaN is neither replaced nor counted in the mean."""
    df = make_panel({
        "a": [np.inf, 1.0, 1.0],
        "b": [np.nan, 1.0, 1.0],
        "c": [5.0, 1.0, 1.0],
    })

    result = process_replace_inf(df).sort("vt_symbol", "datetime")["feature"].to_numpy()

    np.testing.assert_allclose(result[[0, 3, 6]], [5.0, np.nan, 5.0], equal_nan=True)


def test_cs_rank_norm_ranks_among_non_missing_values() -> None:
    """Missing values do not count in the size of the cross section."""
    values: dict[str, list[float | None]] = {
        "a": [1.0, 1.0, 3.0],
        "b": [2.0, None, 1.0],
        "c": [None, None, 2.0],
        "d": [None, 2.0, 2.0],
    }

    result = process_cs_rank_norm(make_panel(values), ["feature"]).sort("datetime", "vt_symbol")

    # qlib CSRankNorm: (rank(pct=True) - 0.5) * 3.46 within each datetime
    for i, dt in enumerate(DATES):
        day_values = pd.Series([values[vt_symbol][i] for vt_symbol in sorted(values)], dtype=float)
        expected = ((day_values.rank(pct=True) - 0.5) * 3.46).to_numpy()
        actual = result.filter(pl.col("datetime") == dt)["feature"].to_numpy()
        np.testing.assert_allclose(actual, expected, equal_nan=True)


def test_replace_inf_preserves_prefix_and_uses_each_column_separately() -> None:
    df = make_panel({
        "a": [np.inf, -np.inf, 100.0],
        "b": [5.0, None, 200.0],
    }).with_columns(label=pl.Series([1.0, np.inf, 3.0, np.inf, 9.0, 4.0]))

    result = process_replace_inf(df)
    prefix = pl.col("datetime") < DATES[-1]
    assert result.filter(prefix).equals(process_replace_inf(df.filter(prefix)))
    assert result["feature"].to_list() == [5.0, None, 100.0, 5.0, None, 200.0]
    assert result["label"].to_list() == [1.0, 9.0, 3.0, 1.0, 9.0, 4.0]


def test_rank_norm_counts_valid_samples_per_column() -> None:
    df = make_panel({
        "a": [1.0, None, 2.0],
        "b": [2.0, np.nan, 2.0],
    }).with_columns(other=pl.Series([None, 4.0, 5.0, 1.0, None, 6.0]))

    result = process_cs_rank_norm(df, ["feature", "other"])
    assert result["feature"].to_list() == [0.0, None, 0.865, 1.73, None, 0.865]
    assert result["other"].to_list() == [None, 1.73, 0.0, 1.73, None, 1.73]
    assert result["label"].equals(df["label"])


def test_append_fill_na_without_label_allows_dropping_missing_labels() -> None:
    df = pl.DataFrame({
        "datetime": [
            datetime(2025, 1, 2),
            datetime(2025, 1, 2),
            datetime(2025, 1, 2),
            datetime(2025, 1, 3),
            datetime(2025, 1, 3),
        ],
        "vt_symbol": ["a", "b", "c", "a", "b"],
        "feature": [1.0, None, 3.0, 4.0, 5.0],
        "label": [0.0, 2.0, np.nan, 1.0, None],
    })
    period = ("2025-01-02", "2025-01-03")
    dataset = AlphaDataset(df, period, period, period)
    dataset.raw_df = df
    dataset.infer_df = df
    dataset.learn_df = df

    dataset.add_processor("infer", partial(process_fill_na, fill_value=0, fill_label=False))
    dataset.add_processor("learn", partial(process_drop_na, names=["label"]))
    dataset.add_processor("learn", partial(process_cs_norm, names=["label"], method="zscore"))
    dataset.add_processor("learn", partial(process_drop_na, names=["label"]))

    dataset.process_data()

    # Infer rows stay intact with missing features filled, while missing labels remain untouched.
    assert len(dataset.infer_df) == 5
    assert dataset.infer_df["feature"].to_list() == [1.0, 0.0, 3.0, 4.0, 5.0]
    assert np.isnan(dataset.infer_df["label"][2])
    assert dataset.infer_df["label"][4] is None

    # Learn drops missing labels and single-sample degenerate z-score days, keeping real zero labels.
    assert dataset.learn_df.select(["datetime", "vt_symbol"]).to_dicts() == [
        {"datetime": datetime(2025, 1, 2), "vt_symbol": "a"},
        {"datetime": datetime(2025, 1, 2), "vt_symbol": "b"},
    ]
    assert np.all(np.isfinite(dataset.learn_df["label"].to_numpy()))


def test_drop_na_after_cs_zscore_removes_constant_cross_section() -> None:
    df = pl.DataFrame({
        "datetime": [
            datetime(2025, 1, 2),
            datetime(2025, 1, 2),
            datetime(2025, 1, 3),
            datetime(2025, 1, 3),
        ],
        "vt_symbol": ["a", "b", "a", "b"],
        "feature": [1.0, 2.0, 3.0, 4.0],
        "label": [1.0, 3.0, 5.0, 5.0],
    })

    normed = process_cs_norm(df, method="zscore", names=["label"])
    cleaned = process_drop_na(normed, names=["label"])

    assert cleaned["datetime"].to_list() == [datetime(2025, 1, 2), datetime(2025, 1, 2)]
    assert np.all(np.isfinite(cleaned["label"].to_numpy()))


def test_cs_norm_robust_zero_mad_all_equal() -> None:
    """All-equal and single-asset cross-sections map to 0.0 without NaN."""
    df = pl.DataFrame({
        "datetime": [
            datetime(2025, 1, 2),
            datetime(2025, 1, 2),
            datetime(2025, 1, 2),
            datetime(2025, 1, 2),
            datetime(2025, 1, 3),
        ],
        "vt_symbol": ["a", "b", "c", "d", "a"],
        "feature": [5.0, 5.0, 5.0, 5.0, 7.0],
        "label": [1.0, 2.0, 3.0, 4.0, 5.0],
    })

    result = process_cs_norm(df, method="robust", names=["feature"])

    assert result["feature"].to_list() == [0.0, 0.0, 0.0, 0.0, 0.0]
    assert result["label"].equals(df["label"])


def test_cs_norm_robust_zero_mad_majority_equal() -> None:
    """Cross-sections where >50% share the median map median entries to 0.0 and outliers to +/-3.0."""
    df = pl.DataFrame({
        "datetime": [
            datetime(2025, 1, 2),
            datetime(2025, 1, 2),
            datetime(2025, 1, 2),
            datetime(2025, 1, 2),
            datetime(2025, 1, 2),
            datetime(2025, 1, 3),
            datetime(2025, 1, 3),
            datetime(2025, 1, 3),
            datetime(2025, 1, 3),
            datetime(2025, 1, 3),
            datetime(2025, 1, 3),
        ],
        "vt_symbol": ["a", "b", "c", "d", "e", "a", "b", "c", "d", "e", "f"],
        "feature": [0.0, 0.0, 0.0, 1.0, -2.0, 5.0, 5.0, 5.0, 8.0, None, np.nan],
        "label": [0.0] * 11,
    })

    result = process_cs_norm(df, method="robust", names=["feature"])

    assert result["feature"].to_list() == [
        0.0, 0.0, 0.0, 3.0, -3.0,
        0.0, 0.0, 0.0, 3.0, None, None,
    ]


def test_cs_norm_robust_nonzero_mad_preserves_exact_values() -> None:
    """Non-zero MAD cross-sections keep exact (x - median) / mad / 1.4826 values clipped to [-3, 3]."""
    df = pl.DataFrame({
        "datetime": [
            datetime(2025, 1, 2),
            datetime(2025, 1, 2),
            datetime(2025, 1, 2),
            datetime(2025, 1, 2),
            datetime(2025, 1, 2),
            datetime(2025, 1, 3),
            datetime(2025, 1, 3),
            datetime(2025, 1, 3),
        ],
        "vt_symbol": ["a", "b", "c", "d", "e", "a", "b", "c"],
        "feature": [1.0, 2.0, 3.0, 4.0, 100.0, 0.0, 1e-13, 2e-13],
        "label": [0.0] * 8,
    })

    result = process_cs_norm(df, method="robust", names=["feature"])

    expected = [
        -2.0 / 1.0 / 1.4826,
        -1.0 / 1.0 / 1.4826,
        0.0,
        1.0 / 1.0 / 1.4826,
        3.0,
        -1.0 / 1.4826,
        0.0,
        1.0 / 1.4826,
    ]
    np.testing.assert_allclose(result["feature"].to_numpy(), expected, rtol=1e-12, atol=0.0)
