"""MultiInstrumentRunner - multiple instruments, aggregate results."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import polars as pl

from apx.contract import ContractSpec
from apx.profile import ContainerProfile
from apx.workflow.single_instrument import SingleInstrumentRunner
from apx.workflow.sink import OutcomeRecord, OutcomeSink

if TYPE_CHECKING:
    from apx.data.registry import DataRegistry


@dataclass
class InstrumentConfig:
    """Configuration for one instrument."""

    asset_class: str
    symbol: str
    profiles: list[ContainerProfile]
    contract_spec: ContractSpec | None = None
    start: str | None = None
    end: str | None = None


class MultiInstrumentRunner:
    """Run SingleInstrumentRunner on multiple instruments, aggregate results."""

    def __init__(self, registry: DataRegistry):
        self._registry = registry
        self._instruments: list[InstrumentConfig] = []

    def add_instrument(self, config: InstrumentConfig) -> None:
        """Add an instrument to run."""
        self._instruments.append(config)

    def run_all(self, keep_context: bool = False) -> OutcomeSink:
        """Run all instruments, merge results into one sink."""
        sink = OutcomeSink()
        for config in self._instruments:
            bars = self._registry.load(
                asset_class=config.asset_class,
                symbol=config.symbol,
                start=config.start,
                end=config.end,
            )
            if bars.is_empty():
                continue
            runner = SingleInstrumentRunner(bars, config.contract_spec)
            for i, profile in enumerate(config.profiles):
                name = f"{config.symbol}_{profile.name}" if len(config.profiles) > 1 else profile.name
                runner.add_strategy(name, profile)
            sub_sink = runner.run_all()
            for record in sub_sink._records:
                meta = dict(record.metadata)
                meta["symbol"] = config.symbol
                meta["asset_class"] = config.asset_class
                sink._records.append(
                    OutcomeRecord(
                        label=record.label,
                        params=record.params,
                        metrics=record.metrics,
                        context=record.context if keep_context else None,
                        metadata=meta,
                    )
                )
        return sink

    def cross_correlation(self, sink: OutcomeSink, feature: str = "pnl") -> pl.DataFrame:
        """Pairwise Pearson correlation of feature series from best strategy per instrument."""
        symbols = list({r.metadata.get("symbol", "") for r in sink._records if r.metadata})
        symbols = [s for s in symbols if s]
        if len(symbols) < 2:
            return pl.DataFrame()

        best_series: dict[str, pl.Series] = {}
        for sym in symbols:
            sym_records = [r for r in sink._records if r.metadata.get("symbol") == sym]
            if not sym_records:
                continue
            best = max(sym_records, key=lambda r: r.metrics.sharpe_ratio)
            if best.context is None:
                continue
            try:
                stage, name = ("execution", feature) if "." not in feature else feature.split(".", 1)
                ser = best.context.get_by_stage_name(stage, name)
                best_series[sym] = ser
            except KeyError:
                continue

        if len(best_series) < 2:
            return pl.DataFrame()

        rows = []
        for sym_i in symbols:
            if sym_i not in best_series:
                continue
            row: dict[str, float | str] = {"symbol": sym_i}
            for sym_j in symbols:
                if sym_j not in best_series:
                    row[sym_j] = 0.0
                    continue
                s_i, s_j = best_series[sym_i], best_series[sym_j]
                min_len = min(len(s_i), len(s_j))
                if min_len > 1:
                    a, b = s_i.head(min_len), s_j.head(min_len)
                    r = a.corr(b)
                    row[sym_j] = float(r) if r is not None else 0.0
                else:
                    row[sym_j] = 1.0 if sym_i == sym_j else 0.0
            rows.append(row)

        if not rows:
            return pl.DataFrame()
        return pl.DataFrame(rows)

    def to_markdown(self, title: str, keep_context: bool = False):
        """Run and return MarkdownReport."""
        sink = self.run_all(keep_context=keep_context)
        return sink.to_markdown_report(title)
