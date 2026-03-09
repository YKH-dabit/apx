"""Sizing stage - target_position, vol_estimate, kelly_effective (sequential -> ffill)."""

from __future__ import annotations

import polars as pl

from apx.compute import register
from apx.context import Context
from apx.core import FeatureKey


@register("compute_target_position")
def compute_target_position(
    ctx: Context,
    kelly: float = 0.25,
) -> None:
    """Target position from composite signal. Sequential-style: full vector with ffill."""
    try:
        sig = ctx.get_by_stage_name("ensemble", "composite_signal")
    except KeyError:
        sig = ctx.get_by_stage_name("signal", "breakout")
    target = sig * kelly
    target = target.fill_null(0.0)
    ctx.put(
        FeatureKey("sizing", "target_position", {"kelly": kelly}),
        target,
        deps=[("ensemble", "composite_signal")],
        warmup=0,
        description=f"Target position kelly={kelly}",
    )


@register("compute_vol_estimate")
def compute_vol_estimate(
    ctx: Context,
    lookback: int = 20,
) -> None:
    """Volatility estimate from sigma or returns."""
    try:
        sigma = ctx.get_by_stage_name("transform", "sigma")
    except KeyError:
        ret = ctx.get(FeatureKey("transform", "returns"))
        sigma = ret.rolling_std(window_size=lookback)
    ctx.put(
        FeatureKey("sizing", "vol_estimate", {"lookback": lookback}),
        sigma,
        deps=[("transform", "sigma"), ("transform", "returns")],
        warmup=lookback,
        description=f"Vol estimate lookback={lookback}",
    )


@register("compute_kelly_effective")
def compute_kelly_effective(
    ctx: Context,
    lookback: int = 60,
) -> None:
    """Effective Kelly fraction from historical win rate."""
    try:
        ret = ctx.get_by_stage_name("transform", "returns")
    except KeyError:
        close = ctx.get(FeatureKey("raw", "close"))
        ret = close.pct_change()
    wins = (ret > 0).cast(pl.Int64).rolling_sum(window_size=lookback)
    n = ret.rolling_count(window_size=lookback)
    kelly_eff = (wins / n - 0.5) * 2
    ctx.put(
        FeatureKey("sizing", "kelly_effective", {"lookback": lookback}),
        kelly_eff.fill_null(0.25),
        deps=[("transform", "returns")],
        warmup=lookback,
        description=f"Kelly effective lookback={lookback}",
    )
