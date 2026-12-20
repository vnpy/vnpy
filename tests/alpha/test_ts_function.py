from datetime import datetime, timedelta

import numpy as np
import polars as pl

from vnpy.alpha.dataset.ts_function import ts_cov
from vnpy.alpha.dataset.utility import DataProxy


def test_ts_cov_by_symbol_with_constant_windows() -> None:
    dates = [datetime(2025, 1, 1) + timedelta(days=i) for i in range(3)]
    df = pl.DataFrame({
        "datetime": [dt for dt in dates for _ in range(2)],
        "vt_symbol": ["A.LOCAL", "B.LOCAL"] * 3,
        "price": [10.0, 20.0, 10.0, 22.0, 12.0, 24.0],
        "volume": [1.0, 7.0, 3.0, 4.0, 3.0, 1.0],
    })
    keys = ["datetime", "vt_symbol"]
    price = DataProxy(df.select(*keys, "price"))
    volume = DataProxy(df.select(*keys, "volume").reverse())

    result = ts_cov(price, volume, 2).df

    # A has constant price in the first window and constant volume in the second.
    assert result.select(keys).equals(df.select(keys))
    np.testing.assert_allclose(result["data"].to_numpy(), [np.nan, np.nan, 0, -1.5, 0, -1.5])


def test_ts_cov_uses_only_complete_pairs() -> None:
    df = pl.DataFrame({
        "datetime": [datetime(2025, 1, 1) + timedelta(days=i) for i in range(3)],
        "vt_symbol": ["A.LOCAL"] * 3,
        "price": [10.0, 50.0, 12.0],
        "volume": [1.0, None, 5.0],
    })
    price = DataProxy(df.select("datetime", "vt_symbol", "price"))
    volume = DataProxy(df.select("datetime", "vt_symbol", "volume"))

    result = ts_cov(price, volume, 3).df

    # The two complete pairs are (10, 1) and (12, 5), with population covariance 2.
    np.testing.assert_allclose(result["data"].to_numpy(), [np.nan, np.nan, 2])
