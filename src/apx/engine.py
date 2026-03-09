"""Engine - sequential stage per-bar calculation integration."""

from __future__ import annotations

from typing import TYPE_CHECKING

import polars as pl

if TYPE_CHECKING:
    from apx.context import Context

SEQUENTIAL_STAGES = ("sizing", "risk", "execution")


def run_sequential_stage(
    ctx: Context,
    stage_name: str,
    bars: pl.DataFrame,
) -> None:
    """
    Run a sequential stage with per-bar semantics.
    Output is full-length Series aligned with bars; unchanged bars use forward-fill.
    For now, compute functions are vectorized - this provides the integration point
    for future true sequential (stateful) computation.
    """
    if stage_name not in SEQUENTIAL_STAGES:
        return
    from apx.compute import get_registry

    registry = get_registry()
    stages = getattr(ctx._profile, "stages", {}) if ctx._profile else {}
    if stage_name not in stages:
        return
    sp = stages[stage_name]
    for spec in sp.features:
        if spec.compute_fn and spec.compute_fn in registry:
            fn = registry[spec.compute_fn]
            fn(ctx, **spec.params)
