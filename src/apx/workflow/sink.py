"""OutcomeSink - result collector for workflow runners."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

import polars as pl

if TYPE_CHECKING:
    from apx.reporting.markdown import MarkdownReport

from apx.context_view import ContextView
from apx.evaluation.metrics import PerformanceMetrics, evaluate_performance

if TYPE_CHECKING:
    from apx.context import Context


@dataclass
class OutcomeRecord:
    """Single outcome from a workflow run."""

    label: str
    params: dict[str, Any]
    metrics: PerformanceMetrics
    context: Context | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


class OutcomeSink:
    """Collect and query outcomes from workflow runs."""

    def __init__(self) -> None:
        self._records: list[OutcomeRecord] = []

    def collect(
        self,
        ctx: Context,
        label: str,
        params: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
        keep_context: bool = False,
    ) -> None:
        """Extract metrics from ctx and record. keep_context=False saves memory."""
        view = ContextView(ctx)
        metrics = evaluate_performance(view)
        record = OutcomeRecord(
            label=label,
            params=params or {},
            metrics=metrics,
            context=ctx if keep_context else None,
            metadata=metadata or {},
        )
        self._records.append(record)

    def to_dataframe(self) -> pl.DataFrame:
        """Flatten to DataFrame: label, param_*, metric_*, metadata_*."""
        rows: list[dict[str, Any]] = []
        for r in self._records:
            row: dict[str, Any] = {"label": r.label}
            for k, v in r.params.items():
                row[f"param_{k}"] = v
            row["metric_total_return"] = r.metrics.total_return
            row["metric_sharpe_ratio"] = r.metrics.sharpe_ratio
            row["metric_max_drawdown"] = r.metrics.max_drawdown
            row["metric_win_rate"] = r.metrics.win_rate
            row["metric_n_bars"] = r.metrics.n_bars
            row["metric_calmar_ratio"] = getattr(r.metrics, "calmar_ratio", 0.0)
            row["metric_sortino_ratio"] = getattr(r.metrics, "sortino_ratio", 0.0)
            row["metric_profit_factor"] = getattr(r.metrics, "profit_factor", 0.0)
            row["metric_n_trades"] = getattr(r.metrics, "n_trades", 0)
            row["metric_avg_holding_period"] = getattr(r.metrics, "avg_holding_period", 0.0)
            for k, v in r.metadata.items():
                row[f"metadata_{k}"] = v
            rows.append(row)
        return pl.DataFrame(rows) if rows else pl.DataFrame()

    def best(
        self,
        metric: str = "sharpe_ratio",
        n: int = 1,
        ascending: bool = False,
    ) -> list[OutcomeRecord]:
        """Return top n records by metric. ascending=False for higher-is-better."""
        df = self.to_dataframe()
        col = f"metric_{metric}"
        if col not in df.columns:
            return []
        sorted_df = df.sort(col, descending=not ascending)
        top_labels = sorted_df["label"].head(n).to_list()
        return [r for r in self._records if r.label in top_labels][:n]

    def to_markdown_report(self, title: str) -> MarkdownReport:
        """Create MarkdownReport from this sink."""
        from apx.reporting.markdown import MarkdownReport
        report = MarkdownReport(title)
        report.add_outcome_sink("Results", self)
        best = self.best("sharpe_ratio", n=1)
        if best:
            report.add_section("Best Strategy", f"- Label: {best[0].label}\n- Params: {best[0].params}")
        return report

    def to_markdown(self) -> str:
        """Generate markdown table with metrics comparison."""
        df = self.to_dataframe()
        if df.is_empty():
            return ""
        metric_cols = [c for c in df.columns if c.startswith("metric_")]
        if not metric_cols:
            return ""
        display_df = df.select(["label"] + metric_cols)
        headers = display_df.columns
        lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
        for row in display_df.iter_rows(named=True):
            lines.append("| " + " | ".join(str(row[h]) for h in headers) + " |")
        return "\n".join(lines)
