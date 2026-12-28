from datetime import datetime

import polars as pl
import pytest

torch = pytest.importorskip("torch")
pytest.importorskip("sklearn")

from vnpy.alpha import Segment  # noqa: E402
from vnpy.alpha.model.models.mlp_model import MlpModel  # noqa: E402


class DummyDataset:
    """Minimal dataset stub providing deterministic train/valid DataFrames."""

    def __init__(self, n_samples: int = 200) -> None:
        self._df: pl.DataFrame = pl.DataFrame(
            {
                "datetime": [datetime(2025, 1, 1)] * n_samples,
                "vt_symbol": [f"S{i:03d}" for i in range(n_samples)],
                "f1": [float(i % 5) for i in range(n_samples)],
                "f2": [float((i + 2) % 5) for i in range(n_samples)],
                "label": [10.0] * n_samples,
            }
        )

    def fetch_learn(self, segment: Segment) -> pl.DataFrame:
        return self._df

    def fetch_infer(self, segment: Segment) -> pl.DataFrame:
        return self._df


def test_fit_partial_final_eval_window_train_loss() -> None:
    """Final partial eval window divides accumulated train loss by actual steps, not eval_steps."""
    dataset = DummyDataset(n_samples=200)
    model = MlpModel(
        input_size=2,
        hidden_sizes=(4,),
        lr=0.0,
        n_epochs=5,
        batch_size=200,
        early_stop_rounds=10,
        eval_steps=4,
        seed=42,
    )

    raw_losses: list[float] = []
    orig_train_step = model._train_step

    def tracked_train_step(
        train_valid_data: dict[str, dict[Segment, torch.Tensor]],
        train_samples: int,
    ) -> float:
        loss: float = orig_train_step(train_valid_data, train_samples)
        raw_losses.append(loss)
        return loss

    model._train_step = tracked_train_step  # type: ignore[method-assign]

    results: dict[Segment, list[float]] = {}
    model.fit(dataset, evaluation_results=results)  # type: ignore[arg-type]

    assert len(raw_losses) == 5
    assert len(results[Segment.TRAIN]) == 2
    assert results[Segment.TRAIN][0] == pytest.approx(sum(raw_losses[:4]) / 4)
    assert results[Segment.TRAIN][1] == pytest.approx(raw_losses[4])
    # With lr=0.0 the true per-step loss is stable; final eval must not be ~1/4 of first eval
    assert results[Segment.TRAIN][1] / results[Segment.TRAIN][0] == pytest.approx(1.0, rel=0.1)


@pytest.mark.parametrize(
    ("n_epochs", "eval_steps", "expected_windows"),
    [
        (5, 4, [4, 1]),
        (7, 4, [4, 3]),
        (3, 10, [3]),
        (8, 4, [4, 4]),
    ],
)
def test_fit_train_loss_denominator_across_eval_windows(
    n_epochs: int,
    eval_steps: int,
    expected_windows: list[int],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Each evaluation window averages train_loss over its actual accumulated step count."""
    dataset = DummyDataset(n_samples=8)
    model = MlpModel(
        input_size=2,
        hidden_sizes=(4,),
        lr=0.0,
        n_epochs=n_epochs,
        batch_size=4,
        early_stop_rounds=20,
        eval_steps=eval_steps,
        seed=42,
    )

    step_losses: list[float] = [float(i * 10) for i in range(1, n_epochs + 1)]
    loss_iter = iter(step_losses)
    monkeypatch.setattr(
        model,
        "_train_step",
        lambda train_valid_data, train_samples: next(loss_iter),
    )

    results: dict[Segment, list[float]] = {}
    model.fit(dataset, evaluation_results=results)  # type: ignore[arg-type]

    expected_means: list[float] = []
    offset: int = 0
    for window_size in expected_windows:
        window = step_losses[offset: offset + window_size]
        expected_means.append(sum(window) / window_size)
        offset += window_size

    assert results[Segment.TRAIN] == pytest.approx(expected_means)


def test_evaluate_step_default_and_explicit_batch_count() -> None:
    """_evaluate_step defaults denominator to eval_steps and honors explicit eval_batch_count."""
    model = MlpModel(
        input_size=2,
        hidden_sizes=(4,),
        eval_steps=4,
        seed=42,
    )
    train_valid_data: dict[str, dict[Segment, torch.Tensor]] = {
        "x": {Segment.VALID: torch.tensor([[1.0, 2.0], [3.0, 4.0]])},
        "y": {Segment.VALID: torch.tensor([1.0, 2.0])},
    }

    default_results: dict[Segment, list[float]] = {Segment.TRAIN: [], Segment.VALID: []}
    model._evaluate_step(
        train_valid_data,
        default_results,
        step=4,
        train_loss=12.0,
        early_stop_count=0,
        best_valid_score=float("inf"),
    )
    assert default_results[Segment.TRAIN] == [pytest.approx(3.0)]

    explicit_results: dict[Segment, list[float]] = {Segment.TRAIN: [], Segment.VALID: []}
    model._evaluate_step(
        train_valid_data,
        explicit_results,
        step=6,
        train_loss=12.0,
        early_stop_count=0,
        best_valid_score=float("inf"),
        eval_batch_count=2,
    )
    assert explicit_results[Segment.TRAIN] == [pytest.approx(6.0)]
