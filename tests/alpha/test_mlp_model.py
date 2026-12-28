from typing import get_type_hints

import pytest

torch = pytest.importorskip("torch")
pytest.importorskip("sklearn")

import torch.nn as nn  # noqa: E402

from vnpy.alpha.model.models.mlp_model import MlpModel, MlpNetwork  # noqa: E402


@pytest.mark.parametrize("output_size", [1, 3])
def test_mlp_network_empty_hidden_sizes(output_size: int) -> None:
    network = MlpNetwork(input_size=4, output_size=output_size, hidden_sizes=())

    linear_layers = [m for m in network.network if isinstance(m, nn.Linear)]
    batchnorm_layers = [m for m in network.network if isinstance(m, nn.BatchNorm1d)]

    assert len(linear_layers) == 1
    assert linear_layers[0].in_features == 4
    assert linear_layers[0].out_features == output_size
    assert batchnorm_layers == []

    network.eval()
    with torch.no_grad():
        output = network(torch.randn(5, 4))

    assert output.shape == (5, output_size)
    assert torch.isfinite(output).all()


@pytest.mark.parametrize(
    ("hidden_sizes", "expected_dims"),
    [
        ((256,), [(4, 256), (256, 2)]),
        ((16, 8), [(4, 16), (16, 8), (8, 2)]),
    ],
)
def test_mlp_network_hidden_sizes(
    hidden_sizes: tuple[int, ...],
    expected_dims: list[tuple[int, int]],
) -> None:
    network = MlpNetwork(input_size=4, output_size=2, hidden_sizes=hidden_sizes)

    linear_dims = [
        (m.in_features, m.out_features)
        for m in network.network
        if isinstance(m, nn.Linear)
    ]
    assert linear_dims == expected_dims

    network.eval()
    with torch.no_grad():
        output = network(torch.randn(5, 4))

    assert output.shape == (5, 2)


@pytest.mark.parametrize(
    ("hidden_sizes", "expected_last_in"),
    [
        ((), 4),
        ((16, 8), 8),
    ],
)
def test_mlp_model_hidden_sizes(
    hidden_sizes: tuple[int, ...],
    expected_last_in: int,
) -> None:
    model = MlpModel(input_size=4, hidden_sizes=hidden_sizes, seed=42)

    assert model.hidden_sizes == hidden_sizes
    linear_layers = [m for m in model.model.network if isinstance(m, nn.Linear)]
    assert linear_layers[-1].in_features == expected_last_in
    assert linear_layers[-1].out_features == 1

    preds = model._predict_batch(torch.randn(5, 4))
    assert preds.shape == (5,)


def test_hidden_sizes_type_annotations() -> None:
    assert get_type_hints(MlpNetwork.__init__)["hidden_sizes"] == tuple[int, ...]
    assert get_type_hints(MlpModel.__init__)["hidden_sizes"] == tuple[int, ...]
