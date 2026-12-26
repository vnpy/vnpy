import pandas as pd
import pytest

from vnpy.alpha.dataset.factor_performance import compute_factor_metrics


@pytest.mark.filterwarnings("ignore::scipy.stats.ConstantInputWarning")
def test_daily_factor_returns_use_the_same_weights_for_both_horizons() -> None:
    """The middle asset has zero weight and a flat factor has no portfolio."""
    dates = pd.bdate_range("2025-01-03", periods=4, name="date")
    index = pd.MultiIndex.from_product([dates, ["a", "b", "c"]], names=["date", "asset"])
    data = pd.DataFrame({
        "factor": [1, 2, 3, 3, 2, 1, 2, 2, 2, 1, 2, 3],
        "factor_quantile": [1, 2, 3, 3, 2, 1, 2, 2, 2, 1, 2, 3],
        "label": [0.02, 0.1, 0.06, 0.01, 0.2, 0.03, 0.1, 0.2, 0.3, 0.03, 0.1, 0.01],
        "1D": [0.04, 0.3, 0.02, 0.08, 0.2, 0.02, 0.3, 0.2, 0.1, 0.01, 0.2, 0.05],
    }, index=index)

    metrics = compute_factor_metrics(data, "ts_delay(close, -3) / ts_delay(close, -1) - 1")

    pd.testing.assert_series_equal(
        metrics.label_factor_returns, pd.Series([0.02, -0.01, float("nan"), -0.01], index=dates, name="label")
    )
    pd.testing.assert_series_equal(
        metrics.one_day_factor_returns, pd.Series([-0.01, 0.03, float("nan"), 0.02], index=dates, name="1D")
    )
