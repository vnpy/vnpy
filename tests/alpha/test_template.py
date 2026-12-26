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


def test_component_filters_keep_matching_features_and_overlapping_periods() -> None:
    """Each inclusive membership interval contributes its own matching rows."""
    first, middle, last = (datetime(2025, 1, day) for day in (2, 3, 6))
    frame = pl.DataFrame({
        "datetime": [last, middle, first, middle, first],
        "vt_symbol": ["a", "b", "b", "a", "a"],
        "close": [5.0, 4.0, 2.0, 3.0, 1.0],
    })
    period = ("2025-01-01", "2025-01-31")
    dataset = AlphaDataset(frame, period, period, period)
    dataset.add_feature("index", result=frame.rename({"close": "data"}))
    dataset.prepare_data({
        "b": [(middle, middle)],
        "missing": [(first, last)],
        "a": [(first, middle), (middle, last)],
    })

    assert dataset.raw_df.rows() == [
        (first, "a", 1.0), (middle, "a", 3.0), (middle, "a", 3.0),
        (middle, "b", 4.0), (last, "a", 5.0),
    ]
    assert dataset.infer_df.equals(dataset.raw_df)
    assert dataset.learn_df.equals(dataset.raw_df)


@pytest.mark.parametrize("symbols", [["missing"], ["missing", "absent"]])
def test_component_filters_with_no_matches_keep_schema(symbols: list[str]) -> None:
    """An unavailable symbol produces an empty dataset with the same features."""
    dataset = make_dataset()
    dataset.add_feature("factor", result=dataset.df.rename({"close": "data"}))
    dataset.prepare_data({symbol: [(datetime(2025, 1, 1), datetime(2025, 1, 31))] for symbol in symbols})

    assert dataset.raw_df.is_empty()
    assert dataset.raw_df.columns == ["datetime", "vt_symbol", "factor"]


def test_component_filters_preserve_order_with_duplicate_keys() -> None:
    """Repeated windows keep the original order of rows at the same timestamp."""
    dt = datetime(2025, 1, 2)
    dataset = make_dataset()
    feature = pl.DataFrame({"datetime": [dt] * 3, "vt_symbol": ["a"] * 3, "data": [0, 1, 2]})
    dataset.add_feature("factor", result=feature)
    dataset.prepare_data({"a": [(dt, dt), (dt, dt)]})

    assert dataset.raw_df["factor"].to_list() == [0, 1, 2, 0, 1, 2]
