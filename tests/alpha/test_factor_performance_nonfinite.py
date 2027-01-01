from typing import cast

import numpy as np
import pandas as pd
import pytest

from vnpy.alpha.dataset.factor_performance import (
    compute_factor_metrics,
    create_full_tear_sheet,
    prepare_factor_data,
)


def _make_prices_and_inputs() -> tuple[pd.Series, pd.Series, pd.DataFrame]:
    dates: pd.DatetimeIndex = pd.bdate_range("2024-01-02", periods=5)
    assets: list[str] = ["A", "B", "C", "D"]
    prices: pd.DataFrame = pd.DataFrame(
        [
            [10.0, 20.0, 30.0, 40.0],
            [11.0, 19.0, 31.0, 39.0],
            [12.0, 21.0, 29.0, 41.0],
            [10.5, 22.0, 32.0, 38.0],
            [13.0, 20.5, 30.5, 42.0],
        ],
        index=dates,
        columns=assets,
        dtype=float,
    )
    index: pd.MultiIndex = pd.MultiIndex.from_product(
        [dates[:-1], assets],
        names=["date", "asset"],
    )
    factor: pd.Series = pd.Series(np.tile([1.0, 2.0, 3.0, 4.0], 4), index=index, dtype=float)
    label: pd.Series = pd.Series(np.tile([0.01, 0.02, 0.03, 0.04], 4), index=index, dtype=float)
    return factor, label, prices


@pytest.mark.parametrize("bad_value", [np.inf, -np.inf])
def test_prepare_factor_data_drops_nonfinite_labels_so_metrics_succeed(bad_value: float) -> None:
    factor, label, prices = _make_prices_and_inputs()
    label_corrupted: pd.Series = label.copy()
    label_corrupted.iloc[0] = bad_value

    factor_data: pd.DataFrame = prepare_factor_data(
        factor,
        label_corrupted,
        prices,
        quantiles=2,
        max_loss=0.35,
    )

    assert len(factor_data) == len(factor) - 1
    assert np.isfinite(factor_data["label"].to_numpy()).all()
    assert np.isfinite(factor_data["1D"].to_numpy()).all()
    assert np.isfinite(factor_data["factor"].to_numpy()).all()

    metrics = compute_factor_metrics(
        factor_data,
        "ts_delay(close, -2) / ts_delay(close, -1) - 1",
    )
    assert np.isfinite(metrics.spread_mean)
    assert np.isfinite(float(cast(float, metrics.alpha_beta.loc["Ann. alpha", "label"])))
    assert np.isfinite(float(cast(float, metrics.alpha_beta.loc["beta", "label"])))
    fig = create_full_tear_sheet(metrics, "f1")
    assert len(fig.data) > 0


def test_prepare_factor_data_drops_nonfinite_1d_returns_without_poisoning_zscore() -> None:
    factor, label, prices = _make_prices_and_inputs()
    prices_with_zero: pd.DataFrame = prices.copy()
    # A zero close on day 0 followed by 11.0 on day 1 yields +inf in pct_change for A on day 0.
    prices_with_zero.iloc[0, 0] = 0.0

    factor_data: pd.DataFrame = prepare_factor_data(
        factor,
        label,
        prices_with_zero,
        quantiles=2,
        filter_zscore=20.0,
        max_loss=0.35,
    )

    # Only row (day 0, A) had a non-finite 1D return; all other 15 rows must remain finite.
    assert len(factor_data) == len(factor) - 1
    assert (pd.Timestamp("2024-01-02"), "A") not in factor_data.index
    assert np.isfinite(factor_data["1D"].to_numpy()).all()
    assert np.isfinite(factor_data["label"].to_numpy()).all()
