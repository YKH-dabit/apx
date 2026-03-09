"""Transform stage - sigma, atr, skew, adx, vov, returns (vectorized)."""

from __future__ import annotations

import polars as pl

from apx.compute import register
from apx.context import Context
from apx.core import FeatureKey


@register("compute_sigma")
def compute_sigma(
    ctx: Context,
    lookback: int = 60,
    method: str = "ewma",
) -> None:
    """Rolling volatility."""
    close = ctx.get(FeatureKey("raw", "close"))
    returns = close.pct_change()
    if method == "ewma":
        var = returns.ewm_var(span=lookback)
    else:
        var = returns.rolling_var(window_size=lookback)
    sigma = var.sqrt()
    ctx.put(
        FeatureKey("transform", "sigma", {"lookback": lookback, "method": method}),
        sigma,
        deps=[("raw", "close")],
        warmup=lookback,
        description=f"Rolling {method} volatility, lookback={lookback}",
    )


@register("compute_atr")
def compute_atr(ctx: Context, period: int = 14) -> None:
    """Average True Range."""
    high = ctx.get(FeatureKey("raw", "high"))
    low = ctx.get(FeatureKey("raw", "low"))
    close = ctx.get(FeatureKey("raw", "close"))
    tr1 = high - low
    tr2 = (high - close.shift(1)).abs()
    tr3 = (low - close.shift(1)).abs()
    tr = pl.max_horizontal(tr1, tr2, tr3)
    atr = tr.rolling_mean(window_size=period)
    ctx.put(
        FeatureKey("transform", "atr", {"period": period}),
        atr,
        deps=[("raw", "high"), ("raw", "low"), ("raw", "close")],
        warmup=period,
        description=f"ATR period={period}",
    )


@register("compute_skew")
def compute_skew(ctx: Context, lookback: int = 60) -> None:
    """Rolling skewness of returns."""
    close = ctx.get(FeatureKey("raw", "close"))
    returns = close.pct_change()
    skew = returns.rolling_skew(window_size=lookback)
    ctx.put(
        FeatureKey("transform", "skew", {"lookback": lookback}),
        skew,
        deps=[("raw", "close")],
        warmup=lookback,
        description=f"Rolling skew lookback={lookback}",
    )


@register("compute_adx")
def compute_adx(ctx: Context, period: int = 14) -> None:
    """Average Directional Index (simplified)."""
    high = ctx.get(FeatureKey("raw", "high"))
    low = ctx.get(FeatureKey("raw", "low"))
    close = ctx.get(FeatureKey("raw", "close"))

    prev_high = high.shift(1)
    prev_low = low.shift(1)
    prev_close = close.shift(1)

    up_move = high - prev_high
    down_move = prev_low - low
    plus_dm = pl.when((up_move > down_move) & (up_move > 0)).then(up_move).otherwise(0.0)
    minus_dm = pl.when((down_move > up_move) & (down_move > 0)).then(down_move).otherwise(0.0)

    tr = pl.max_horizontal(
        high - low,
        (high - prev_close).abs(),
        (low - prev_close).abs(),
    )
    atr = tr.rolling_mean(window_size=period)

    plus_di = 100 * plus_dm.rolling_mean(window_size=period) / atr
    minus_di = 100 * minus_dm.rolling_mean(window_size=period) / atr
    dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di)
    adx = dx.rolling_mean(window_size=period)

    ctx.put(
        FeatureKey("transform", "adx", {"period": period}),
        adx,
        deps=[("raw", "high"), ("raw", "low"), ("raw", "close")],
        warmup=period * 2,
        description=f"ADX period={period}",
    )


@register("compute_vov")
def compute_vov(ctx: Context, lookback: int = 20) -> None:
    """Volatility of volatility."""
    close = ctx.get(FeatureKey("raw", "close"))
    returns = close.pct_change()
    vol = returns.rolling_std(window_size=lookback)
    vov = vol.rolling_std(window_size=lookback)
    ctx.put(
        FeatureKey("transform", "vov", {"lookback": lookback}),
        vov,
        deps=[("raw", "close")],
        warmup=lookback * 2,
        description=f"Vol of vol lookback={lookback}",
    )


@register("compute_returns")
def compute_returns(ctx: Context, period: int = 1) -> None:
    """Period returns."""
    close = ctx.get(FeatureKey("raw", "close"))
    ret = close.pct_change(period)
    ctx.put(
        FeatureKey("transform", "returns", {"period": period}),
        ret,
        deps=[("raw", "close")],
        warmup=period,
        description=f"Returns period={period}",
    )


def register_all() -> None:
    """Register transform compute functions."""
    pass
