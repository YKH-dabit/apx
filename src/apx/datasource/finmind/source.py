"""FinMindTickSource: read raw tick parquets."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import polars as pl

from apx.data.sources import Source


class FinMindTickSource(Source):
    """
    Read raw tick parquets from taiwan_futures_tick/raw/{symbol}/.

    Path: {data_dir}/taiwan_futures_tick/raw/{symbol}/{date}.parquet
    """

    def __init__(
        self,
        data_dir: str | Path,
        symbol: str,
        start_date: str | date,
        end_date: str | date,
        instrument: dict | None = None,
    ):
        self.data_dir = Path(data_dir)
        self._symbol = symbol
        self._asset_class = "futures"
        self.start_date = date.fromisoformat(str(start_date)) if isinstance(start_date, str) else start_date
        self.end_date = date.fromisoformat(str(end_date)) if isinstance(end_date, str) else end_date
        self.instrument = instrument or {}

    @property
    def symbol(self) -> str:
        return self._symbol

    @property
    def asset_class(self) -> str:
        return self._asset_class

    def read(self) -> pl.DataFrame:
        raw_dir = self.data_dir / "taiwan_futures_tick" / "raw" / self._symbol
        if not raw_dir.exists():
            return pl.DataFrame()

        dfs: list[pl.DataFrame] = []
        for p in sorted(raw_dir.glob("*.parquet")):
            stem = p.stem
            if len(stem) == 10 and stem[4] == "-" and stem[7] == "-":
                try:
                    dt = date.fromisoformat(stem)
                except ValueError:
                    continue
                if self.start_date <= dt <= self.end_date:
                    df = pl.read_parquet(p)
                    if df.height > 0:
                        dfs.append(df)

        if not dfs:
            return pl.DataFrame()
        # Concat incrementally to avoid holding all dfs in memory at once
        out = dfs[0]
        for i in range(1, len(dfs)):
            out = pl.concat([out, dfs[i]])
            dfs[i] = None  # release reference for GC
        sort_col = "date" if "date" in out.columns else "match_time"
        if sort_col in out.columns:
            out = out.sort(sort_col)
        return out

    def metadata(self) -> dict:
        return {"instrument": self.instrument, "source_type": "FinMindTickSource"}
