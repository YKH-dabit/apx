"""TickToOHLCV: aggregate tick to OHLCV bars."""

from __future__ import annotations

import polars as pl

from apx.data.transforms import Transform


class TickToOHLCV(Transform):
    """
    Aggregate futures tick to OHLCV by minute.

    Input: match_time, price, volume (optionally contract_date).
    Output: timestamp, open, high, low, close, volume + optional vwap, tick_count, stddev, skewness, kurtosis.
    midx := (hour * 60 + minute) // group_n
    """

    def __init__(self, group_n: int = 1):
        self.group_n = group_n

    @property
    def name(self) -> str:
        return "TickToOHLCV"

    @property
    def description(self) -> str:
        return f"Aggregate tick to {self.group_n}-min OHLCV bars"

    @property
    def extra_columns(self) -> dict[str, dict]:
        return {
            "vwap": {
                "dtype": "float64",
                "source": "computed",
                "description": "Volume-weighted average price",
                "nullable": False,
                "compute_transform": "TickToOHLCV",
            },
            "tick_count": {
                "dtype": "int64",
                "source": "computed",
                "description": "Number of ticks in bar",
                "nullable": False,
                "compute_transform": "TickToOHLCV",
            },
            "stddev": {
                "dtype": "float64",
                "source": "computed",
                "description": "Price std dev in bar",
                "nullable": False,
                "compute_transform": "TickToOHLCV",
            },
            "skewness": {
                "dtype": "float64",
                "source": "computed",
                "description": "Price skewness in bar",
                "nullable": False,
                "compute_transform": "TickToOHLCV",
            },
            "kurtosis": {
                "dtype": "float64",
                "source": "computed",
                "description": "Price kurtosis in bar",
                "nullable": False,
                "compute_transform": "TickToOHLCV",
            },
        }

    def apply(self, df: pl.DataFrame) -> pl.DataFrame:
        if "match_time" not in df.columns or "price" not in df.columns or "volume" not in df.columns:
            return df
        if df.is_empty():
            return df

        time_col = "match_time"
        res = (
            df.with_columns(
                pl.col(time_col).dt.date().alias("_date"),
                (
                    (
                        pl.col(time_col).dt.hour().cast(pl.Int32) * 60
                        + pl.col(time_col).dt.minute().cast(pl.Int32)
                    )
                    // self.group_n
                ).alias("midx"),
            )
            .group_by("_date", "midx")
            .agg(
                (
                    pl.col("_date").first().cast(pl.Datetime)
                    + pl.duration(minutes=pl.col("midx").first() * self.group_n)
                ).alias("timestamp"),
                pl.col("price").sort_by(pl.col(time_col)).first().alias("open"),
                pl.col("price").max().alias("high"),
                pl.col("price").min().alias("low"),
                pl.col("price").sort_by(pl.col(time_col)).last().alias("close"),
                pl.col("volume").sum().alias("volume"),
                pl.len().alias("tick_count"),
                (
                    (pl.col("price") * pl.col("volume")).sum()
                    / pl.col("volume").sum()
                ).alias("vwap"),
                pl.col("price").std().alias("stddev"),
                pl.col("price").skew().alias("skewness"),
                pl.col("price").kurtosis(fisher=True, bias=False).alias("kurtosis"),
            )
            .with_columns([
                pl.col("stddev").fill_null(0),
                pl.col("skewness").fill_null(0),
            ])
            .sort("_date", "midx")
            .drop("_date", "midx")
        )
        return res
