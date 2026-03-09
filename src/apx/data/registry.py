"""DataRegistry: query interface for backtest pipeline."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import polars as pl

from apx.data.catalog import Catalog
from apx.data.schema import BASE_COLUMNS

def _parse_dt(s: str, end_of_day: bool = False) -> datetime:
    """Parse date/datetime string to timezone-aware UTC."""
    s = s.replace("Z", "+00:00")
    if "T" in s:
        dt = datetime.fromisoformat(s)
    else:
        dt = datetime.fromisoformat(s + "T23:59:59.999999" if end_of_day else s + "T00:00:00")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


RESOLUTION_MAP = {
    "1min": "1m",
    "5min": "5m",
    "15min": "15m",
    "60min": "1h",
}


class DataRegistry:
    """Read catalog and parquet for backtest pipeline."""

    def __init__(self, base_path: str | Path):
        self._base_path = Path(base_path)
        self._catalog: dict = {}
        self.refresh()

    def refresh(self) -> None:
        """Reload _catalog.json."""
        self._catalog = Catalog(self._base_path).load()

    def list_asset_classes(self) -> list[str]:
        """List available asset classes."""
        return list(self._catalog.get("asset_classes", {}).keys())

    def list_symbols(self, asset_class: str | None = None) -> list[tuple[str, str]]:
        """List (asset_class, symbol) pairs. Filter by asset_class if given."""
        result: list[tuple[str, str]] = []
        for ac, ac_data in self._catalog.get("asset_classes", {}).items():
            if asset_class is not None and ac != asset_class:
                continue
            for sym in ac_data.get("symbols", {}).keys():
                result.append((ac, sym))
        return result

    def _resolve_asset_class(self, symbol: str, asset_class: str | None) -> str:
        """Resolve asset_class. If None, infer from unique symbol."""
        if asset_class is not None:
            return asset_class
        matches = [(ac, sym) for ac, sym in self.list_symbols() if sym == symbol]
        if len(matches) == 0:
            raise KeyError(f"Symbol {symbol!r} not found in registry")
        if len(matches) > 1:
            raise ValueError(
                f"Symbol {symbol!r} exists in multiple asset classes. Specify asset_class."
            )
        return matches[0][0]

    def available_range(self, asset_class: str, symbol: str) -> tuple[str, str]:
        """Return (start, end) time range for symbol."""
        ac = self._resolve_asset_class(symbol, asset_class)
        sym_data = (
            self._catalog.get("asset_classes", {})
            .get(ac, {})
            .get("symbols", {})
            .get(symbol)
        )
        if not sym_data:
            raise KeyError(f"Symbol {symbol!r} not found in {ac}")
        tr = sym_data.get("time_range", ["", ""])
        return (tr[0], tr[1]) if len(tr) >= 2 else ("", "")

    def info(self, asset_class: str, symbol: str) -> dict:
        """Full metadata for symbol."""
        ac = self._resolve_asset_class(symbol, asset_class)
        sym_data = (
            self._catalog.get("asset_classes", {})
            .get(ac, {})
            .get("symbols", {})
            .get(symbol)
        )
        if not sym_data:
            raise KeyError(f"Symbol {symbol!r} not found in {ac}")
        return dict(sym_data)

    def instrument_meta(self, asset_class: str, symbol: str) -> dict:
        """Instrument static attributes."""
        info = self.info(asset_class, symbol)
        return info.get("instrument", {})

    def columns(self, asset_class: str, symbol: str) -> dict:
        """Return {"base": [...], "extra": [...]}."""
        ac = self._resolve_asset_class(symbol, asset_class)
        sym_data = (
            self._catalog.get("asset_classes", {})
            .get(ac, {})
            .get("symbols", {})
            .get(symbol)
        )
        if not sym_data:
            raise KeyError(f"Symbol {symbol!r} not found in {ac}")
        schema = sym_data.get("schema", {})
        base = schema.get("base", list(BASE_COLUMNS))
        extra = list(schema.get("extra", {}).keys())
        return {"base": base, "extra": extra}

    def column_info(self, asset_class: str, symbol: str, column_name: str) -> dict:
        """Full metadata for extra column. KeyError if not found."""
        ac = self._resolve_asset_class(symbol, asset_class)
        sym_data = (
            self._catalog.get("asset_classes", {})
            .get(ac, {})
            .get("symbols", {})
            .get(symbol)
        )
        if not sym_data:
            raise KeyError(f"Symbol {symbol!r} not found in {ac}")
        extra = sym_data.get("schema", {}).get("extra", {})
        if column_name not in extra:
            raise KeyError(
                f"{symbol} ({asset_class}) does not have column {column_name!r}. "
                f"Available extra: {list(extra.keys())}"
            )
        return dict(extra[column_name])

    def symbols_with_column(self, column_name: str) -> list[tuple[str, str]]:
        """List (asset_class, symbol) that have this extra column."""
        result: list[tuple[str, str]] = []
        for ac, ac_data in self._catalog.get("asset_classes", {}).items():
            for sym, sym_data in ac_data.get("symbols", {}).items():
                extra = sym_data.get("schema", {}).get("extra", {})
                if column_name in extra:
                    result.append((ac, sym))
        return result

    def _partitions_for_range(
        self, asset_class: str, symbol: str, start: str, end: str
    ) -> list[tuple[str, str]]:
        """Return list of (partition_key, path) for partitions covering [start, end]."""
        sym_data = (
            self._catalog.get("asset_classes", {})
            .get(asset_class, {})
            .get("symbols", {})
            .get(symbol)
        )
        if not sym_data:
            return []
        partitions = sym_data.get("partitions", {})
        result = []
        for pk, detail in partitions.items():
            p_start = detail.get("start", "")
            p_end = detail.get("end", "")
            if p_start and p_end:
                if start and end:
                    if p_end >= start and p_start <= end:
                        result.append((pk, detail["path"]))
                else:
                    result.append((pk, detail["path"]))
            else:
                result.append((pk, detail["path"]))
        return result

    def _resolve_columns(
        self, asset_class: str, symbol: str, columns: list[str] | str | None, parquet_cols: list[str]
    ) -> list[str]:
        """Resolve columns param. Raises KeyError if requesting non-existent extra."""
        if columns is None:
            return parquet_cols
        if columns == "base":
            return [c for c in BASE_COLUMNS if c in parquet_cols]
        avail_base = set(BASE_COLUMNS)
        avail_extra = set(
            self._catalog.get("asset_classes", {})
            .get(asset_class, {})
            .get("symbols", {})
            .get(symbol, {})
            .get("schema", {})
            .get("extra", {})
            .keys()
        )
        avail = avail_base | avail_extra
        if not avail_extra and columns:
            avail = avail_base | set(parquet_cols)
        for c in columns:
            if c not in avail and c not in parquet_cols:
                raise KeyError(
                    f"{symbol} ({asset_class}) does not have column {c!r}. "
                    f"Available extra: {sorted(avail_extra) if avail_extra else '[]'}"
                )
        return [c for c in columns if c in parquet_cols]

    def _resample_agg_for_column(self, col: str, meta: dict, dtype_str: str) -> str:
        """Default agg by dtype: float64->last, int64->sum, bool->last, str->last."""
        if meta.get("resample_agg"):
            return meta["resample_agg"]
        if "int" in dtype_str or "Int" in dtype_str:
            return "sum"
        return "last"

    def load(
        self,
        asset_class: str | None = None,
        symbol: str | None = None,
        start: str | None = None,
        end: str | None = None,
        resolution: str = "1min",
        columns: list[str] | str | None = None,
    ) -> pl.DataFrame:
        """Load data. asset_class can be omitted if symbol is unique.
        columns: None=all, "base"=OHLCV only, [names]=specific columns.
        """
        if symbol is None:
            raise ValueError("symbol is required")
        ac = self._resolve_asset_class(symbol, asset_class)
        parts = self._partitions_for_range(ac, symbol, start or "", end or "")
        if not parts:
            return pl.DataFrame()
        paths = [str(self._base_path / p) for _, p in parts]
        lf = pl.scan_parquet(paths)
        parquet_cols = lf.collect_schema().names()
        cols = self._resolve_columns(ac, symbol, columns, parquet_cols)
        if cols:
            lf = lf.select(cols)
        if start or end:
            ts_col = "timestamp" if "timestamp" in parquet_cols else None
            if ts_col:
                if start:
                    start_dt = _parse_dt(start, end_of_day=False)
                    lf = lf.filter(pl.col(ts_col) >= start_dt)
                if end:
                    end_dt = _parse_dt(end, end_of_day=True)
                    lf = lf.filter(pl.col(ts_col) <= end_dt)
        df = lf.collect()
        if df.is_empty():
            return df
        df = df.sort("timestamp")
        if resolution != "1min":
            every = RESOLUTION_MAP.get(resolution, "1m")
            schema_extra = (
                self._catalog.get("asset_classes", {})
                .get(ac, {})
                .get("symbols", {})
                .get(symbol, {})
                .get("schema", {})
                .get("extra", {})
            )
            agg_exprs = [
                pl.col("open").first().alias("open"),
                pl.col("high").max().alias("high"),
                pl.col("low").min().alias("low"),
                pl.col("close").last().alias("close"),
                pl.col("volume").sum().alias("volume"),
            ]
            for col in df.columns:
                if col in ("timestamp", "open", "high", "low", "close", "volume"):
                    continue
                meta = schema_extra.get(col, {})
                dtype_str = str(df[col].dtype)
                agg_type = self._resample_agg_for_column(col, meta, dtype_str)
                if agg_type == "sum":
                    agg_exprs.append(pl.col(col).sum().alias(col))
                elif agg_type == "first":
                    agg_exprs.append(pl.col(col).first().alias(col))
                else:
                    agg_exprs.append(pl.col(col).last().alias(col))
            df = (
                df.group_by_dynamic("timestamp", every=every, closed="left")
                .agg(agg_exprs)
                .sort("timestamp")
            )
        return df

    def load_lazy(
        self,
        asset_class: str | None = None,
        symbol: str | None = None,
        start: str | None = None,
        end: str | None = None,
        resolution: str = "1min",
        columns: list[str] | str | None = None,
    ) -> pl.LazyFrame:
        """Load as LazyFrame. Resample applied on collect."""
        if symbol is None:
            raise ValueError("symbol is required")
        ac = self._resolve_asset_class(symbol, asset_class)
        parts = self._partitions_for_range(ac, symbol, start or "", end or "")
        if not parts:
            return pl.LazyFrame()
        paths = [str(self._base_path / p) for _, p in parts]
        lf = pl.scan_parquet(paths)
        parquet_cols = lf.collect_schema().names()
        cols = self._resolve_columns(ac, symbol, columns, parquet_cols)
        if cols:
            lf = lf.select(cols)
        if start:
            lf = lf.filter(pl.col("timestamp") >= _parse_dt(start, end_of_day=False))
        if end:
            lf = lf.filter(pl.col("timestamp") <= _parse_dt(end, end_of_day=True))
        if resolution != "1min":
            every = RESOLUTION_MAP.get(resolution, "1m")
            schema_extra = (
                self._catalog.get("asset_classes", {})
                .get(ac, {})
                .get("symbols", {})
                .get(symbol, {})
                .get("schema", {})
                .get("extra", {})
            )
            agg_exprs = [
                pl.col("open").first().alias("open"),
                pl.col("high").max().alias("high"),
                pl.col("low").min().alias("low"),
                pl.col("close").last().alias("close"),
                pl.col("volume").sum().alias("volume"),
            ]
            for col in cols:
                if col in ("timestamp", "open", "high", "low", "close", "volume"):
                    continue
                meta = schema_extra.get(col, {})
                agg_type = meta.get("resample_agg") or "last"
                if "int" in str(meta.get("dtype", "")):
                    agg_type = meta.get("resample_agg") or "sum"
                if agg_type == "sum":
                    agg_exprs.append(pl.col(col).sum().alias(col))
                elif agg_type == "first":
                    agg_exprs.append(pl.col(col).first().alias(col))
                else:
                    agg_exprs.append(pl.col(col).last().alias(col))
            lf = lf.group_by_dynamic("timestamp", every=every, closed="left").agg(agg_exprs)
        return lf

    def load_multi(
        self,
        specs: list[tuple[str, str]],
        start: str | None = None,
        end: str | None = None,
        resolution: str = "1min",
    ) -> dict[tuple[str, str], pl.DataFrame]:
        """Load multiple symbols. Returns dict[(asset_class, symbol)] -> DataFrame."""
        result: dict[tuple[str, str], pl.DataFrame] = {}
        for ac, sym in specs:
            result[(ac, sym)] = self.load(
                asset_class=ac, symbol=sym, start=start, end=end, resolution=resolution
            )
        return result

    def build_data_source(
        self,
        asset_class: str,
        symbol: str,
        df: pl.DataFrame,
        resolution: str = "1min",
    ) -> dict:
        """Build data_source dict for Wire.run(data_source=...)."""
        return {
            "asset_class": asset_class,
            "symbol": symbol,
            "start": str(df["timestamp"].min()) if "timestamp" in df.columns and len(df) > 0 else "",
            "end": str(df["timestamp"].max()) if "timestamp" in df.columns and len(df) > 0 else "",
            "resolution": resolution,
            "row_count": len(df),
            "registry_path": str(self._base_path),
            "instrument": self.instrument_meta(asset_class, symbol),
        }

    def validate(self, asset_class: str, symbol: str) -> list[str]:
        """Check catalog vs actual files. Returns list of issue messages."""
        issues: list[str] = []
        ac = self._resolve_asset_class(symbol, asset_class)
        sym_data = (
            self._catalog.get("asset_classes", {})
            .get(ac, {})
            .get("symbols", {})
            .get(symbol)
        )
        if not sym_data:
            issues.append(f"Symbol {symbol} not in catalog")
            return issues
        for pk, detail in sym_data.get("partitions", {}).items():
            path = self._base_path / detail["path"]
            if not path.exists():
                issues.append(f"partition {pk}: file missing")
                continue
            try:
                df = pl.read_parquet(path)
                actual_rows = len(df)
                catalog_rows = detail.get("rows", 0)
                if actual_rows != catalog_rows:
                    issues.append(
                        f"partition {pk}: catalog says {catalog_rows} rows, actual {actual_rows}"
                    )
            except Exception as e:
                issues.append(f"partition {pk}: read error: {e}")
        return issues
