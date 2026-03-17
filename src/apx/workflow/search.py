"""ParameterSearchRunner - grid search over parameters."""

from __future__ import annotations

from collections.abc import Callable
from itertools import product
from typing import Any

import polars as pl

from apx.contract import DEFAULT_CONTRACT_SPEC, ContractSpec
from apx.profile import ContainerProfile, FeatureSpec, StageProfile
from apx.wire import STAGE_INDEX, STAGE_ORDER, Wire
from apx.workflow.sink import OutcomeSink


class SearchSpace:
    """Parameter search space."""

    def __init__(self, params: dict[str, list[Any]]) -> None:
        self.params = params

    def combinations(self) -> list[dict[str, Any]]:
        """Cartesian product of all parameter combinations."""
        keys = list(self.params.keys())
        values = list(self.params.values())
        return [dict(zip(keys, combo)) for combo in product(*values)]


class ParameterSearchRunner:
    """Grid search over parameters."""

    def __init__(
        self,
        bars: pl.DataFrame,
        base_profile: ContainerProfile,
        search_space: SearchSpace,
        target_stage: str,
        target_feature: str,
        contract_spec: ContractSpec | None = None,
    ):
        self._bars = bars
        self._base_profile = base_profile
        self._search_space = search_space
        self._target_stage = target_stage
        self._target_feature = target_feature
        self._contract_spec = contract_spec or DEFAULT_CONTRACT_SPEC

    def run_grid(self) -> OutcomeSink:
        """Run grid search."""
        sink = OutcomeSink()
        prev_idx = STAGE_INDEX.get(self._target_stage, 1) - 1
        prev_stage = STAGE_ORDER[prev_idx] if prev_idx >= 0 else "raw"

        wire_base = Wire(self._base_profile)
        wire_base.contract_spec = self._contract_spec
        ctx_shared = wire_base.run(self._bars, until_stage=prev_stage)

        for params in self._search_space.combinations():
            wire = Wire(self._base_profile)
            wire.contract_spec = self._contract_spec
            wire.patch(self._target_stage, self._target_feature, **params)
            ctx = wire.continue_from(
                ctx_shared,
                from_stage=self._target_stage,
                fork_label=str(params),
            )
            sink.collect(ctx, label=str(params), params=params)
        return sink

    def compose_with(
        self,
        workflow_factory: Callable[[ContainerProfile], OutcomeSink],
    ) -> OutcomeSink:
        """Run workflow_factory for each parameter combination."""
        sink = OutcomeSink()
        for params in self._search_space.combinations():
            stages = {}
            for stage_name, sp in self._base_profile.stages.items():
                features = []
                for f in sp.features:
                    if f.name == self._target_feature and stage_name == self._target_stage:
                        features.append(FeatureSpec(
                            f.name, {**f.params, **params}, f.compute_fn, f.deps, f.warmup
                        ))
                    else:
                        features.append(FeatureSpec(
                            f.name, dict(f.params), f.compute_fn, list(f.deps), f.warmup
                        ))
                stages[stage_name] = StageProfile(sp.name, sp.stage, features)
            profile = ContainerProfile(name=self._base_profile.name, stages=stages)
            sub = workflow_factory(profile)
            for r in sub._records:
                r.params.update(params)
                r.label = f"{r.label}_{params}"
                sink._records.append(r)
        return sink

    def to_markdown(self, title: str):
        """Run grid and return MarkdownReport."""
        sink = self.run_grid()
        return sink.to_markdown_report(title)
