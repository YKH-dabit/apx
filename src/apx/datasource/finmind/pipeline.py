"""High-level pipeline: run_fetch_tick, run_tick_to_ohlcv."""

from __future__ import annotations

import gc
from datetime import date, timedelta
from pathlib import Path

import polars as pl

from apx.data import (
    DataSourcePipeline,
    HiveParquetSink,
    SchemaValidate,
    TimezoneNormalize,
)
from apx.data.schema import BASE_COLUMNS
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


def run_tick_to_ohlcv_chunked(
    *,
    symbol: str,
    data_dir: str | Path,
    base_path: str | Path,
    start_date: str,
    end_date: str,
    group_n: int = 1,
    instrument: dict | None = None,
    chunk_months: int = 1,
) -> object:
    """
    Memory-safe: process tick by month chunks, release memory between chunks.
    Use for large date ranges (e.g. years of data).
    """
    data_dir = Path(data_dir)
    base_path = Path(base_path)
    start = date.fromisoformat(start_date)
    end = date.fromisoformat(end_date)

    transforms = [
        ProcessTwFuturesTick(),
        TickToOHLCV(group_n=group_n),
        TimezoneNormalize(tz_source="Asia/Taipei"),
        SchemaValidate(),
    ]

    ohlcv_parts: list[pl.DataFrame] = []
    schema_extra: dict[str, dict] = {}

    # Process month by month
    chunk_start = start
    while chunk_start <= end:
        if chunk_start.month == 12:
            next_first = date(chunk_start.year + 1, 1, 1)
        else:
            next_first = date(chunk_start.year, chunk_start.month + 1, 1)
        chunk_end = min(next_first - timedelta(days=1), end)

        source = FinMindTickSource(
            data_dir=data_dir,
            symbol=symbol,
            start_date=chunk_start,
            end_date=chunk_end,
            instrument=instrument or {},
        )
        df = source.read()
        if not df.is_empty():
            for t in transforms:
                df = t.apply(df)
            if not df.is_empty():
                ohlcv_parts.append(df)
                # Collect schema_extra from TickToOHLCV
                for col in df.columns:
                    if col not in BASE_COLUMNS and col not in schema_extra:
                        ec = getattr(transforms[1], "extra_columns", {}) or {}
                        if col in ec:
                            schema_extra[col] = dict(ec[col])
                        else:
                            schema_extra[col] = {
                                "dtype": str(df[col].dtype),
                                "source": "raw",
                                "description": "",
                                "nullable": bool(df[col].null_count() > 0),
                            }
        del df
        gc.collect()

        chunk_start = next_first

    if not ohlcv_parts:
        from apx.data.pipeline import RunReport
        return RunReport(symbol=symbol, input_rows=0, output_rows=0, partitions_written=[])

    out = pl.concat(ohlcv_parts).sort("timestamp")
    del ohlcv_parts
    gc.collect()

    sink = HiveParquetSink(base_path=str(base_path), overwrite=True)
    summary = sink.write(
        out,
        symbol=symbol,
        asset_class="futures",
        metadata={
            "instrument": instrument or {},
            "pipeline_config": {
                "source_type": "FinMindTickSource",
                "transforms": [t.name for t in transforms],
            },
            "schema_extra": schema_extra,
        },
    )
    sink.update_catalog(summary)

    from apx.data.pipeline import RunReport
    return RunReport(
        symbol=symbol,
        input_rows=0,
        output_rows=summary.output_rows,
        partitions_written=summary.partitions_written,
    )
