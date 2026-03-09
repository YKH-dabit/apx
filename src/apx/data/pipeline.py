"""DataSourcePipeline: Source -> Transform[] -> Sink."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING

import polars as pl

if TYPE_CHECKING:
    from apx.data.sources import Source
    from apx.data.transforms import Transform
    from apx.data.sink import Sink


@dataclass
class QualityReport:
    """Quality metrics from dry run."""

    null_counts: dict[str, int] = field(default_factory=dict)
    gap_count: int = 0
    gap_positions: list[int] = field(default_factory=list)
    outlier_count: int = 0
    outlier_positions: list[int] = field(default_factory=list)
    ohlc_violations: int = 0
    duplicate_timestamps: int = 0


@dataclass
class RunReport:
    """Report from pipeline.run()."""

    symbol: str
    input_rows: int
    output_rows: int
    partitions_written: list[str]
    gaps_detected: int = 0
    gaps_filled: int = 0
    outliers_detected: int = 0
    outliers_handled: int = 0
    schema_valid: bool = True
    warnings: list[str] = field(default_factory=list)
    duration_seconds: float = 0
    timestamp: str = ""


@dataclass
class DryRunReport:
    """Report from pipeline.dry_run()."""

    schema: dict
    row_count: int
    time_range: tuple[str, str]
    sample: pl.DataFrame
    quality: QualityReport
    warnings: list[str] = field(default_factory=list)


def _compute_quality(df: pl.DataFrame) -> QualityReport:
    """Compute quality metrics from DataFrame."""
    q = QualityReport()
    if df.is_empty():
        return q
    for col in df.columns:
        n = df[col].null_count()
        if n > 0:
            q.null_counts[col] = int(n)
    if "timestamp" in df.columns:
        diff_expr = pl.col("timestamp").diff()
        diff_df = df.select(diff_expr.alias("_diff"))
        diff_s = diff_df["_diff"]
        dup_mask = (diff_s.dt.total_microseconds() == 0) & diff_s.is_not_null()
        q.duplicate_timestamps = int(dup_mask.sum() or 0)
        gap_mask = diff_s.dt.total_minutes() > 1
        q.gap_count = int(gap_mask.sum() or 0)
        try:
            q.gap_positions = gap_mask.arg_true().head(20).to_list()
        except Exception:
            q.gap_positions = []
    if "open" in df.columns and "high" in df.columns and "low" in df.columns and "close" in df.columns:
        bad = (
            (df["low"] > df["open"])
            | (df["low"] > df["close"])
            | (df["high"] < df["open"])
            | (df["high"] < df["close"])
        )
        q.ohlc_violations = int(bad.sum() or 0)
    return q


class DataSourcePipeline:
    """Assemble Source + Transforms + Sink and execute."""

    def __init__(
        self,
        source: Source,
        transforms: list[Transform],
        sink: Sink,
    ):
        self.source = source
        self.transforms = transforms
        self.sink = sink

    def run(self) -> RunReport:
        """Execute full pipeline: read -> transform -> write -> update catalog."""

        t0 = time.perf_counter()
        df = self.source.read()
        input_rows = len(df)
        gaps_detected = 0
        gaps_filled = 0
        outliers_detected = 0
        outliers_handled = 0
        schema_valid = True
        warnings: list[str] = []

        for t in self.transforms:
            df = t.apply(df)
            if hasattr(t, "last_gaps_detected"):
                gaps_detected += getattr(t, "last_gaps_detected", 0)
                gaps_filled += getattr(t, "last_gaps_filled", 0)
            if hasattr(t, "last_outliers_detected"):
                outliers_detected += getattr(t, "last_outliers_detected", 0)
                outliers_handled += getattr(t, "last_outliers_handled", 0)

        output_rows = len(df)
        from apx.data.schema import BASE_COLUMNS

        extra_names = [c for c in df.columns if c not in BASE_COLUMNS]
        schema_extra: dict[str, dict] = {}

        if hasattr(self.source, "extra_columns"):
            for k, v in (getattr(self.source, "extra_columns") or {}).items():
                if k in extra_names:
                    schema_extra[k] = dict(v)

        for t in self.transforms:
            ec = getattr(t, "extra_columns", None) or {}
            for k, v in ec.items():
                if k in extra_names:
                    schema_extra[k] = dict(v)

        for col in extra_names:
            if col not in schema_extra:
                dtype_str = str(df[col].dtype) if col in df.columns else "unknown"
                schema_extra[col] = {
                    "dtype": dtype_str,
                    "source": "raw",
                    "description": "",
                    "nullable": bool(df[col].null_count() > 0) if col in df.columns else False,
                }

        summary = self.sink.write(
            df,
            symbol=self.source.symbol,
            asset_class=self.source.asset_class,
            metadata={
                "instrument": self.source.metadata().get("instrument", {}),
                "pipeline_config": {
                    "source_type": self.source.metadata().get("source_type", "Source"),
                    "transforms": [x.name for x in self.transforms],
                },
                "schema_extra": schema_extra,
            },
        )
        self.sink.update_catalog(summary)
        duration = time.perf_counter() - t0
        now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        return RunReport(
            symbol=self.source.symbol,
            input_rows=input_rows,
            output_rows=output_rows,
            partitions_written=summary.partitions_written,
            gaps_detected=gaps_detected,
            gaps_filled=gaps_filled,
            outliers_detected=outliers_detected,
            outliers_handled=outliers_handled,
            schema_valid=schema_valid,
            warnings=warnings,
            duration_seconds=duration,
            timestamp=now,
        )

    def dry_run(self, sample_n: int = 5) -> DryRunReport:
        """Run Source + Transforms only, no write. Returns report with sample and quality."""
        df = self.source.read()
        for t in self.transforms:
            df = t.apply(df)
        schema = {c: str(df[c].dtype) for c in df.columns}
        row_count = len(df)
        if df.is_empty():
            time_range = ("", "")
        else:
            ts_min = df["timestamp"].min()
            ts_max = df["timestamp"].max()
            time_range = (
                str(ts_min) if ts_min is not None else "",
                str(ts_max) if ts_max is not None else "",
            )
        sample = df.head(sample_n)
        quality = _compute_quality(df)
        return DryRunReport(
            schema=schema,
            row_count=row_count,
            time_range=time_range,
            sample=sample,
            quality=quality,
        )

    @classmethod
    def from_config(cls, path: str | Path) -> DataSourcePipeline:
        """Load pipeline from TOML config file."""
        import tomllib
        from apx.data.sources import CSVSource, ParquetSource
        from apx.data.transforms import (
            TimezoneNormalize,
            ResampleOHLCV,
            SessionFilter,
            GapFill,
            OutlierFilter,
            SchemaValidate,
        )
        from apx.data.sink import HiveParquetSink

        path = Path(path)
        raw = path.read_bytes()
        config = tomllib.loads(raw.decode("utf-8"))
        source_cfg = config.get("source", {})
        source_type = source_cfg.get("type", "CSVSource")
        if source_type == "CSVSource":
            source = CSVSource(
                path=source_cfg["path"],
                symbol=source_cfg["symbol"],
                asset_class=source_cfg["asset_class"],
                timestamp_col=source_cfg.get("timestamp_col", "timestamp"),
                timestamp_format=source_cfg.get("timestamp_format"),
                tz_source=source_cfg.get("tz_source", "UTC"),
                column_map=source_cfg.get("column_map", {}),
                instrument=source_cfg.get("instrument", {}),
            )
        elif source_type == "ParquetSource":
            source = ParquetSource(
                path=source_cfg["path"],
                symbol=source_cfg["symbol"],
                asset_class=source_cfg["asset_class"],
                timestamp_col=source_cfg.get("timestamp_col", "timestamp"),
                tz_source=source_cfg.get("tz_source", "UTC"),
                column_map=source_cfg.get("column_map", {}),
                instrument=source_cfg.get("instrument", {}),
            )
        else:
            raise ValueError(f"Unknown source type: {source_type}")
        transforms = []
        for tc in config.get("transforms", []):
            ttype = tc.get("type")
            if ttype == "TimezoneNormalize":
                transforms.append(TimezoneNormalize(tz_source=tc.get("tz_source", "UTC")))
            elif ttype == "ResampleOHLCV":
                transforms.append(
                    ResampleOHLCV(
                        source_freq=tc.get("source_freq"),
                        target_freq=tc.get("target_freq", "1min"),
                    )
                )
            elif ttype == "SessionFilter":
                transforms.append(
                    SessionFilter(
                        start_time=tc.get("start_time", "09:30"),
                        end_time=tc.get("end_time", "16:00"),
                        tz=tc.get("tz", "US/Eastern"),
                        exclude_dates=tc.get("exclude_dates"),
                    )
                )
            elif ttype == "GapFill":
                transforms.append(
                    GapFill(
                        method=tc.get("method", "forward"),
                        max_gap=tc.get("max_gap", 5),
                        fill_volume=tc.get("fill_volume", 0),
                    )
                )
            elif ttype == "OutlierFilter":
                transforms.append(
                    OutlierFilter(
                        method=tc.get("method", "zscore"),
                        threshold=tc.get("threshold", 5.0),
                        action=tc.get("action", "cap"),
                    )
                )
            elif ttype == "SchemaValidate":
                transforms.append(SchemaValidate())
        sink_cfg = config.get("sink", {})
        sink = HiveParquetSink(
            base_path=sink_cfg.get("base_path", "data/processed/"),
            compression=sink_cfg.get("compression", "zstd"),
            row_group_size=sink_cfg.get("row_group_size", 100_000),
            overwrite=sink_cfg.get("overwrite", True),
        )
        return cls(source=source, transforms=transforms, sink=sink)
