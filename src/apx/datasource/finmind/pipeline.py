"""High-level pipeline: run_fetch_tick, run_tick_to_ohlcv."""

from __future__ import annotations

from pathlib import Path

from apx.data import (
    DataSourcePipeline,
    HiveParquetSink,
    SchemaValidate,
    TimezoneNormalize,
)
from apx.datasource.finmind.fetch import fetch_tick_range
from apx.datasource.finmind.process import ProcessTwFuturesTick
from apx.datasource.finmind.source import FinMindTickSource
from apx.datasource.finmind.tick_to_ohlcv import TickToOHLCV


async def run_fetch_tick(
    *,
    symbol: str,
    start_date: str,
    end_date: str,
    token: str,
    data_dir: str | Path = ".data",
    use_continuous_contract: bool = True,
    min_days_to_expire: int = 1,
) -> list[Path]:
    """
    Fetch tick for date range (with continuous contract). Writes to raw/.
    Returns list of written parquet paths.
    """
    return await fetch_tick_range(
        symbol=symbol,
        start_date=start_date,
        end_date=end_date,
        token=token,
        data_dir=data_dir,
        use_continuous_contract=use_continuous_contract,
        min_days_to_expire=min_days_to_expire,
        skip_sunday=True,
        use_cache=True,
    )


def run_tick_to_ohlcv(
    *,
    symbol: str,
    data_dir: str | Path,
    base_path: str | Path,
    start_date: str,
    end_date: str,
    group_n: int = 1,
    instrument: dict | None = None,
) -> object:
    """
    Run DataSourcePipeline: tick -> OHLCV -> HiveParquetSink.
    Returns RunReport.
    """
    data_dir = Path(data_dir)
    base_path = Path(base_path)
    source = FinMindTickSource(
        data_dir=data_dir,
        symbol=symbol,
        start_date=start_date,
        end_date=end_date,
        instrument=instrument or {},
    )
    transforms = [
        ProcessTwFuturesTick(),
        TickToOHLCV(group_n=group_n),
        TimezoneNormalize(tz_source="Asia/Taipei"),
        SchemaValidate(),
    ]
    sink = HiveParquetSink(base_path=str(base_path), overwrite=True)
    pipeline = DataSourcePipeline(source=source, transforms=transforms, sink=sink)
    return pipeline.run()
