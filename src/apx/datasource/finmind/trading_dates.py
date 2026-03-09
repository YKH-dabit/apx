"""Trading dates: extract unique dates from dataset. Standalone, not in pipeline."""

from __future__ import annotations

from pathlib import Path

import polars as pl


def trading_dates(df: pl.DataFrame, date_col: str = "date") -> pl.DataFrame:
    """Extract unique dates from dataset."""
    if date_col not in df.columns:
        return pl.DataFrame()
    return df.select(pl.col(date_col).unique().sort())


async def run_trading_dates(
    *,
    token: str,
    data_dir: str | Path = ".data",
    symbol: str = "TX",
    start_date: str = "2018-01-01",
    end_date: str = "2026-03-01",
) -> pl.DataFrame:
    """
    Fetch Taiwan futures daily, extract trading dates. Writes to {data_dir}/trading_dates.parquet.
    Standalone - not part of DataSourcePipeline.
    """
    from apx.datasource.finmind.api import fetch_raw
    from apx.datasource.finmind.continuous_contract import extend_futures

    data_dir = Path(data_dir)
    df = await fetch_raw(
        token=token,
        dataset="TaiwanFuturesDaily",
        data_id=symbol,
        start_date=start_date,
        end_date=end_date,
    )
    if df.height == 0:
        return pl.DataFrame()
    df_ext = extend_futures(df)
    result = trading_dates(df_ext, date_col="date")
    data_dir.mkdir(parents=True, exist_ok=True)
    result.write_parquet(data_dir / "trading_dates.parquet")
    return result
