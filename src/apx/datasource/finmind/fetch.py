"""Fetch tick data from FinMind API with cache and continuous contract support."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path

import polars as pl

from apx.datasource.finmind.api import fetch_raw
from apx.datasource.finmind.continuous_contract import (
    extend_futures,
    get_continuous_contract_series,
    get_contract_for_date,
)
from apx.datasource.finmind.process import ProcessTwFuturesTick

TAIWAN_FUTURES_TICK_API = "TaiwanFuturesTick"
TAIWAN_FUTURES_DAILY_API = "TaiwanFuturesDaily"


def _single_day_path(data_dir: Path, symbol: str, start_date: str) -> Path:
    return data_dir / "taiwan_futures_tick" / "raw" / symbol / f"{start_date}.parquet"


def _apply_transforms(
    df: pl.DataFrame,
    transforms: list[Callable[[pl.DataFrame], pl.DataFrame]] | None,
) -> pl.DataFrame:
    if not transforms:
        return df
    for fn in transforms:
        df = fn(df)
    return df


def _create_pick_contract(target: str) -> Callable[[pl.DataFrame], pl.DataFrame]:
    def pick(df: pl.DataFrame) -> pl.DataFrame:
        if "contract_date" not in df.columns:
            return df
        return df.filter(pl.col("contract_date") == target)
    return pick


async def fetch_tick_single_day(
    *,
    symbol: str,
    start_date: str,
    token: str,
    data_dir: str | Path = ".data",
    transform: list[Callable[[pl.DataFrame], pl.DataFrame]] | None = None,
    use_cache: bool = True,
) -> pl.DataFrame:
    """
    Fetch tick for one day. Cache to {data_dir}/taiwan_futures_tick/raw/{symbol}/{date}.parquet.
    """
    data_dir = Path(data_dir)
    path_raw = _single_day_path(data_dir, symbol, start_date)
    path_raw.parent.mkdir(parents=True, exist_ok=True)

    if use_cache and path_raw.exists():
        return pl.read_parquet(path_raw)

    df_raw = await fetch_raw(
        token=token,
        dataset=TAIWAN_FUTURES_TICK_API,
        data_id=symbol,
        start_date=start_date,
        end_date=None,
    )

    if df_raw.height == 0:
        return df_raw

    df_to_write = _apply_transforms(df_raw, transform) if transform else df_raw
    if df_to_write.height > 0:
        df_to_write.write_parquet(path_raw)
    return df_to_write


async def build_pick_contracte_date_map(
    *,
    symbol: str,
    start_date: str,
    end_date: str,
    token: str,
    min_days_to_expire: int = 1,
) -> dict[str, str]:
    """
    Build date -> contract_date map for continuous contract. All in-memory.
    """
    df_daily = await fetch_raw(
        token=token,
        dataset=TAIWAN_FUTURES_DAILY_API,
        data_id=symbol,
        start_date=start_date,
        end_date=end_date,
    )
    if df_daily.height == 0:
        return {}
    df_extended = extend_futures(df_daily)
    df_continuous = get_continuous_contract_series(
        df_extended,
        min_days_to_expire=min_days_to_expire,
        date_col="date",
    )
    date_series = df_continuous["date"]
    if date_series.dtype == pl.Date:
        dates = [d.strftime("%Y-%m-%d") for d in date_series.to_list()]
    else:
        dates = [str(d)[:10] for d in date_series.to_list()]
    contracts = df_continuous["contract_date"].cast(pl.String).to_list()
    return dict(zip(dates, contracts))


async def fetch_tick_range(
    *,
    symbol: str,
    start_date: str,
    end_date: str,
    token: str,
    data_dir: str | Path = ".data",
    use_continuous_contract: bool = True,
    min_days_to_expire: int = 1,
    skip_sunday: bool = True,
    use_cache: bool = True,
) -> list[Path]:
    """
    Fetch tick for date range. Uses continuous contract map when use_continuous_contract=True.
    Returns list of written parquet paths.
    """
    data_dir = Path(data_dir)
    start = date.fromisoformat(start_date)
    end = date.fromisoformat(end_date)

    pick_map: dict[str, str] = {}
    sorted_dates: list[str] = []
    if use_continuous_contract:
        pick_map = await build_pick_contracte_date_map(
            symbol=symbol,
            start_date=start_date,
            end_date=end_date,
            token=token,
            min_days_to_expire=min_days_to_expire,
        )
        sorted_dates = sorted(pick_map.keys())

    dates: list[str] = []
    d = start
    while d <= end:
        if skip_sunday and d.weekday() == 6:
            d += timedelta(days=1)
            continue
        dates.append(d.strftime("%Y-%m-%d"))
        d += timedelta(days=1)

    process = ProcessTwFuturesTick()
    written: list[Path] = []
    for dt in dates:
        target = get_contract_for_date(dt, pick_map, sorted_dates) if pick_map else None
        transform = (
            [lambda df: process.apply(df), _create_pick_contract(target)]
            if target
            else [lambda df: process.apply(df)]
        )
        _ = await fetch_tick_single_day(
            symbol=symbol,
            start_date=dt,
            token=token,
            data_dir=data_dir,
            transform=transform,
            use_cache=use_cache,
        )
        path = _single_day_path(data_dir, symbol, dt)
        if path.exists():
            written.append(path)
    return written
