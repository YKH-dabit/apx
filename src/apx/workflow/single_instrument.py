"""SingleInstrumentRunner - single instrument, multiple strategies."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import polars as pl

from apx.contract import DEFAULT_CONTRACT_SPEC, ContractSpec
from apx.profile import ContainerProfile
from apx.wire import Wire
from apx.workflow.sink import OutcomeSink


@dataclass
class StrategyEntry:
    """Strategy configuration."""

    name: str
    profile: ContainerProfile
    patches: dict[str, dict[str, Any]] | None = None  # {stage: {feature: {param: val}}}


class SingleInstrumentRunner:
    """Run multiple strategies on a single instrument, sharing transform computation."""

    def __init__(self, bars: pl.DataFrame, contract_spec: ContractSpec | None = None):
        self._bars = bars
        self._contract_spec = contract_spec or DEFAULT_CONTRACT_SPEC
        self._strategies: list[StrategyEntry] = []

    def add_strategy(
        self,
        name: str,
        profile: ContainerProfile,
        patches: dict[str, dict[str, Any]] | None = None,
    ) -> None:
        """Add a strategy to run."""
        self._strategies.append(StrategyEntry(name=name, profile=profile, patches=patches))

    def run_all(self, until_stage: str | None = None) -> OutcomeSink:
        """Run all strategies. Shares transform when profiles have same transform stage."""
        sink = OutcomeSink()
        if not self._strategies:
            return sink

        first = self._strategies[0]
        wire_base = Wire(first.profile)
        wire_base.contract_spec = self._contract_spec
        ctx_transform = wire_base.run(self._bars, until_stage="transform")

        for entry in self._strategies:
            wire = Wire(entry.profile)
            wire.contract_spec = self._contract_spec
            if entry.patches:
                for stage, stage_patches in entry.patches.items():
                    for feature, params in stage_patches.items():
                        wire.patch(stage, feature, **params)
            ctx_result = wire.continue_from(
                ctx_transform,
                from_stage="signal",
                until_stage=until_stage,
                fork_label=entry.name,
            )
            params = {}
            if entry.patches:
                for stage_patches in entry.patches.values():
                    for feature_params in stage_patches.values():
                        params.update(feature_params)
            sink.collect(ctx_result, label=entry.name, params=params)
        return sink

    def to_markdown(self, title: str, until_stage: str | None = None):
        """Run and return MarkdownReport."""
        sink = self.run_all(until_stage=until_stage)
        return sink.to_markdown_report(title)
