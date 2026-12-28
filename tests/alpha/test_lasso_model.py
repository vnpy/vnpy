from datetime import datetime, timedelta
import importlib.util
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

import numpy as np
import polars as pl
import pytest

from vnpy.alpha import AlphaDataset, Segment

try:
    import sklearn.linear_model  # noqa: F401

    from vnpy.alpha.model.models.lasso_model import LassoModel

    HAS_SKLEARN = True
except ModuleNotFoundError:
    HAS_SKLEARN = False


LASSO_MODEL_PATH: Path = (
    Path(__file__).resolve().parents[2]
    / "vnpy"
    / "alpha"
    / "model"
    / "models"
    / "lasso_model.py"
)


def _load_lasso_model_module() -> ModuleType:
    """Load lasso_model.py, stubbing sklearn.linear_model when scikit-learn is absent."""
    if HAS_SKLEARN:
        import vnpy.alpha.model.models.lasso_model as module

        return module

    fake_sklearn = ModuleType("sklearn")
    fake_linear_model = ModuleType("sklearn.linear_model")

    class _StubLasso:
        def __init__(self, *args: object, **kwargs: object) -> None:
            self.coef_: np.ndarray = np.array([])

        def fit(self, x: np.ndarray, y: np.ndarray) -> None:
            pass

        def predict(self, x: np.ndarray) -> np.ndarray:
            return np.zeros(len(x))

    fake_linear_model.Lasso = _StubLasso  # type: ignore[attr-defined]
    fake_sklearn.linear_model = fake_linear_model  # type: ignore[attr-defined]

    spec = importlib.util.spec_from_file_location("_test_lasso_model", LASSO_MODEL_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)

    with patch.dict(
        sys.modules,
        {"sklearn": fake_sklearn, "sklearn.linear_model": fake_linear_model},
    ):
        spec.loader.exec_module(module)

    return module


def make_dataset() -> AlphaDataset:
    """Create a small synthetic dataset with two informative features and one zero feature."""
    dates = [datetime(2025, 1, 1) + timedelta(days=i) for i in range(12)]
    rows: list[dict[str, object]] = []
    for i, dt in enumerate(dates):
        for symbol_idx, vt_symbol in enumerate(["A.SSE", "B.SSE"]):
            f1 = float(i + 1 + symbol_idx)
            f2 = float((i % 3) - 1 + 2 * symbol_idx)
            f3 = 0.0
            label = -5.0 * f1 + 2.0 * f2
            rows.append({
                "datetime": dt,
                "vt_symbol": vt_symbol,
                "f1": f1,
                "f2": f2,
                "f3": f3,
                "label": label,
            })

    df = pl.DataFrame(rows)
    dataset = AlphaDataset(
        df=df,
        train_period=("2025-01-01", "2025-01-06"),
        valid_period=("2025-01-07", "2025-01-09"),
        test_period=("2025-01-10", "2025-01-12"),
    )
    dataset.raw_df = df
    dataset.learn_df = df
    dataset.infer_df = df
    return dataset


def test_detail_before_fit_returns_none() -> None:
    """Calling detail() on an unfitted LassoModel returns None without raising."""
    module = _load_lasso_model_module()
    model = module.LassoModel()

    with patch.object(module.logger, "info") as mock_info:
        result = model.detail()

    assert result is None
    mock_info.assert_not_called()


def test_predict_before_fit_raises_value_error() -> None:
    """Calling predict() on an unfitted LassoModel raises ValueError."""
    module = _load_lasso_model_module()
    model = module.LassoModel()
    dataset = make_dataset()

    with pytest.raises(ValueError, match="model is not fitted yet"):
        model.predict(dataset, Segment.TEST)


def test_detail_logs_nonzero_coefficients_sorted_by_magnitude() -> None:
    """Calling detail() on a fitted LassoModel filters tiny/zero weights and sorts by abs value."""
    module = _load_lasso_model_module()
    model = module.LassoModel()
    model.feature_names = ["small", "zero", "pos", "neg"]
    model.model = SimpleNamespace(coef_=np.array([1e-8, 0.0, 1.25, -3.5]))

    with patch.object(module.logger, "info") as mock_info:
        result = model.detail()

    assert result is None
    messages = [call.args[0] for call in mock_info.call_args_list]
    assert messages == [
        "LASSO模型特征总数量: 2",
        "neg: -3.500000",
        "pos: 1.250000",
    ]


@pytest.mark.skipif(not HAS_SKLEARN, reason="scikit-learn is required")
def test_fit_predict_and_detail_with_sklearn() -> None:
    """Fitted LassoModel predicts accurately and logs non-zero coefficients sorted by magnitude."""
    model = LassoModel(alpha=0.0001, max_iter=5000, random_state=42)
    dataset = make_dataset()

    model.fit(dataset)

    preds = model.predict(dataset, Segment.TEST)
    test_df = dataset.fetch_infer(Segment.TEST).sort(["datetime", "vt_symbol"])
    np.testing.assert_allclose(preds, test_df["label"].to_numpy(), atol=1e-2)

    with patch("vnpy.alpha.model.models.lasso_model.logger.info") as mock_info:
        result = model.detail()

    assert result is None
    messages = [call.args[0] for call in mock_info.call_args_list]
    assert messages[0] == "LASSO模型特征总数量: 2"
    logged = [msg.split(": ") for msg in messages[1:]]
    assert [name for name, _ in logged] == ["f1", "f2"]
    assert float(logged[0][1]) == pytest.approx(-5.0, abs=1e-2)
    assert float(logged[1][1]) == pytest.approx(2.0, abs=1e-2)
