"""Signal stage - breakout, ma_crossover, rsi (vectorized)."""

from __future__ import annotations

import polars as pl

from apx.compute import register
from apx.context import Context
from apx.core import FeatureKey


@register("compute_breakout")
def compute_breakout(
    ctx: Context,
    lookback: int = 20,
) -> None:
    """Breakout signal: 1 when close > rolling max, -1 when close < rolling min."""
    close = ctx.get(FeatureKey("raw", "close"))
    roll_max = close.rolling_max(window_size=lookback)
    roll_min = close.rolling_min(window_size=lookback)
    df = pl.DataFrame({"close": close, "roll_max": roll_max, "roll_min": roll_min})
    signal = df.select(
        pl.when(pl.col("close") > pl.col("roll_max"))
        .then(1.0)
        .when(pl.col("close") < pl.col("roll_min"))
        .then(-1.0)
        .otherwise(0.0)
    ).to_series()
    ctx.put(
        FeatureKey("signal", "breakout", {"lookback": lookback}),
        signal,
        deps=[("raw", "close")],
        warmup=lookback,
        description=f"Breakout lookback={lookback}",
    )


@register("compute_ma_crossover")
def compute_ma_crossover(
    ctx: Context,
    fast: int = 10,
    slow: int = 30,
) -> None:
    """MA crossover: 1 when fast > slow, -1 when fast < slow."""
    close = ctx.get(FeatureKey("raw", "close"))
    ma_fast = close.rolling_mean(window_size=fast)
    ma_slow = close.rolling_mean(window_size=slow)
    df = pl.DataFrame({"ma_fast": ma_fast, "ma_slow": ma_slow})
    signal = df.select(
        pl.when(pl.col("ma_fast") > pl.col("ma_slow"))
        .then(1.0)
        .when(pl.col("ma_fast") < pl.col("ma_slow"))
        .then(-1.0)
        .otherwise(0.0)
    ).to_series()
    ctx.put(
        FeatureKey("signal", "ma_crossover", {"fast": fast, "slow": slow}),
        signal,
        deps=[("raw", "close")],
        warmup=slow,
        description=f"MA crossover fast={fast} slow={slow}",
    )


@register("compute_rsi")
def compute_rsi(ctx: Context, period: int = 14) -> None:
    """Relative Strength Index."""
    close = ctx.get(FeatureKey("raw", "close"))
    delta = close.diff()
    df = pl.DataFrame({"delta": delta})
    gain = df.select(pl.when(pl.col("delta") > 0).then(pl.col("delta")).otherwise(0.0)).to_series()
    loss = df.select(pl.when(pl.col("delta") < 0).then(-pl.col("delta")).otherwise(0.0)).to_series()
    avg_gain = gain.rolling_mean(window_size=period)
    avg_loss = loss.rolling_mean(window_size=period)
    rs = avg_gain / avg_loss.replace(0.0, float("nan"))
    rsi = (100 - (100 / (1 + rs))).fill_null(100.0)
    ctx.put(
        FeatureKey("signal", "rsi", {"period": period}),
        rsi,
        deps=[("raw", "close")],
        warmup=period,
        description=f"RSI period={period}",
    )


def register_all() -> None:
    """Register signal compute functions."""
    pass
