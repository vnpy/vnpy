from datetime import datetime
from unittest.mock import patch

import polars as pl
import pytest

from vnpy.alpha import AlphaDataset, register_functions
from vnpy.alpha.dataset.utility import EXPRESSION_FUNCTIONS, DataProxy


def make_dataset() -> AlphaDataset:
    df = pl.DataFrame({
        "datetime": [datetime(2025, 1, 2)],
        "vt_symbol": ["a"],
        "close": [3.0],
    })
    period = ("2025-01-01", "2025-01-31")
    return AlphaDataset(df, period, period, period)


def test_precomputed_feature_skips_pool() -> None:
    dataset = make_dataset()
    dataset.add_feature("factor", result=dataset.df.rename({"close": "data"}))

    with patch("vnpy.alpha.dataset.template.get_context") as context:
        dataset.prepare_data()
        context.return_value.Pool.assert_not_called()

    assert dataset.raw_df["factor"].to_list() == [3.0]


@pytest.mark.parametrize("workers", [None, 4])
def test_pool_has_at_most_one_worker_per_expression(workers: int | None) -> None:
    dataset = make_dataset()
    dataset.add_feature("factor", pl.col("close") * 2)

    with patch("vnpy.alpha.dataset.template.get_context") as context:
        dataset.prepare_data(max_workers=workers)
        assert context.return_value.Pool.call_args.kwargs["processes"] == 1


def test_features_and_label_share_worker() -> None:
    dataset = make_dataset()
    dataset.add_feature("factor", pl.col("close") * 2)
    dataset.set_label("close + 1")
    dataset.prepare_data(max_workers=1)

    assert dataset.raw_df.columns == ["datetime", "vt_symbol", "factor", "label"]
    assert dataset.raw_df.select("factor", "label").row(0) == (6.0, 4.0)


def _double(value: DataProxy) -> DataProxy:
    return value + value


def test_registered_function_in_spawned_worker() -> None:
    def local_function(value: DataProxy) -> DataProxy:
        return value

    dataset = make_dataset()
    dataset.add_feature("factor", "_double(close)")
    dataset.set_label("_double(close) + 1")

    with patch.dict(EXPRESSION_FUNCTIONS):
        register_functions([_double, local_function])
        dataset.prepare_data(max_workers=2)
        assert dataset.raw_df.select("factor", "label").row(0) == (6.0, 7.0)

        dataset.add_feature("factor", "local_function(close)")
        with pytest.raises(ValueError, match="local_function.*importable module"):
            dataset.prepare_data(max_workers=1)


@pytest.mark.parametrize("workers", [0, -1])
def test_invalid_worker_count_without_expressions(workers: int) -> None:
    with pytest.raises(ValueError):
        make_dataset().prepare_data(max_workers=workers)


@pytest.mark.parametrize("report", ["feature", "signal"])
def test_performance_includes_last_session_with_next_close(report: str) -> None:
    """Friday's return needs Monday's close, but Monday is outside the report."""
    dates = [datetime(2025, 1, day) for day in (8, 9, 10, 13, 14)]
    rows = []
    for i in range(10):
        prices = [100.0, 100.0 + i, 100.0, 100.0 + 2 * i, 100.0 + 3 * i]
        for j, day in enumerate(dates):
            label = prices[j + 1] / prices[j] - 1 if j + 1 < len(prices) else None
            rows.append((day, str(i), prices[j], float(i), label))

    df = pl.DataFrame(rows, schema=["datetime", "vt_symbol", "close", "score", "label"], orient="row")
    period = ("2025-01-08", "2025-01-10")
    dataset = AlphaDataset(df, period, period, period)
    dataset.set_label("ts_delay(close, -1) / ts_delay(close, 0) - 1")
    dataset.result_df = df
    dataset.learn_df = df.select("datetime", "vt_symbol", "score")

    with patch("vnpy.alpha.dataset.template.create_full_tear_sheet") as plot:
        if report == "feature":
            dataset.show_feature_performance("score")
        else:
            signal = dataset.learn_df.filter(pl.col("datetime") <= dates[2])
            dataset.show_signal_performance(signal.rename({"score": "signal"}))

    metrics = plot.call_args.args[0]
    assert metrics.date_end == dates[2]
    assert metrics.sample_count == 30
    # Top decile gains 18% from Friday to Monday, versus a cross-sectional mean of 9%.
    assert metrics.one_day_quantile_returns.loc[10, dates[2]] == pytest.approx(0.09)
