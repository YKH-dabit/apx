"""DataRegistry: query interface for backtest pipeline."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import polars as pl

from apx.data.catalog import Catalog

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

    def load(
        self,
        asset_class: str | None = None,
        symbol: str | None = None,
        start: str | None = None,
        end: str | None = None,
        resolution: str = "1min",
        columns: list[str] | None = None,
    ) -> pl.DataFrame:
        """Load data. asset_class can be omitted if symbol is unique."""
        if symbol is None:
            raise ValueError("symbol is required")
        ac = self._resolve_asset_class(symbol, asset_class)
        parts = self._partitions_for_range(ac, symbol, start or "", end or "")
        if not parts:
            return pl.DataFrame()
        paths = [str(self._base_path / p) for _, p in parts]
        lf = pl.scan_parquet(paths)
        if columns:
            avail = lf.collect_schema().names()
            cols = [c for c in columns if c in avail]
            if cols:
                lf = lf.select(cols)
        if start or end:
            ts_col = "timestamp" if "timestamp" in (lf.collect_schema().names()) else None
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
            df = (
                df.group_by_dynamic("timestamp", every=every, closed="left")
                .agg(
                    pl.col("open").first().alias("open"),
                    pl.col("high").max().alias("high"),
                    pl.col("low").min().alias("low"),
                    pl.col("close").last().alias("close"),
                    pl.col("volume").sum().alias("volume"),
                )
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
        columns: list[str] | None = None,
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
        if columns:
            avail = lf.collect_schema().names()
            cols = [c for c in columns if c in avail]
            if cols:
                lf = lf.select(cols)
        if start:
            lf = lf.filter(pl.col("timestamp") >= _parse_dt(start, end_of_day=False))
        if end:
            lf = lf.filter(pl.col("timestamp") <= _parse_dt(end, end_of_day=True))
        if resolution != "1min":
            every = RESOLUTION_MAP.get(resolution, "1m")
            lf = (
                lf.group_by_dynamic("timestamp", every=every, closed="left")
                .agg(
                    pl.col("open").first().alias("open"),
                    pl.col("high").max().alias("high"),
                    pl.col("low").min().alias("low"),
                    pl.col("close").last().alias("close"),
                    pl.col("volume").sum().alias("volume"),
                )
            )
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
