from datetime import datetime, timedelta
from functools import partial

import numpy as np
import polars as pl
import pytest

from vnpy.alpha import AlphaDataset, Segment
from vnpy.alpha.dataset.processor import process_drop_feature

pytest.importorskip("sklearn")
pytest.importorskip("torch")

from vnpy.alpha.model.models.mlp_model import MlpModel


def make_dataset(infer_df: pl.DataFrame | None = None) -> AlphaDataset:
    start = datetime(2025, 1, 1)
    dates = [start + timedelta(days=i) for i in range(12)]
    df = pl.DataFrame({
        "datetime": dates,
        "vt_symbol": ["a"] * len(dates),
        "f1": [float(i + 1) for i in range(12)],
        "f2": [float((i % 3) * 2 - 1) for i in range(12)],
        "f3": [float((i % 5) * 3 - 4) for i in range(12)],
        "label": [
            float(0.8 * (i + 1) - 0.5 * ((i % 3) * 2 - 1) + 0.3 * ((i % 5) * 3 - 4))
            for i in range(12)
        ],
    })
    dataset = AlphaDataset(
        df,
        train_period=("2025-01-01", "2025-01-06"),
        valid_period=("2025-01-07", "2025-01-09"),
        test_period=("2025-01-10", "2025-01-12"),
    )
    dataset.raw_df = df
    dataset.learn_df = df
    dataset.infer_df = df if infer_df is None else infer_df
    return dataset


def test_mlp_predict_without_label_column() -> None:
    baseline_dataset = make_dataset()
    model = MlpModel(
        input_size=3,
        hidden_sizes=(8,),
        n_epochs=2,
        batch_size=2,
        eval_steps=1,
        seed=42,
    )
    model.fit(baseline_dataset)
    assert model.feature_names == ["f1", "f2", "f3"]

    expected = model.predict(baseline_dataset, Segment.TEST)

    no_label_dataset = make_dataset(infer_df=baseline_dataset.raw_df.drop("label"))
    actual = model.predict(no_label_dataset, Segment.TEST)

    np.testing.assert_allclose(actual, expected)


def test_mlp_predict_with_reordered_infer_columns() -> None:
    baseline_dataset = make_dataset()
    model = MlpModel(
        input_size=3,
        hidden_sizes=(8,),
        n_epochs=2,
        batch_size=2,
        eval_steps=1,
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


def test_mlp_predict_after_learn_processor_drops_feature() -> None:
    dataset = make_dataset()
    dataset.add_processor("learn", partial(process_drop_feature, names=["f3"]))
    dataset.process_data()

    model = MlpModel(
        input_size=2,
        hidden_sizes=(8,),
        n_epochs=2,
        batch_size=2,
        eval_steps=1,
        seed=42,
    )
    model.fit(dataset)
    assert model.feature_names == ["f1", "f2"]

    actual = model.predict(dataset, Segment.TEST)

    trimmed_infer = dataset.raw_df.select(["datetime", "vt_symbol", "f1", "f2"])
    expected = model.predict(make_dataset(infer_df=trimmed_infer), Segment.TEST)
    np.testing.assert_allclose(actual, expected)


def test_mlp_predict_unfitted_raises() -> None:
    dataset = make_dataset()
    model = MlpModel(input_size=3, hidden_sizes=(8,))
    with pytest.raises(ValueError, match="not been trained"):
        model.predict(dataset, Segment.TEST)
