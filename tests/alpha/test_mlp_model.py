from contextlib import nullcontext
import copy
from datetime import datetime
import importlib.util
from pathlib import Path
import sys
from types import ModuleType
from typing import Any

import numpy as np
import polars as pl
import pytest

from vnpy.alpha.dataset.template import Segment


try:
    import sklearn  # noqa: F401
    import torch

    from vnpy.alpha.model.models.mlp_model import MlpModel

    HAS_MLP_DEPS = True
except ModuleNotFoundError:
    HAS_MLP_DEPS = False


MLP_MODEL_PATH: Path = (
    Path(__file__).resolve().parents[2]
    / "vnpy"
    / "alpha"
    / "model"
    / "models"
    / "mlp_model.py"
)


class DummyDataset:
    """Minimal dataset stub providing deterministic train/valid/test DataFrames."""

    def __init__(self) -> None:
        self._df: pl.DataFrame = pl.DataFrame(
            {
                "datetime": [datetime(2025, 1, i) for i in range(1, 5)],
                "vt_symbol": ["A"] * 4,
                "f1": [1.0, 2.0, 3.0, 4.0],
                "f2": [0.5, 1.5, 2.5, 3.5],
                "label": [1.0, 2.0, 3.0, 4.0],
            }
        )

    def fetch_learn(self, segment: Segment) -> pl.DataFrame:
        return self._df

    def fetch_infer(self, segment: Segment) -> pl.DataFrame:
        return self._df


def _state_dicts_equal(
    left: dict[str, Any],
    right: dict[str, Any],
) -> bool:
    assert left.keys() == right.keys()
    return all(torch.equal(left[k], right[k]) for k in left)


def _run_real_mlp_with_valid_losses(
    valid_losses: list[float],
    n_epochs: int,
    early_stop_rounds: int,
    eval_steps: int = 1,
) -> tuple[Any, dict[int, dict[str, Any]], dict[Segment, list[float]]]:
    """Run real MlpModel.fit with controlled validation losses and record per-step weights."""
    model = MlpModel(
        input_size=2,
        hidden_sizes=(4,),
        lr=0.05,
        n_epochs=n_epochs,
        batch_size=2,
        early_stop_rounds=early_stop_rounds,
        eval_steps=eval_steps,
        seed=42,
    )

    loss_iter = iter(valid_losses)
    snapshots: dict[int, dict[str, Any]] = {}
    orig_loss_fn = model._loss_fn
    orig_evaluate_step = model._evaluate_step

    def controlled_loss_fn(pred: Any, target: Any) -> Any:
        if not torch.is_grad_enabled():
            return torch.tensor(next(loss_iter), dtype=torch.float32)
        return orig_loss_fn(pred, target)

    def recording_evaluate_step(*args: Any, **kwargs: Any) -> Any:
        step = args[2]
        snapshots[step] = copy.deepcopy(model.model.state_dict())
        return orig_evaluate_step(*args, **kwargs)

    model._loss_fn = controlled_loss_fn  # type: ignore[method-assign]
    model._evaluate_step = recording_evaluate_step  # type: ignore[method-assign]

    evaluation_results: dict[Segment, list[float]] = {}
    model.fit(DummyDataset(), evaluation_results=evaluation_results)
    return model, snapshots, evaluation_results


@pytest.mark.skipif(not HAS_MLP_DEPS, reason="torch and scikit-learn are required")
def test_fit_restores_best_params_on_early_stopping() -> None:
    """Early-stopped training must restore weights from the best validation step."""
    model, snapshots, evaluation_results = _run_real_mlp_with_valid_losses(
        valid_losses=[0.5, 0.2, 0.8, 0.9],
        n_epochs=6,
        early_stop_rounds=2,
    )

    assert model.fitted is True
    assert model.best_step == 2
    assert len(evaluation_results[Segment.VALID]) == 4

    final_state = model.model.state_dict()
    assert _state_dicts_equal(final_state, snapshots[2])
    assert not _state_dicts_equal(final_state, snapshots[4])

    # Verify predictions match the best checkpoint weights
    dataset = DummyDataset()
    actual_pred = model.predict(dataset, Segment.TEST)
    model.model.load_state_dict(snapshots[2])
    expected_pred = model.predict(dataset, Segment.TEST)
    np.testing.assert_allclose(actual_pred, expected_pred)


@pytest.mark.skipif(not HAS_MLP_DEPS, reason="torch and scikit-learn are required")
def test_fit_restores_best_params_when_final_epoch_not_best() -> None:
    """Completing all epochs without early stopping must still restore the best weights."""
    model, snapshots, evaluation_results = _run_real_mlp_with_valid_losses(
        valid_losses=[0.5, 0.1, 0.4, 0.6],
        n_epochs=4,
        early_stop_rounds=10,
    )

    assert model.fitted is True
    assert model.best_step == 2
    assert len(evaluation_results[Segment.VALID]) == 4

    final_state = model.model.state_dict()
    assert _state_dicts_equal(final_state, snapshots[2])
    assert not _state_dicts_equal(final_state, snapshots[4])


@pytest.mark.skipif(not HAS_MLP_DEPS, reason="torch and scikit-learn are required")
def test_fit_updates_best_params_on_subsequent_improvement() -> None:
    """A later validation improvement replaces the earlier best checkpoint and survives later degradation."""
    model, snapshots, _ = _run_real_mlp_with_valid_losses(
        valid_losses=[0.8, 0.4, 0.9, 0.2, 0.5],
        n_epochs=5,
        early_stop_rounds=5,
    )

    assert model.best_step == 4
    final_state = model.model.state_dict()
    assert _state_dicts_equal(final_state, snapshots[4])
    assert not _state_dicts_equal(final_state, snapshots[2])
    assert not _state_dicts_equal(final_state, snapshots[5])


@pytest.mark.skipif(not HAS_MLP_DEPS, reason="torch and scikit-learn are required")
def test_fit_keeps_final_params_when_last_epoch_is_best() -> None:
    """When validation loss improves on the final epoch, final weights are kept."""
    model, snapshots, _ = _run_real_mlp_with_valid_losses(
        valid_losses=[0.9, 0.5, 0.2],
        n_epochs=3,
        early_stop_rounds=5,
    )

    assert model.best_step == 3
    assert _state_dicts_equal(model.model.state_dict(), snapshots[3])


@pytest.mark.skipif(not HAS_MLP_DEPS, reason="torch and scikit-learn are required")
def test_evaluate_step_returns_none_when_not_improved() -> None:
    """_evaluate_step returns new state_dict only when validation loss improves."""
    model = MlpModel(
        input_size=2,
        hidden_sizes=(4,),
        n_epochs=2,
        batch_size=2,
        eval_steps=1,
        seed=42,
    )
    train_valid_data = {
        "x": {Segment.VALID: torch.ones((4, 2), dtype=torch.float32)},
        "y": {Segment.VALID: torch.zeros((4,), dtype=torch.float32)},
    }
    evaluation_results: dict[Segment, list[float]] = {
        Segment.TRAIN: [],
        Segment.VALID: [],
    }

    losses = iter([0.3, 0.5])
    model._loss_fn = lambda pred, target: torch.tensor(next(losses), dtype=torch.float32)  # type: ignore[method-assign]

    early_stop_count, best_valid_score, first_params = model._evaluate_step(
        train_valid_data, evaluation_results, 1, 1.0, 0, np.inf
    )
    assert early_stop_count == 0
    assert best_valid_score == pytest.approx(0.3)
    assert first_params is not None
    assert model.best_step == 1

    early_stop_count, best_valid_score, second_params = model._evaluate_step(
        train_valid_data, evaluation_results, 2, 1.0, early_stop_count, best_valid_score
    )
    assert early_stop_count == 1
    assert best_valid_score == pytest.approx(0.3)
    assert second_params is None
    assert model.best_step == 1


def _load_mlp_model_isolated(monkeypatch: pytest.MonkeyPatch) -> type[Any]:
    """Load MlpModel from source with minimal fake torch/sklearn so CI runs without optional deps."""

    class _FakeTensor:
        def __init__(self, data: np.ndarray | float) -> None:
            self.arr: np.ndarray = np.asarray(data, dtype=np.float32)

        @property
        def shape(self) -> tuple[int, ...]:
            return self.arr.shape

        def __len__(self) -> int:
            return len(self.arr)

        def __getitem__(self, item: Any) -> "_FakeTensor":
            return _FakeTensor(self.arr[item])

        def float(self) -> "_FakeTensor":
            return self

        def to(self, device: str) -> "_FakeTensor":
            return self

        def detach(self) -> "_FakeTensor":
            return self

        def reshape(self, *shape: int) -> "_FakeTensor":
            return _FakeTensor(self.arr.reshape(*shape))

        def item(self) -> float:
            return float(self.arr.item())

    fake_torch = ModuleType("torch")
    fake_torch.Tensor = _FakeTensor  # type: ignore[attr-defined]
    fake_torch.from_numpy = lambda arr: _FakeTensor(arr)  # type: ignore[attr-defined]
    fake_torch.no_grad = nullcontext  # type: ignore[attr-defined]
    fake_torch.cat = lambda tensors, dim=0: _FakeTensor(  # type: ignore[attr-defined]
        np.concatenate([t.arr for t in tensors], axis=dim)
    )

    fake_nn = ModuleType("torch.nn")

    class _FakeModule:
        pass

    fake_nn.Module = _FakeModule  # type: ignore[attr-defined]
    fake_nn.ModuleList = list  # type: ignore[attr-defined]
    fake_torch.nn = fake_nn  # type: ignore[attr-defined]

    fake_optim = ModuleType("torch.optim")

    class _FakeOptimizer:
        pass

    class _FakeScheduler:
        pass

    fake_lr_scheduler = ModuleType("torch.optim.lr_scheduler")
    fake_lr_scheduler.ReduceLROnPlateau = _FakeScheduler  # type: ignore[attr-defined]
    fake_optim.Optimizer = _FakeOptimizer  # type: ignore[attr-defined]
    fake_optim.lr_scheduler = fake_lr_scheduler  # type: ignore[attr-defined]
    fake_torch.optim = fake_optim  # type: ignore[attr-defined]

    fake_sklearn = ModuleType("sklearn")
    fake_sklearn_metrics = ModuleType("sklearn.metrics")
    fake_sklearn_metrics.mean_squared_error = lambda y_true, y_pred: 0.0  # type: ignore[attr-defined]
    fake_sklearn.metrics = fake_sklearn_metrics  # type: ignore[attr-defined]

    monkeypatch.setitem(sys.modules, "torch", fake_torch)
    monkeypatch.setitem(sys.modules, "torch.nn", fake_nn)
    monkeypatch.setitem(sys.modules, "torch.optim", fake_optim)
    monkeypatch.setitem(sys.modules, "torch.optim.lr_scheduler", fake_lr_scheduler)
    monkeypatch.setitem(sys.modules, "sklearn", fake_sklearn)
    monkeypatch.setitem(sys.modules, "sklearn.metrics", fake_sklearn_metrics)

    spec = importlib.util.spec_from_file_location(
        "_mlp_model_isolated_test", MLP_MODEL_PATH
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.MlpModel  # type: ignore[no-any-return]


@pytest.mark.parametrize(
    ("valid_losses", "n_epochs", "early_stop_rounds", "expected_best_step", "expected_evals"),
    [
        ([0.5, 0.2, 0.8, 0.9], 6, 2, 2, 4),
        ([0.5, 0.1, 0.4, 0.6], 4, 10, 2, 4),
        ([0.8, 0.4, 0.9, 0.2, 0.5], 5, 5, 4, 5),
    ],
)
def test_fit_preserves_best_params_without_optional_deps(
    monkeypatch: pytest.MonkeyPatch,
    valid_losses: list[float],
    n_epochs: int,
    early_stop_rounds: int,
    expected_best_step: int,
    expected_evals: int,
) -> None:
    """Verify MlpModel.fit preserves best_params across non-improving eval steps without requiring torch."""
    mlp_cls = _load_mlp_model_isolated(monkeypatch)
    fake_torch = sys.modules["torch"]

    class _FakeNet:
        def __init__(self) -> None:
            self.weight: float = 0.0
            self.loaded_states: list[dict[str, float]] = []

        def eval(self) -> None:
            pass

        def __call__(self, x: Any) -> Any:
            return fake_torch.Tensor(np.full((len(x),), self.weight, dtype=np.float32))

        def state_dict(self) -> dict[str, float]:
            return {"w": self.weight}

        def load_state_dict(self, state: dict[str, float]) -> None:
            self.loaded_states.append(copy.deepcopy(state))
            self.weight = state["w"]

    model = mlp_cls.__new__(mlp_cls)
    model.device = "cpu"
    model.n_epochs = n_epochs
    model.early_stop_rounds = early_stop_rounds
    model.eval_steps = 1
    model.fitted = False
    model.feature_names = []
    model.best_step = None
    model.scheduler = None
    model.model = _FakeNet()

    step_counter = 0

    def fake_train_step(train_valid_data: Any, train_samples: int) -> float:
        nonlocal step_counter
        step_counter += 1
        model.model.weight = float(step_counter)
        return 0.1

    loss_iter = iter(valid_losses)
    model._train_step = fake_train_step
    model._loss_fn = lambda pred, target: fake_torch.Tensor(next(loss_iter))

    evaluation_results: dict[Segment, list[float]] = {}
    model.fit(DummyDataset(), evaluation_results=evaluation_results)

    assert model.fitted is True
    assert model.best_step == expected_best_step
    assert len(evaluation_results[Segment.VALID]) == expected_evals
    assert model.model.weight == float(expected_best_step)
    assert model.model.loaded_states == [{"w": float(expected_best_step)}]
