"""
Cross Section Operators
"""

import polars as pl

from .utility import DataProxy


def cs_rank(feature: DataProxy) -> DataProxy:
    """Calculate WorldQuant cross-sectional rank (method=min, pct=True)."""
    df: pl.DataFrame = (
        feature.df
        .with_columns(pl.col("data").fill_nan(None).alias("data"))
        .select(
            pl.col("datetime"),
            pl.col("vt_symbol"),
            (
                pl.col("data").rank(method="min").over("datetime")
                / pl.col("data").count().over("datetime")
            ).alias("data"),
        )
    )
    return DataProxy(df)


def cs_mean(feature: DataProxy) -> DataProxy:
    """Calculate cross-sectional mean"""
    df: pl.DataFrame = feature.df.select(
        pl.col("datetime"),
        pl.col("vt_symbol"),
        pl.col("data").fill_nan(None).mean().over("datetime")
    )
    return DataProxy(df)


def cs_std(feature: DataProxy) -> DataProxy:
    """Calculate cross-sectional standard deviation"""
    df: pl.DataFrame = feature.df.select(
        pl.col("datetime"),
        pl.col("vt_symbol"),
        pl.col("data").fill_nan(None).std().over("datetime")
    )
    return DataProxy(df)


def cs_sum(feature: DataProxy) -> DataProxy:
    """Calculate cross-sectional sum of non-missing values"""
    data: pl.Expr = pl.col("data").fill_nan(None)
    df: pl.DataFrame = feature.df.select(
        pl.col("datetime"),
        pl.col("vt_symbol"),
        # Polars sums an all-null group to 0, which would look like a real signal.
        pl.when(data.count().over("datetime") > 0)
        .then(data.sum().over("datetime"))
        .alias("data")
    )
    return DataProxy(df)


def cs_scale(feature: DataProxy) -> DataProxy:
    """Scale by the sum of absolute values of non-missing signals at each datetime."""
    data: pl.Expr = pl.col("data").fill_nan(None)
    sum_abs: pl.Expr = data.abs().sum().over("datetime")
    df: pl.DataFrame = feature.df.select(
        "datetime",
        "vt_symbol",
        # Dividing by one keeps both zeros and nulls in a zero-sum cross section.
        (data / sum_abs.replace(0, 1)).alias("data"),
    )

    return DataProxy(df)
