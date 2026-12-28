from datetime import datetime, timedelta
from functools import partial

import numpy as np
import polars as pl
import pytest

from vnpy.alpha import AlphaDataset, Segment
from vnpy.alpha.dataset.processor import process_drop_feature

try:
    from vnpy.alpha.model.models.lgb_model import LgbModel
except (ImportError, OSError):
    pytest.skip("lightgbm is not available", allow_module_level=True)


def make_dataset(infer_df: pl.DataFrame | None = None) -> AlphaDataset:
    start = datetime(2025, 1, 1)
    n_rows = 90
    dates = [start + timedelta(days=i) for i in range(n_rows)]
    df = pl.DataFrame({
        "datetime": dates,
        "vt_symbol": ["a"] * n_rows,
        "f1": [float(i + 1) for i in range(n_rows)],
        "f2": [float((i % 7) * 3 - 9) for i in range(n_rows)],
        "f3": [float((i % 11) * 2 - 10) for i in range(n_rows)],
        "label": [
            float(0.8 * (i + 1) - 0.6 * ((i % 7) * 3 - 9) + 0.4 * ((i % 11) * 2 - 10))
            for i in range(n_rows)
        ],
    })
    dataset = AlphaDataset(
        df,
        train_period=("2025-01-01", "2025-03-01"),
        valid_period=("2025-03-02", "2025-03-21"),
        test_period=("2025-03-22", "2025-03-31"),
    )
    dataset.raw_df = df
    dataset.learn_df = df
    dataset.infer_df = df if infer_df is None else infer_df
    return dataset


def test_lgb_predict_without_label_column() -> None:
    baseline_dataset = make_dataset()
    model = LgbModel(
        num_boost_round=10,
        early_stopping_rounds=10,
        log_evaluation_period=0,
        seed=42,
    )
    model.fit(baseline_dataset)
    assert model.feature_names == ["f1", "f2", "f3"]

    expected = model.predict(baseline_dataset, Segment.TEST)

    no_label_dataset = make_dataset(infer_df=baseline_dataset.raw_df.drop("label"))
    actual = model.predict(no_label_dataset, Segment.TEST)

    np.testing.assert_allclose(actual, expected)


def test_lgb_predict_with_reordered_infer_columns() -> None:
    baseline_dataset = make_dataset()
    model = LgbModel(
        num_boost_round=10,
        early_stopping_rounds=10,
        log_evaluation_period=0,
        seed=42,
    )
    model.fit(baseline_dataset)

    expected = model.predict(baseline_dataset, Segment.TEST)

    reordered_with_label = baseline_dataset.raw_df.select(
        ["datetime", "vt_symbol", "f3", "f1", "f2", "label"]
    )
    actual_with_label = model.predict(
        make_dataset(infer_df=reordered_with_label), Segment.TEST
    )
    np.testing.assert_allclose(actual_with_label, expected)

    reordered_without_label = baseline_dataset.raw_df.select(
        ["datetime", "vt_symbol", "f3", "f1", "f2"]
    )
    actual_without_label = model.predict(
        make_dataset(infer_df=reordered_without_label), Segment.TEST
    )
    np.testing.assert_allclose(actual_without_label, expected)


def test_lgb_predict_after_learn_processor_drops_feature() -> None:
    dataset = make_dataset()
    dataset.add_processor("learn", partial(process_drop_feature, names=["f3"]))
    dataset.process_data()

    model = LgbModel(
        num_boost_round=10,
        early_stopping_rounds=10,
        log_evaluation_period=0,
        seed=42,
    )
    model.fit(dataset)
    assert model.feature_names == ["f1", "f2"]

    actual = model.predict(dataset, Segment.TEST)

    trimmed_infer = dataset.raw_df.select(["datetime", "vt_symbol", "f1", "f2"])
    expected = model.predict(make_dataset(infer_df=trimmed_infer), Segment.TEST)
    np.testing.assert_allclose(actual, expected)


def test_lgb_predict_unfitted_raises() -> None:
    dataset = make_dataset()
    model = LgbModel()
    with pytest.raises(ValueError, match="not fitted"):
        model.predict(dataset, Segment.TEST)
