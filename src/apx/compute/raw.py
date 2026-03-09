"""Raw stage - inject OHLCV from bars."""

from __future__ import annotations

import polars as pl

from apx.compute import register
from apx.context import Context
from apx.core import FeatureKey


@register("compute_raw_ohlcv")
def compute_raw_ohlcv(ctx: Context, bars: pl.DataFrame | None = None) -> None:
    """Inject OHLCV from bars into context. Called by Wire with bars argument."""
    if bars is None:
        return
    for col in ["timestamp", "open", "high", "low", "close", "volume"]:
        if col in bars.columns:
            ctx.put(
                FeatureKey("raw", col),
                bars[col],
                deps=[],
                warmup=0,
                description=f"Raw {col}",
            )


def register_all() -> None:
    """Register raw compute functions."""
    pass
