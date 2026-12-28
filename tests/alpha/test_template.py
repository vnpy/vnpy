from datetime import datetime
from functools import partial
from unittest.mock import patch

import polars as pl
import pytest

from vnpy.alpha import AlphaDataset, register_functions
from vnpy.alpha.dataset.processor import process_drop_feature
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


def _make_prepared_dataset(process_type: str = "append") -> AlphaDataset:
    df = pl.DataFrame({
        "datetime": [datetime(2025, 1, 2), datetime(2025, 1, 3)],
        "vt_symbol": ["a", "a"],
        "close": [2.0, 5.0],
    })
    period = ("2025-01-01", "2025-01-31")
    dataset = AlphaDataset(df, period, period, period, process_type=process_type)
    dataset.raw_df = pl.DataFrame({
        "datetime": [datetime(2025, 1, 2), datetime(2025, 1, 3)],
        "vt_symbol": ["a", "a"],
        "f1": [2.0, 5.0],
        "f2": [10.0, 20.0],
        "label": [1.0, 3.0],
    })
    dataset.infer_df = dataset.raw_df
    dataset.learn_df = dataset.raw_df
    return dataset


def test_process_data_idempotent_append() -> None:
    dataset = _make_prepared_dataset(process_type="append")
    raw_before = dataset.raw_df.clone()

    dataset.add_processor("infer", lambda df: df.with_columns(pl.col("f1") + 1.0))
    dataset.add_processor("infer", partial(process_drop_feature, names=["f2"]))
    dataset.add_processor("learn", lambda df: df.with_columns(pl.col("label") * 2.0))

    dataset.process_data()
    infer_once = dataset.infer_df.clone()
    learn_once = dataset.learn_df.clone()

    dataset.process_data()

    assert dataset.infer_df.equals(infer_once)
    assert dataset.learn_df.equals(learn_once)
    assert dataset.raw_df.equals(raw_before)
    assert dataset.infer_df["f1"].to_list() == [3.0, 6.0]
    assert dataset.infer_df.columns == ["datetime", "vt_symbol", "f1", "label"]
    assert dataset.learn_df["f1"].to_list() == [3.0, 6.0]
    assert dataset.learn_df["label"].to_list() == [2.0, 6.0]


def test_process_data_idempotent_independent() -> None:
    dataset = _make_prepared_dataset(process_type="independent")
    raw_before = dataset.raw_df.clone()

    dataset.add_processor("infer", lambda df: df.with_columns(pl.col("f1") + 1.0))
    dataset.add_processor("learn", lambda df: df.with_columns(pl.col("f1") * 10.0))

    dataset.process_data()
    infer_once = dataset.infer_df.clone()
    learn_once = dataset.learn_df.clone()

    dataset.process_data()

    assert dataset.infer_df.equals(infer_once)
    assert dataset.learn_df.equals(learn_once)
    assert dataset.raw_df.equals(raw_before)
    assert dataset.infer_df["f1"].to_list() == [3.0, 6.0]
    assert dataset.learn_df["f1"].to_list() == [20.0, 50.0]


def test_process_data_replays_from_raw_after_updating_processors() -> None:
    dataset = _make_prepared_dataset(process_type="append")

    dataset.add_processor("infer", partial(process_drop_feature, names=["f2"]))
    dataset.add_processor("infer", lambda df: df.with_columns(pl.col("f1") + 10.0))
    dataset.process_data()
    assert "f2" not in dataset.infer_df.columns

    dataset.infer_processors = [lambda df: df.with_columns(pl.col("f1") * 3.0)]
    dataset.learn_processors = [lambda df: df.with_columns(pl.col("f2") + 1.0)]
    dataset.process_data()

    assert dataset.infer_df["f1"].to_list() == [6.0, 15.0]
    assert dataset.infer_df["f2"].to_list() == [10.0, 20.0]
    assert dataset.learn_df["f1"].to_list() == [6.0, 15.0]
    assert dataset.learn_df["f2"].to_list() == [11.0, 21.0]


def test_process_data_isolates_in_place_dataframe_mutations() -> None:
    dataset = _make_prepared_dataset(process_type="append")

    def mutate_f1(df: pl.DataFrame) -> pl.DataFrame:
        return df.replace_column(2, df["f1"] + 1.0)

    def mutate_label(df: pl.DataFrame) -> pl.DataFrame:
        return df.replace_column(4, df["label"] * 2.0)

    dataset.add_processor("infer", mutate_f1)
    dataset.add_processor("learn", mutate_label)

    dataset.process_data()
    infer_once = dataset.infer_df.clone()
    learn_once = dataset.learn_df.clone()

    dataset.process_data()

    assert dataset.raw_df["f1"].to_list() == [2.0, 5.0]
    assert dataset.raw_df["label"].to_list() == [1.0, 3.0]
    assert dataset.infer_df["label"].to_list() == [1.0, 3.0]
    assert dataset.infer_df.equals(infer_once)
    assert dataset.learn_df.equals(learn_once)
