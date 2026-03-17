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
    calmar_ratio: float = 0.0
    sortino_ratio: float = 0.0
    profit_factor: float = 0.0
    n_trades: int = 0
    avg_holding_period: float = 0.0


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

    calmar = 0.0
    if max_dd != 0 and max_dd is not None:
        ann_return = total_return * (252 / n_bars) if n_bars > 0 else 0.0
        calmar = ann_return / abs(max_dd)

    downside = pnl.filter(pnl < 0)
    sortino = 0.0
    if len(downside) > 1:
        ds_std = downside.std()
        if ds_std is not None and float(ds_std) != 0:
            sortino = float(pnl_clean.mean() / ds_std * (252**0.5))

    pos_sum = float(pnl.filter(pnl > 0).sum())
    neg_sum = float(pnl.filter(pnl < 0).sum())
    profit_factor = pos_sum / abs(neg_sum) if neg_sum != 0 else (float("inf") if pos_sum > 0 else 0.0)
    if profit_factor == float("inf"):
        profit_factor = 0.0

    try:
        pos_ser = view["execution", "actual_position"]
    except (KeyError, TypeError):
        try:
            pos_ser = view["sizing", "target_position"]
        except (KeyError, TypeError):
            pos_ser = pl.Series("pos", [0.0] * n_bars)
    pos_diff = pos_ser.diff().fill_null(0.0)
    n_trades = int((pos_diff != 0).sum())
    holding_periods: list[int] = []
    current_hold = 0
    for i in range(len(pos_ser)):
        if i > 0 and pos_diff[i] != 0 and current_hold > 0:
            holding_periods.append(current_hold)
            current_hold = 0
        if pos_ser[i] != 0:
            current_hold += 1
    if current_hold > 0:
        holding_periods.append(current_hold)
    avg_holding = float(sum(holding_periods) / len(holding_periods)) if holding_periods else 0.0

    return PerformanceMetrics(
        total_return=total_return,
        sharpe_ratio=sharpe,
        max_drawdown=max_dd,
        win_rate=win_rate,
        n_bars=n_bars,
        calmar_ratio=calmar,
        sortino_ratio=sortino,
        profit_factor=profit_factor,
        n_trades=n_trades,
        avg_holding_period=avg_holding,
    )
