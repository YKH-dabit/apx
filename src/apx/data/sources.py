"""Source: read raw data from CSV, Parquet, or multiple files."""

from __future__ import annotations

import glob
from abc import ABC, abstractmethod
from pathlib import Path

import polars as pl


class Source(ABC):
    """Abstract source for reading raw data."""

    @property
    @abstractmethod
    def symbol(self) -> str:
        """Symbol identifier."""
        ...

    @property
    @abstractmethod
    def asset_class(self) -> str:
        """Asset class (futures, equity, crypto)."""
        ...

    @abstractmethod
    def read(self) -> pl.DataFrame:
        """Read and return raw DataFrame."""
        ...

    @abstractmethod
    def metadata(self) -> dict:
        """Return metadata (instrument, etc)."""
        ...


class CSVSource(Source):
    """Read from CSV file with column mapping and timestamp parsing."""

    def __init__(
        self,
        path: str,
        symbol: str,
        asset_class: str,
        timestamp_col: str,
        timestamp_format: str | None = None,
        tz_source: str = "UTC",
        column_map: dict[str, str] | None = None,
        delimiter: str = ",",
        encoding: str = "utf-8",
        instrument: dict | None = None,
    ):
        self.path = Path(path)
        self._symbol = symbol
        self._asset_class = asset_class
        self.timestamp_col = timestamp_col
        self.timestamp_format = timestamp_format
        self.tz_source = tz_source
        self.column_map = column_map or {}
        self.delimiter = delimiter
        self.encoding = encoding
        self.instrument = instrument or {}

    @property
    def symbol(self) -> str:
        return self._symbol

    @property
    def asset_class(self) -> str:
        return self._asset_class

    def read(self) -> pl.DataFrame:
        df = pl.read_csv(
            self.path,
            separator=self.delimiter,
            encoding=self.encoding,
        )
        if self.column_map:
            rename = {k: v for k, v in self.column_map.items() if k in df.columns}
            df = df.rename(rename)
        ts_col = self.column_map.get(self.timestamp_col, self.timestamp_col)
        if ts_col not in df.columns:
            ts_col = self.timestamp_col
        if ts_col in df.columns and ts_col != "timestamp":
            if self.timestamp_format:
                df = df.with_columns(
                    pl.col(ts_col)
                    .str.to_datetime(format=self.timestamp_format)
                    .dt.replace_time_zone(self.tz_source)
                    .dt.convert_time_zone("UTC")
                    .alias("timestamp")
                )
            else:
                df = df.with_columns(
                    pl.col(ts_col)
                    .cast(pl.Datetime("us"))
                    .dt.replace_time_zone(self.tz_source)
                    .dt.convert_time_zone("UTC")
                    .alias("timestamp")
                )
            df = df.drop(ts_col)
        elif "timestamp" in df.columns:
            ts = df["timestamp"]
            if ts.dtype == pl.String:
                if self.timestamp_format:
                    df = df.with_columns(
                        pl.col("timestamp")
                        .str.to_datetime(format=self.timestamp_format)
                        .dt.replace_time_zone(self.tz_source)
                        .dt.convert_time_zone("UTC")
                    )
                else:
                    df = df.with_columns(
                        pl.col("timestamp").str.to_datetime().dt.convert_time_zone("UTC")
                    )
            elif ts.dtype == pl.Datetime and getattr(ts.dtype, "time_zone", None) != "UTC":
                df = df.with_columns(
                    pl.col("timestamp")
                    .dt.replace_time_zone(self.tz_source)
                    .dt.convert_time_zone("UTC")
                )
        return df

    def metadata(self) -> dict:
        return {"instrument": self.instrument, "source_type": "CSVSource"}


class ParquetSource(Source):
    """Read from Parquet file(s) with glob support."""

    def __init__(
        self,
        path: str,
        symbol: str,
        asset_class: str,
        timestamp_col: str = "timestamp",
        tz_source: str = "UTC",
        column_map: dict[str, str] | None = None,
        instrument: dict | None = None,
    ):
        self.path = path
        self._symbol = symbol
        self._asset_class = asset_class
        self.timestamp_col = timestamp_col
        self.tz_source = tz_source
        self.column_map = column_map or {}
        self.instrument = instrument or {}

    @property
    def symbol(self) -> str:
        return self._symbol

    @property
    def asset_class(self) -> str:
        return self._asset_class

    def read(self) -> pl.DataFrame:
        paths = sorted(glob.glob(self.path))
        if not paths:
            raise FileNotFoundError(f"No files match: {self.path}")
        if len(paths) == 1:
            df = pl.read_parquet(paths[0])
        else:
            df = pl.read_parquet(paths)
        if self.column_map:
            rename = {k: v for k, v in self.column_map.items() if k in df.columns}
            df = df.rename(rename)
        if self.timestamp_col in df.columns and self.timestamp_col != "timestamp":
            df = df.rename({self.timestamp_col: "timestamp"})
        if "timestamp" in df.columns:
            ts = df["timestamp"]
            if ts.dtype == pl.Int64 or ts.dtype == pl.Float64:
                df = df.with_columns(
                    pl.from_epoch(pl.col("timestamp"), time_unit="ms")
                    .dt.replace_time_zone(self.tz_source)
                    .dt.convert_time_zone("UTC")
                    .alias("timestamp")
                )
            elif ts.dtype == pl.Datetime:
                if getattr(ts.dtype, "time_zone", None) is None:
                    df = df.with_columns(
                        pl.col("timestamp")
                        .dt.replace_time_zone(self.tz_source)
                        .dt.convert_time_zone("UTC")
                    )
                elif getattr(ts.dtype, "time_zone", None) != "UTC":
                    df = df.with_columns(pl.col("timestamp").dt.convert_time_zone("UTC"))
        return df

    def metadata(self) -> dict:
        return {"instrument": self.instrument, "source_type": "ParquetSource"}


class MultiFileSource(Source):
    """Read multiple files from a directory matching a pattern, concat."""

    def __init__(
        self,
        dir_path: str,
        pattern: str,
        symbol: str,
        asset_class: str,
        reader: str = "parquet",
        timestamp_col: str = "timestamp",
        tz_source: str = "UTC",
        column_map: dict[str, str] | None = None,
        instrument: dict | None = None,
    ):
        self.dir_path = Path(dir_path)
        self.pattern = pattern
        self._symbol = symbol
        self._asset_class = asset_class
        self.reader = reader
        self.timestamp_col = timestamp_col
        self.tz_source = tz_source
        self.column_map = column_map or {}
        self.instrument = instrument or {}

    @property
    def symbol(self) -> str:
        return self._symbol

    @property
    def asset_class(self) -> str:
        return self._asset_class

    def read(self) -> pl.DataFrame:
        full_pattern = str(self.dir_path / self.pattern)
        paths = sorted(glob.glob(full_pattern))
        if not paths:
            raise FileNotFoundError(f"No files match: {full_pattern}")
        dfs = []
        for p in paths:
            if self.reader == "parquet":
                dfs.append(pl.read_parquet(p))
            else:
                dfs.append(pl.read_csv(p))
        df = pl.concat(dfs)
        if self.timestamp_col in df.columns:
            df = df.unique(subset=[self.timestamp_col]).sort(self.timestamp_col)
        if self.column_map:
            rename = {k: v for k, v in self.column_map.items() if k in df.columns}
            df = df.rename(rename)
        if self.timestamp_col in df.columns and self.timestamp_col != "timestamp":
            df = df.rename({self.timestamp_col: "timestamp"})
        if "timestamp" in df.columns:
            ts = df["timestamp"]
            if ts.dtype in (pl.Int64, pl.Float64):
                df = df.with_columns(
                    pl.from_epoch(pl.col("timestamp"), time_unit="ms")
                    .dt.replace_time_zone(self.tz_source)
                    .dt.convert_time_zone("UTC")
                    .alias("timestamp")
                )
            elif ts.dtype == pl.Datetime and getattr(ts.dtype, "time_zone", None) != "UTC":
                df = df.with_columns(
                    pl.col("timestamp")
                    .dt.replace_time_zone(self.tz_source or "UTC")
                    .dt.convert_time_zone("UTC")
                )
        return df

    def metadata(self) -> dict:
        return {"instrument": self.instrument, "source_type": "MultiFileSource"}
