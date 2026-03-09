"""Process Taiwan futures tick: ProcessTwFuturesTick transform."""

from __future__ import annotations

import polars as pl

from apx.data.transforms import Transform


class ProcessTwFuturesTick(Transform):
    """
    Process Taiwan futures tick data.

    - Converts date string to timestamp (match_time), raw format "2020-04-01 00:00:01" is UTC+8
    - Renames date -> match_time
    - Divides volume by 2
    - Removes rows where contract_date matches */* or *W*
    """

    @property
    def name(self) -> str:
        return "ProcessTwFuturesTick"

    @property
    def description(self) -> str:
        return "Process Taiwan futures tick: date->match_time, volume/2, filter contract_date"

    def apply(self, df: pl.DataFrame) -> pl.DataFrame:
        if "date" not in df.columns:
            return df
        return (
            df.with_columns(
                pl.col("date").str.to_datetime().alias("match_time"),
            )
            .drop("date")
            .with_columns(pl.col("volume") / 2)
            .filter(
                ~pl.col("contract_date").str.contains("/")
                & ~pl.col("contract_date").str.contains("W"),
            )
        )
