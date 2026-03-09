"""Report generation from ContextView."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from apx.context_view import ContextView


def generate_report(view: ContextView) -> str:
    """Generate text report from ContextView."""
    from apx.evaluation import evaluate_performance

    metrics = evaluate_performance(view)
    lines = [
        "=== Backtest Report ===",
        f"Total Return: {metrics.total_return:.2%}",
        f"Sharpe Ratio: {metrics.sharpe_ratio:.2f}",
        f"Max Drawdown: {metrics.max_drawdown:.2%}",
        f"Win Rate: {metrics.win_rate:.2%}",
        f"Bars: {metrics.n_bars}",
    ]
    return "\n".join(lines)
