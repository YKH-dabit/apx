"""Markdown report generator for backtest results."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import polars as pl

if TYPE_CHECKING:
    from apx.evaluation.metrics import PerformanceMetrics
    from apx.workflow.sink import OutcomeSink


class MarkdownReport:
    """Build markdown reports from backtest results."""

    def __init__(self, title: str) -> None:
        self._title = title
        self._sections: list[tuple[str, str]] = []

    def add_section(self, heading: str, content: str) -> None:
        """Add a section with heading and content."""
        self._sections.append((f"## {heading}", content))

    def add_table(self, heading: str, df: pl.DataFrame) -> None:
        """Add a section with heading and markdown table."""
        if df.is_empty():
            self._sections.append((f"## {heading}", ""))
            return
        headers = df.columns
        lines = ["| " + " | ".join(str(h) for h in headers) + " |"]
        lines.append("| " + " | ".join("---" for _ in headers) + " |")
        for row in df.iter_rows(named=True):
            lines.append("| " + " | ".join(str(row[h]) for h in headers) + " |")
        self._sections.append((f"## {heading}", "\n".join(lines)))

    def add_metrics(self, heading: str, metrics: PerformanceMetrics) -> None:
        """Add a section with heading and metrics."""
        lines = [
            f"- Total Return: {metrics.total_return:.2%}",
            f"- Sharpe Ratio: {metrics.sharpe_ratio:.2f}",
            f"- Calmar Ratio: {getattr(metrics, 'calmar_ratio', 0):.2f}",
            f"- Max Drawdown: {metrics.max_drawdown:.2%}",
            f"- Win Rate: {metrics.win_rate:.2%}",
            f"- N Trades: {getattr(metrics, 'n_trades', 0)}",
            f"- Bars: {metrics.n_bars}",
        ]
        self._sections.append((f"## {heading}", "\n".join(lines)))

    def add_outcome_sink(self, heading: str, sink: OutcomeSink) -> None:
        """Add a section with heading and outcome sink table."""
        df = sink.to_dataframe()
        self.add_table(heading, df)

    def render(self) -> str:
        """Render full markdown."""
        parts = [f"# {self._title}", ""]
        for heading, content in self._sections:
            parts.append(heading)
            parts.append("")
            if content:
                parts.append(content)
            parts.append("")
        return "\n".join(parts).rstrip()

    def save(self, path: str) -> None:
        """Save report to file."""
        Path(path).write_text(self.render(), encoding="utf-8")
