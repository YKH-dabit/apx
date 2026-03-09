"""Performance evaluation metrics from ContextView."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import polars as pl


if TYPE_CHECKING:
    from apx.context_view import ContextView


@dataclass
class PerformanceMetrics:
    """Performance metrics from backtest."""

    total_return: float
    sharpe_ratio: float
    max_drawdown: float
    win_rate: float
    n_bars: int


def evaluate_performance(view: ContextView) -> PerformanceMetrics:
    """Compute performance metrics from ContextView (final_position, pnl, equity, drawdown)."""
    df = view.df
    n_bars = len(df)

    try:
        pnl = view["execution", "pnl"]
    except (KeyError, TypeError):
        pnl = pl.Series("pnl", [0.0] * n_bars)

    try:
        equity = view["execution", "equity"]
    except (KeyError, TypeError):
        equity = 1.0 + pnl.cum_sum()

    eq_len = len(equity)
    first_eq = float(equity[0]) if eq_len > 0 else 1.0
    last_eq = float(equity[-1]) if eq_len > 0 else 1.0
    total_return = (last_eq / first_eq - 1.0) if first_eq != 0 else 0.0

    pnl_clean = pnl.drop_nulls()
    sharpe = 0.0
    pnl_std = pnl_clean.std()
    if len(pnl_clean) > 1 and pnl_std is not None and float(pnl_std) != 0:
        sharpe = float(pnl_clean.mean() / pnl_std * (252**0.5))

    try:
        dd = view["execution", "drawdown"]
    except (KeyError, TypeError):
        peak = equity.cum_max()
        dd = (peak - equity) / peak.replace(0.0, float("nan"))
    max_dd = float(dd.max()) if len(dd) > 0 and dd.max() is not None else 0.0

    wins = int((pnl > 0).sum())
    total = int((pnl != 0).sum())
    win_rate = float(wins / total) if total > 0 else 0.0

    return PerformanceMetrics(
        total_return=total_return,
        sharpe_ratio=sharpe,
        max_drawdown=max_dd,
        win_rate=win_rate,
        n_bars=n_bars,
    )
