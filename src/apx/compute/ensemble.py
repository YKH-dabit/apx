"""Ensemble stage - composite_signal (vectorized)."""

from __future__ import annotations

import polars as pl

from apx.compute import register
from apx.context import Context
from apx.core import FeatureKey


def _get_warmup_for_keys(ctx: Context, keys: list) -> int:
    """Max warmup from metadata for given keys."""
    meta = ctx._all_metadata()
    warmups = []
    for k in keys:
        col = k.encode()
        if col in meta:
            warmups.append(meta[col].warmup)
    return max(warmups, default=0)


@register("compute_composite_signal")
def compute_composite_signal(
    ctx: Context,
    weights: str = "equal",
) -> None:
    """Composite signal: average of all signal stage features. weights='equal' for now."""
    keys = ctx.keys(stage="signal")
    if not keys:
        ctx.put(
            FeatureKey("ensemble", "composite_signal", {"weights": weights}),
            pl.Series("", []),
            deps=[],
            warmup=0,
            description="Composite signal (no inputs)",
        )
        return

    series_list = [ctx.get_by_stage_name(k.stage, k.name) for k in keys]
    n = len(series_list)
    composite = series_list[0]
    for s in series_list[1:]:
        composite = composite + s
    composite = composite / n

    ctx.put(
        FeatureKey("ensemble", "composite_signal", {"weights": weights}),
        composite,
        deps=[(k.stage, k.name) for k in keys],
        warmup=_get_warmup_for_keys(ctx, keys),
        description=f"Composite signal weights={weights}",
    )
