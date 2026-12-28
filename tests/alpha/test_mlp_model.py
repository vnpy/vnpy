from datetime import datetime

import numpy as np
import polars as pl
import pytest

torch = pytest.importorskip("torch")
pytest.importorskip("sklearn")

from vnpy.alpha import AlphaDataset, Segment  # noqa: E402
from vnpy.alpha.model.models.mlp_model import MlpModel  # noqa: E402


def test_predict_batch_empty_return_cpu_true() -> None:
    model = MlpModel(input_size=2, hidden_sizes=(4,), seed=42)

    non_empty = model._predict_batch(
        torch.tensor([[1.0, 2.0], [3.0, 4.0]], dtype=torch.float32),
        return_cpu=True,
    )
    result = model._predict_batch(torch.empty((0, 2)), return_cpu=True)

    assert isinstance(result, np.ndarray)
    assert result.shape == (0,)
    assert result.dtype == np.float32
    assert isinstance(non_empty, np.ndarray)
    assert result.ndim == non_empty.ndim
    assert result.dtype == non_empty.dtype


def test_predict_batch_empty_return_cpu_false() -> None:
    model = MlpModel(input_size=2, hidden_sizes=(4,), seed=42)

    non_empty = model._predict_batch(
        torch.tensor([[1.0, 2.0], [3.0, 4.0]], dtype=torch.float32),
        return_cpu=False,
    )
    result = model._predict_batch(torch.empty((0, 2)), return_cpu=False)

    assert isinstance(result, torch.Tensor)
    assert result.shape == torch.Size([0])
    assert result.dtype == torch.float32
    assert result.device == torch.device(model.device)
    assert isinstance(non_empty, torch.Tensor)
    assert result.ndim == non_empty.ndim
    assert result.dtype == non_empty.dtype
    assert result.device == non_empty.device

    empty_f64 = model._predict_batch(
        torch.empty((0, 2), dtype=torch.float64),
        return_cpu=False,
    )
    assert isinstance(empty_f64, torch.Tensor)
    assert empty_f64.shape == torch.Size([0])
    assert empty_f64.dtype == torch.float64
    assert empty_f64.device == torch.device(model.device)


def test_predict_batch_non_empty_consistency() -> None:
    model = MlpModel(input_size=2, hidden_sizes=(4,), seed=42)
    batch = torch.tensor([[1.0, 2.0], [3.0, 4.0], [5.0, 6.0]], dtype=torch.float32)

    out_cpu = model._predict_batch(batch, return_cpu=True)
    out_tensor = model._predict_batch(batch, return_cpu=False)

    assert isinstance(out_cpu, np.ndarray)
    assert isinstance(out_tensor, torch.Tensor)
    assert out_cpu.shape == (3,)
    assert out_tensor.shape == torch.Size([3])
    assert out_cpu.dtype == np.float32
    assert out_tensor.dtype == torch.float32
    np.testing.assert_allclose(out_cpu, out_tensor.cpu().numpy())


def test_predict_empty_infer_segment() -> None:
    df = pl.DataFrame({
        "datetime": [datetime(2025, 1, 2), datetime(2025, 1, 3)],
        "vt_symbol": ["A.SSE", "A.SSE"],
        "close": [10.0, 11.0],
        "volume": [100.0, 120.0],
    })
    dataset = AlphaDataset(
        df=df,
        train_period=("2025-01-01", "2025-01-02"),
        valid_period=("2025-01-03", "2025-01-05"),
        test_period=("2025-02-01", "2025-02-28"),
    )
    dataset.add_feature("f1", pl.col("close"))
    dataset.add_feature("f2", pl.col("volume"))
    dataset.set_label("close")
    dataset.prepare_data(max_workers=1)
    dataset.process_data()

    model = MlpModel(input_size=2, hidden_sizes=(4,), seed=42)
    model.fitted = True

    result = model.predict(dataset, Segment.TEST)

    assert isinstance(result, np.ndarray)
    assert result.shape == (0,)
    assert result.dtype == np.float32
