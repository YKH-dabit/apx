"""Execution stage - actual_position, pnl, equity, drawdown (sequential -> ffill)."""

from __future__ import annotations


from apx.compute import register
from apx.context import Context
from apx.core import FeatureKey


@register("compute_actual_position")
def compute_actual_position(ctx: Context) -> None:
    """Actual position (simplified: same as final_position)."""
    try:
        pos = ctx.get_by_stage_name("risk", "final_position")
    except KeyError:
        pos = ctx.get_by_stage_name("sizing", "target_position")
    ctx.put(
        FeatureKey("execution", "actual_position"),
        pos,
        deps=[("risk", "final_position")],
        warmup=0,
        description="Actual position",
    )


@register("compute_pnl")
def compute_pnl(ctx: Context) -> None:
    """PnL from position and returns."""
    pos = ctx.get_by_stage_name("execution", "actual_position")
    ret = ctx.get_by_stage_name("transform", "returns")
    pnl = pos.shift(1) * ret
    ctx.put(
        FeatureKey("execution", "pnl"),
        pnl.fill_null(0.0),
        deps=[("execution", "actual_position"), ("transform", "returns")],
        warmup=1,
        description="PnL",
    )


@register("compute_equity")
def compute_equity(ctx: Context, initial: float = 1.0) -> None:
    """Equity curve from cumulative PnL."""
    pnl = ctx.get(FeatureKey("execution", "pnl"))
    equity = initial + pnl.cum_sum()
    ctx.put(
        FeatureKey("execution", "equity", {"initial": initial}),
        equity,
        deps=[("execution", "pnl")],
        warmup=0,
        description=f"Equity initial={initial}",
    )


@register("compute_drawdown")
def compute_drawdown(ctx: Context) -> None:
    """Drawdown from equity."""
    equity = ctx.get_by_stage_name("execution", "equity")
    peak = equity.cum_max()
    dd = (peak - equity) / peak.replace(0.0, float("nan"))
    ctx.put(
        FeatureKey("execution", "drawdown"),
        dd.fill_null(0.0),
        deps=[("execution", "equity")],
        warmup=0,
        description="Drawdown",
    )
