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
def compute_equity(ctx: Context, initial: float = 1.0, pnl_key: str = "pnl") -> None:
    """Equity curve from cumulative PnL. pnl_key: 'pnl' or 'pnl_notional'."""
    try:
        pnl = ctx.get_by_stage_name("execution", pnl_key)
    except KeyError:
        pnl = ctx.get(FeatureKey("execution", "pnl"))
    equity = initial + pnl.cum_sum()
    ctx.put(
        FeatureKey("execution", "equity", {"initial": initial, "pnl_key": pnl_key}),
        equity,
        deps=[("execution", pnl_key)],
        warmup=0,
        description=f"Equity initial={initial} pnl_key={pnl_key}",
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


@register("compute_pnl_pct")
def compute_pnl_pct(ctx: Context) -> None:
    """Percentage PnL from position and returns."""
    pos = ctx.get_by_stage_name("execution", "actual_position")
    ret = ctx.get_by_stage_name("transform", "returns")
    pnl = pos.shift(1) * ret
    ctx.put(
        FeatureKey("execution", "pnl_pct"),
        pnl.fill_null(0.0),
        deps=[("execution", "actual_position"), ("transform", "returns")],
        warmup=1,
        description="Percentage PnL",
    )


@register("compute_pnl_notional")
def compute_pnl_notional(ctx: Context) -> None:
    """Notional PnL = position * price * point_value * return."""
    pos = ctx.get_by_stage_name("execution", "actual_position")
    ret = ctx.get_by_stage_name("transform", "returns")
    close = ctx.get(FeatureKey("raw", "close"))
    pnl = pos.shift(1) * close.shift(1) * ctx.point_value * ret
    ctx.put(
        FeatureKey("execution", "pnl_notional"),
        pnl.fill_null(0.0),
        deps=[("execution", "actual_position"), ("transform", "returns"), ("raw", "close")],
        warmup=1,
        description=f"Notional PnL (point_value={ctx.point_value})",
    )


@register("compute_notional")
def compute_notional(ctx: Context) -> None:
    """Notional value = close * point_value."""
    close = ctx.get(FeatureKey("raw", "close"))
    notional = close * ctx.point_value
    ctx.put(
        FeatureKey("transform", "notional"),
        notional,
        deps=[("raw", "close")],
        warmup=0,
        description=f"Notional value (point_value={ctx.point_value})",
    )


@register("compute_position_value")
def compute_position_value(ctx: Context) -> None:
    """Position value = actual_position * close * point_value."""
    pos = ctx.get_by_stage_name("execution", "actual_position")
    close = ctx.get(FeatureKey("raw", "close"))
    value = pos * close * ctx.point_value
    ctx.put(
        FeatureKey("execution", "position_value"),
        value.fill_null(0.0),
        deps=[("execution", "actual_position"), ("raw", "close")],
        warmup=0,
        description=f"Position value (point_value={ctx.point_value})",
    )
