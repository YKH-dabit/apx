"""Wire - assemble, modify, and execute the pipeline."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable

import polars as pl

from apx.context import Context
from apx.core import FeatureKey
from apx.profile import (
    ContainerProfile,
    FeatureSpec,
    PatchRecord,
    ResolvedProfile,
    StageProfile,
)

STAGE_ORDER = ("raw", "transform", "signal", "ensemble", "sizing", "risk", "execution")
STAGE_INDEX = {s: i for i, s in enumerate(STAGE_ORDER)}


def _get_fn_registry() -> dict[str, Callable]:
    """Lazy import to avoid circular dependency."""
    from apx.compute import get_registry
    return get_registry()


class Wire:
    """Assemble, modify, and execute the pipeline."""

    def __init__(self, profile: ContainerProfile | None = None):
        self._stages: dict[str, StageProfile] = {}
        self._patches: list[PatchRecord] = []
        if profile is not None:
            self._stages = dict(profile.stages)
        self._profile_name = profile.name if profile else ""

    def set_stage(self, stage: str, profile: StageProfile) -> None:
        """Replace entire stage."""
        self._stages[stage] = profile
        self._patches.append(PatchRecord(
            action="set_stage",
            stage=stage,
            feature_name=None,
            params={"profile": profile.name},
            timestamp=datetime.now(timezone.utc).isoformat(),
        ))

    def patch(self, stage: str, feature_name: str, **param_overrides: Any) -> None:
        """Merge param_overrides into the feature's params."""
        if stage not in self._stages:
            raise KeyError(f"Stage {stage} not found")
        sp = self._stages[stage]
        for f in sp.features:
            if f.name == feature_name:
                f.params = {**f.params, **param_overrides}
                self._patches.append(PatchRecord(
                    action="patch",
                    stage=stage,
                    feature_name=feature_name,
                    params=param_overrides,
                    timestamp=datetime.now(timezone.utc).isoformat(),
                ))
                return
        raise KeyError(f"Feature {feature_name} not found in stage {stage}")

    def add_feature(self, stage: str, spec: FeatureSpec) -> None:
        """Add feature to stage."""
        if stage not in self._stages:
            self._stages[stage] = StageProfile(name=stage, stage=stage, features=[])
        self._stages[stage].features.append(spec)
        self._patches.append(PatchRecord(
            action="add_feature",
            stage=stage,
            feature_name=spec.name,
            params=spec.params,
            timestamp=datetime.now(timezone.utc).isoformat(),
        ))

    def remove_feature(self, stage: str, feature_name: str) -> None:
        """Remove feature from stage."""
        if stage not in self._stages:
            raise KeyError(f"Stage {stage} not found")
        sp = self._stages[stage]
        self._stages[stage] = StageProfile(
            name=sp.name,
            stage=sp.stage,
            features=[f for f in sp.features if f.name != feature_name],
        )
        self._patches.append(PatchRecord(
            action="remove_feature",
            stage=stage,
            feature_name=feature_name,
            params=None,
            timestamp=datetime.now(timezone.utc).isoformat(),
        ))

    def _all_feature_specs(self) -> list[tuple[str, FeatureSpec]]:
        """(stage, spec) for all features across stages."""
        out: list[tuple[str, FeatureSpec]] = []
        for stage in STAGE_ORDER:
            if stage in self._stages:
                for spec in self._stages[stage].features:
                    out.append((stage, spec))
        return out

    def _spec_exists(self, stage: str, name: str) -> bool:
        """Check if (stage, name) exists in any StageProfile."""
        if stage == "raw":
            return name in ("timestamp", "open", "high", "low", "close", "volume")
        if stage not in self._stages:
            return False
        return any(f.name == name for f in self._stages[stage].features)

    def validate(self) -> list[str]:
        """Static checks. Returns list of error messages. Empty = pass."""
        errors: list[str] = []
        registry = _get_fn_registry()

        all_specs = self._all_feature_specs()

        for stage, spec in all_specs:
            for dep_stage, dep_name in spec.deps:
                if not self._spec_exists(dep_stage, dep_name):
                    errors.append(
                        f"Dep ({dep_stage}, {dep_name}) not found for {stage}/{spec.name}"
                    )
                elif STAGE_INDEX.get(dep_stage, -1) > STAGE_INDEX.get(stage, 99):
                    errors.append(
                        f"Dep ({dep_stage}, {dep_name}) is later than {stage} for {spec.name}"
                    )

            if spec.compute_fn and spec.compute_fn not in registry:
                errors.append(f"compute_fn '{spec.compute_fn}' not in registry for {stage}/{spec.name}")

            for k, v in spec.params.items():
                if not isinstance(v, (int, float, str, bool, type(None))):
                    errors.append(
                        f"Param {k}={v} not JSON-serializable for {stage}/{spec.name}"
                    )

        same_stage_deps = {}
        for stage, spec in all_specs:
            key = (stage, spec.name)
            deps_in_stage = [(ds, dn) for ds, dn in spec.deps if ds == stage]
            if deps_in_stage:
                same_stage_deps[key] = deps_in_stage

        def has_cycle() -> bool:
            graph: dict[str, list[str]] = {}
            for (stage, spec) in all_specs:
                node = f"{stage}::{spec.name}"
                graph[node] = []
                for ds, dn in spec.deps:
                    if ds == stage:
                        graph[node].append(f"{ds}::{dn}")
            visited = set()
            rec_stack = set()

            def dfs(n: str) -> bool:
                visited.add(n)
                rec_stack.add(n)
                for c in graph.get(n, []):
                    if c not in visited:
                        if dfs(c):
                            return True
                    elif c in rec_stack:
                        return True
                rec_stack.discard(n)
                return False

            for n in graph:
                if n not in visited and dfs(n):
                    return True
            return False

        if has_cycle():
            errors.append("Circular dependency within same stage")

        for stage in STAGE_ORDER[1:]:
            if stage in self._stages:
                for spec in self._stages[stage].features:
                    for ds, _ in spec.deps:
                        if ds not in self._stages and ds != "raw":
                            errors.append(
                                f"Stage {ds} required by {stage}/{spec.name} but not in profile"
                            )

        return errors

    def resolve(self) -> ResolvedProfile:
        """Output current full config (post-patch state)."""
        return ResolvedProfile(
            name=self._profile_name,
            stages=dict(self._stages),
            patches=list(self._patches),
            created_at=datetime.now(timezone.utc).isoformat(),
        )

    def run(
        self,
        bars: pl.DataFrame,
        validate_before: bool = False,
        data_source: dict | None = None,
    ) -> Context:
        """Execute pipeline. Returns Context. data_source from DataRegistry for provenance."""
        if validate_before:
            errs = self.validate()
            if errs:
                raise ValueError("Validation failed:\n" + "\n".join(errs))

        ctx = Context(label=self._profile_name)
        if data_source is not None:
            ctx._data_source = data_source

        raw_cols = ["timestamp", "open", "high", "low", "close", "volume"]
        for col in raw_cols:
            if col in bars.columns:
                ctx.put(
                    FeatureKey("raw", col),
                    bars[col],
                    deps=[],
                    warmup=0,
                    description=f"Raw {col}",
                )

        registry = _get_fn_registry()

        for stage in STAGE_ORDER[1:]:
            if stage not in self._stages:
                continue
            sp = self._stages[stage]
            for spec in sp.features:
                if not spec.compute_fn:
                    continue
                fn = registry.get(spec.compute_fn)
                if fn is None:
                    continue
                fn(ctx, **spec.params)

        ctx._profile = self.resolve()
        return ctx
