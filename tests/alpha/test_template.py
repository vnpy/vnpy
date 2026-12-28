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


def test_prepare_data_keeps_features_colliding_with_input_columns() -> None:
    df = pl.DataFrame({
        "datetime": [datetime(2025, 1, 2)],
        "vt_symbol": ["a"],
        "close": [3.0],
        "volume": [100.0],
    })
    period = ("2025-01-01", "2025-01-31")
    dataset = AlphaDataset(df, period, period, period)

    dataset.add_feature("close", pl.col("close") * 2)
    dataset.add_feature("alpha", pl.col("close") + 10)
    dataset.add_feature(
        "volume",
        result=pl.DataFrame({
            "datetime": [datetime(2025, 1, 2)],
            "vt_symbol": ["a"],
            "data": [250.0],
        }),
    )
    dataset.add_feature(
        "beta",
        result=pl.DataFrame({
            "datetime": [datetime(2025, 1, 2)],
            "vt_symbol": ["a"],
            "data": [5.0],
        }),
    )
    dataset.set_label("close + 1")
    dataset.prepare_data(max_workers=1)

    expected_columns = ["datetime", "vt_symbol", "close", "alpha", "volume", "beta", "label"]
    expected_row = (6.0, 13.0, 250.0, 5.0, 4.0)

    for result_df in (dataset.raw_df, dataset.infer_df, dataset.learn_df):
        assert result_df.columns == expected_columns
        assert result_df.select("close", "alpha", "volume", "beta", "label").row(0) == expected_row


def test_prepare_data_colliding_feature_without_label() -> None:
    dataset = make_dataset()
    dataset.add_feature("close", pl.col("close") * 3)
    dataset.prepare_data(max_workers=1)

    for result_df in (dataset.raw_df, dataset.infer_df, dataset.learn_df):
        assert result_df.columns == ["datetime", "vt_symbol", "close"]
        assert result_df["close"].to_list() == [9.0]


def test_prepare_data_deduplicates_feature_names_preserving_order() -> None:
    dataset = make_dataset()
    dataset.add_feature("close", pl.col("close") * 2)
    dataset.add_feature("other", pl.col("close") + 1)
    dataset.add_feature(
        "close",
        result=pl.DataFrame({
            "datetime": [datetime(2025, 1, 2)],
            "vt_symbol": ["a"],
            "data": [99.0],
        }),
    )
    dataset.set_label("close + 2")
    dataset.prepare_data(max_workers=1)

    assert dataset.raw_df.columns == ["datetime", "vt_symbol", "close", "other", "label"]
    assert dataset.raw_df.select("close", "other", "label").row(0) == (99.0, 4.0, 5.0)
