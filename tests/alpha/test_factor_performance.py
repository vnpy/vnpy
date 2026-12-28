import numpy as np
import pandas as pd
import pytest

from vnpy.alpha.dataset.factor_performance import (
    _quantize_factor,
    prepare_factor_data,
)


def _make_sample_prices() -> pd.DataFrame:
    dates = pd.date_range("2024-01-01", periods=5, freq="B")
    assets = ["A", "B", "C", "D"]
    data = np.array(
        [
            [100.0, 200.0, 50.0, 80.0],
            [101.0, 198.0, 51.0, 82.0],
            [102.0, 202.0, 52.0, 81.0],
            [104.0, 201.0, 53.0, 83.0],
            [105.0, 205.0, 54.0, 85.0],
        ]
    )
    return pd.DataFrame(data, index=dates, columns=assets)


def _make_empty_multiindex() -> pd.MultiIndex:
    return pd.MultiIndex.from_arrays(
        [pd.DatetimeIndex([]), pd.Index([], dtype=object)],
        names=["date", "asset"],
    )


@pytest.mark.parametrize("max_loss", [0.35, 1.0])
def test_prepare_factor_data_empty_factor_raises(max_loss: float) -> None:
    prices = _make_sample_prices()
    empty_idx = _make_empty_multiindex()
    factor = pd.Series(dtype=float, index=empty_idx)
    label = pd.Series(dtype=float, index=empty_idx)

    with pytest.raises(ValueError, match="Factor data is empty"):
        prepare_factor_data(factor, label, prices, quantiles=2, max_loss=max_loss)


@pytest.mark.parametrize("fill_value", [np.nan, np.inf, -np.inf])
@pytest.mark.parametrize("max_loss", [0.35, 1.0])
def test_prepare_factor_data_all_nonfinite_factor_raises(
    fill_value: float,
    max_loss: float,
) -> None:
    prices = _make_sample_prices()
    idx = pd.MultiIndex.from_product([prices.index, prices.columns], names=["date", "asset"])
    factor = pd.Series(fill_value, index=idx, dtype=float)
    label = pd.Series(0.01, index=idx, dtype=float)

    with pytest.raises(ValueError, match="No valid factor data remains"):
        prepare_factor_data(factor, label, prices, quantiles=2, max_loss=max_loss)


@pytest.mark.parametrize("max_loss", [0.35, 1.0])
def test_prepare_factor_data_all_nan_label_raises(max_loss: float) -> None:
    prices = _make_sample_prices()
    idx = pd.MultiIndex.from_product([prices.index, prices.columns], names=["date", "asset"])
    factor = pd.Series(np.arange(len(idx), dtype=float), index=idx)
    label = pd.Series(np.nan, index=idx, dtype=float)

    with pytest.raises(ValueError, match="No valid factor data remains"):
        prepare_factor_data(factor, label, prices, quantiles=2, max_loss=max_loss)


def test_prepare_factor_data_all_dropped_by_quantization() -> None:
    prices = _make_sample_prices()
    idx = pd.MultiIndex.from_product([prices.index, prices.columns], names=["date", "asset"])
    # Identical cross-sectional values make pd.qcut fail for every date
    factor = pd.Series(1.0, index=idx, dtype=float)
    label = pd.Series(0.01, index=idx, dtype=float)

    with pytest.raises(ValueError, match="max_loss"):
        prepare_factor_data(factor, label, prices, quantiles=2, max_loss=0.35)

    with pytest.raises(ValueError, match="No valid factor data remains after quantization"):
        prepare_factor_data(factor, label, prices, quantiles=2, max_loss=1.0)


def test_quantize_factor_empty_dataframe_returns_empty_series() -> None:
    empty_idx = _make_empty_multiindex()
    empty_df = pd.DataFrame({"factor": pd.Series(dtype=float, index=empty_idx)})

    result = _quantize_factor(empty_df, quantiles=5, no_raise=True)

    assert isinstance(result, pd.Series)
    assert result.empty
    assert result.dtype == float
    assert result.name == "factor_quantile"


def test_prepare_factor_data_valid_input() -> None:
    prices = _make_sample_prices()
    idx = pd.MultiIndex.from_product([prices.index[:-1], prices.columns], names=["date", "asset"])
    factor = pd.Series(np.tile([1.0, 2.0, 3.0, 4.0], len(prices.index) - 1), index=idx)
    label = pd.Series(0.01, index=idx, dtype=float)

    result = prepare_factor_data(factor, label, prices, quantiles=2, max_loss=0.35)

    assert list(result.columns) == ["label", "1D", "factor", "factor_quantile"]
    assert len(result) == len(idx)
    assert set(result["factor_quantile"].unique()) == {1, 2}
