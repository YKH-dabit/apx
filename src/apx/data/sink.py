"""Sink: write DataFrame to Hive-partitioned parquet and update catalog."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path

import polars as pl

from apx.data.asset_class import (
    get_time_partition,
    is_valid_asset_class,
    validate_symbol,
)


@dataclass
class WriteSummary:
    """Summary of a write operation."""

    symbol: str
    asset_class: str
    output_rows: int
    partitions_written: list[str]
    partition_details: dict[str, dict] = field(default_factory=dict)
    instrument: dict | None = None
    pipeline_config: dict | None = None
    schema_extra: dict[str, dict] = field(default_factory=dict)


class Sink(ABC):
    """Abstract sink for writing processed data."""

    @abstractmethod
    def write(
        self,
        df: pl.DataFrame,
        symbol: str,
        asset_class: str,
        metadata: dict | None = None,
    ) -> WriteSummary:
        """Write DataFrame to storage. Returns summary."""
        ...

    @abstractmethod
    def update_catalog(self, summary: WriteSummary) -> None:
        """Update catalog with write summary."""
        ...


class HiveParquetSink(Sink):
    """Write to Hive-partitioned parquet. Partition granularity by asset_class."""

    def __init__(
        self,
        base_path: str,
        compression: str = "zstd",
        row_group_size: int = 100_000,
        overwrite: bool = True,
    ):
        self.base_path = Path(base_path)
        self.compression = compression
        self.row_group_size = row_group_size
        self.overwrite = overwrite

    def write(
        self,
        df: pl.DataFrame,
        symbol: str,
        asset_class: str,
        metadata: dict | None = None,
    ) -> WriteSummary:
        metadata = metadata or {}
        if not is_valid_asset_class(asset_class):
            raise ValueError(f"Invalid asset_class: {asset_class}")
        validate_symbol(symbol, asset_class)

        partition_granularity = get_time_partition(asset_class)
        ts = df["timestamp"]

        if partition_granularity == "year":
            years = sorted(ts.dt.year().unique().to_list())
            partition_keys = [f"year={y}" for y in years]
        else:
            df_ym = df.select(
                pl.col("timestamp").dt.year().alias("_y"),
                pl.col("timestamp").dt.month().alias("_m"),
            ).unique()
            partition_keys = [
                f"year={row[0]}/month={row[1]:02d}"
                for row in sorted(df_ym.iter_rows(), key=lambda r: (r[0], r[1]))
            ]

        partition_details: dict[str, dict] = {}
        ac_path = self.base_path / f"asset_class={asset_class}" / f"symbol={symbol}"

        for pk in partition_keys:
            parts = pk.split("/")
            if len(parts) == 1:
                year = int(parts[0].split("=")[1])
                mask = ts.dt.year() == year
            else:
                year = int(parts[0].split("=")[1])
                month = int(parts[1].split("=")[1])
                mask = (ts.dt.year() == year) & (ts.dt.month() == month)

            part_df = df.filter(mask).sort("timestamp")
            if part_df.is_empty():
                continue

            if len(parts) == 1:
                part_dir = ac_path / f"year={year}"
            else:
                part_dir = ac_path / f"year={year}" / f"month={month:02d}"

            part_dir.mkdir(parents=True, exist_ok=True)
            out_path = part_dir / "data.parquet"

            if out_path.exists() and not self.overwrite:
                raise FileExistsError(f"Partition exists and overwrite=False: {out_path}")

            part_df.write_parquet(
                out_path,
                compression=self.compression,
                row_group_size=self.row_group_size,
            )
            size_bytes = out_path.stat().st_size
            start_ts = part_df["timestamp"][0]
            end_ts = part_df["timestamp"][-1]
            rel_path = str(out_path.relative_to(self.base_path)).replace("\\", "/")
            partition_details[pk] = {
                "path": rel_path,
                "rows": len(part_df),
                "start": _format_ts(start_ts),
                "end": _format_ts(end_ts),
                "size_bytes": size_bytes,
            }

        total_rows = len(df)
        instrument = metadata.get("instrument", {})
        pipeline_config = metadata.get("pipeline_config", {})
        schema_extra = metadata.get("schema_extra", {})

        return WriteSummary(
            symbol=symbol,
            asset_class=asset_class,
            output_rows=total_rows,
            partitions_written=partition_keys,
            partition_details=partition_details,
            instrument=instrument or None,
            pipeline_config=pipeline_config or None,
            schema_extra=schema_extra,
        )

    def update_catalog(self, summary: WriteSummary) -> None:
        """Update _catalog.json with write summary."""
        from apx.data.catalog import Catalog

        Catalog(self.base_path).update_partition(summary)


def _format_ts(ts_val: object) -> str:
    """Format timestamp for catalog ISO string."""
    if hasattr(ts_val, "item"):
        val = ts_val.item()
    elif isinstance(ts_val, pl.Series) and ts_val.len() > 0:
        val = ts_val[0]
    else:
        val = ts_val
    if hasattr(val, "isoformat"):
        s = val.isoformat()
        return s.replace("+00:00", "Z") if "+00:00" in s else (s + "Z" if "Z" not in s and "+" not in s else s)
    return str(val)
