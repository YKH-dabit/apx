"""Risk stage - risk_dampen, stop_triggered, final_position (sequential -> ffill)."""

from __future__ import annotations

import polars as pl

from apx.compute import register
from apx.context import Context
from apx.core import FeatureKey


@register("compute_risk_dampen")
def compute_risk_dampen(
    ctx: Context,
    max_position: float = 1.0,
) -> None:
    """Dampen position by max cap."""
    try:
        pos = ctx.get_by_stage_name("sizing", "target_position")
    except KeyError:
        pos = pl.Series("", [0.0] * 100)
    dampened = pos.clip(-max_position, max_position)
    ctx.put(
        FeatureKey("risk", "risk_dampen", {"max_position": max_position}),
        dampened,
        deps=[("sizing", "target_position")],
        warmup=0,
        description=f"Risk dampen max_position={max_position}",
    )


@register("compute_stop_triggered")
def compute_stop_triggered(
    ctx: Context,
    stop_pct: float = 0.05,
) -> None:
    """Stop triggered when price drawdown exceeds stop_pct (uses close as proxy)."""
    close = ctx.get(FeatureKey("raw", "close"))
    peak = close.cum_max()
    dd = (peak - close) / peak.replace(0.0, float("nan"))
    triggered = (dd >= stop_pct).cast(pl.Float64)
    ctx.put(
        FeatureKey("risk", "stop_triggered", {"stop_pct": stop_pct}),
        triggered.fill_null(0.0),
        deps=[("raw", "close")],
        warmup=0,
        description=f"Stop triggered at {stop_pct}",
    )


@register("compute_final_position")
def compute_final_position(ctx: Context) -> None:
    """Final position after risk: risk_dampen, zero when stop triggered."""
    try:
        damp = ctx.get_by_stage_name("risk", "risk_dampen")
    except KeyError:
        damp = ctx.get_by_stage_name("sizing", "target_position")
    try:
        stop = ctx.get_by_stage_name("risk", "stop_triggered")
    except KeyError:
        stop = pl.Series("stop", [0.0] * len(damp))
    final = damp * (1 - stop)
    ctx.put(
        FeatureKey("risk", "final_position"),
        final,
        deps=[("risk", "risk_dampen"), ("risk", "stop_triggered")],
        warmup=0,
        description="Final position after risk",
    )
