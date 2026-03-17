"""Wire - assemble, modify, and execute the pipeline."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable

import polars as pl

from apx.context import Context
from apx.contract import ContractSpec, DEFAULT_CONTRACT_SPEC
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


def _parse_dt(s: str, end_of_day: bool = False) -> datetime:
    """Parse ISO date/datetime string to timezone-aware UTC."""
    s = s.replace("Z", "+00:00")
    if "T" in s:
        dt = datetime.fromisoformat(s)
    else:
        dt = datetime.fromisoformat(s + "T23:59:59.999999" if end_of_day else s + "T00:00:00")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _filter_by_date_range(
    bars: pl.DataFrame,
    start: str | None,
    end: str | None,
) -> pl.DataFrame:
    """Filter bars by timestamp. Only applies when timestamp column is datetime type."""
    if "timestamp" not in bars.columns:
        return bars
    ts = bars["timestamp"]
    if not str(ts.dtype).startswith("Datetime"):
        return bars
    if start is not None:
        start_dt = _parse_dt(start, end_of_day=False)
        bars = bars.filter(pl.col("timestamp") >= start_dt)
    if end is not None:
        end_dt = _parse_dt(end, end_of_day=True)
        bars = bars.filter(pl.col("timestamp") <= end_dt)
    return bars


class Wire:
    """Assemble, modify, and execute the pipeline."""

    def __init__(self, profile: ContainerProfile | None = None):
        self._stages: dict[str, StageProfile] = {}
        self._patches: list[PatchRecord] = []
        self._contract_spec: ContractSpec = DEFAULT_CONTRACT_SPEC
        self._date_range: tuple[str | None, str | None] = (None, None)
        if profile is not None:
            self._stages = dict(profile.stages)
        self._profile_name = profile.name if profile else ""

    @property
    def contract_spec(self) -> ContractSpec:
        """Get contract specification."""
        return self._contract_spec

    @contract_spec.setter
    def contract_spec(self, spec: ContractSpec | dict) -> None:
        """Set contract specification. Accepts ContractSpec or dict."""
        if isinstance(spec, dict):
            self._contract_spec = ContractSpec.from_dict(spec)
        else:
            self._contract_spec = spec

    def set_date_range(self, start: str | None = None, end: str | None = None) -> None:
        """設定回測日期範圍。start/end 為 ISO 格式 (e.g. "2024-01-01")。"""
        self._date_range = (start, end)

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

    @staticmethod
    def stages_after(stage: str) -> list[str]:
        """Return list of stages after the given stage."""
        idx = STAGE_INDEX.get(stage, -1)
        if idx < 0:
            return []
        return list(STAGE_ORDER[idx + 1 :])

    @staticmethod
    def stages_between(start: str, end: str) -> list[str]:
        """Return list of stages between start and end (inclusive)."""
        start_idx = STAGE_INDEX.get(start, 0)
        end_idx = STAGE_INDEX.get(end, len(STAGE_ORDER) - 1)
        return list(STAGE_ORDER[start_idx : end_idx + 1])

    def continue_from(
        self,
        ctx: Context,
        from_stage: str | None = None,
        until_stage: str | None = None,
        fork_label: str | None = None,
    ) -> Context:
        """Continue execution from existing Context."""
        if from_stage is None:
            executed_until = getattr(ctx, "_executed_until", None)
            if executed_until:
                next_idx = STAGE_INDEX.get(executed_until, -1) + 1
                from_stage = STAGE_ORDER[next_idx] if next_idx < len(STAGE_ORDER) else "execution"
            else:
                from_stage = "transform"

        label = fork_label or f"{ctx._label}_{from_stage}"
        child = ctx.fork(label=label)

        if hasattr(ctx, "_contract_spec"):
            child._contract_spec = ctx._contract_spec
        if hasattr(self, "_contract_spec"):
            child._contract_spec = self._contract_spec

        registry = _get_fn_registry()
        start_idx = STAGE_INDEX.get(from_stage, 1)
        end_idx = (
            STAGE_INDEX.get(until_stage, len(STAGE_ORDER) - 1)
            if until_stage
            else len(STAGE_ORDER) - 1
        )

        for stage in STAGE_ORDER[start_idx : end_idx + 1]:
            if stage not in self._stages:
                continue
            sp = self._stages[stage]
            for spec in sp.features:
                if not spec.compute_fn:
                    continue
                fn = registry.get(spec.compute_fn)
                if fn is None:
                    continue
                fn(child, **spec.params)

        child._profile = self.resolve()
        child._executed_until = until_stage
        return child

    def run(
        self,
        bars: pl.DataFrame,
        validate_before: bool = False,
        data_source: dict | None = None,
        until_stage: str | None = None,
    ) -> Context:
        """Execute pipeline. Returns Context. data_source from DataRegistry for provenance."""
        if validate_before:
            errs = self.validate()
            if errs:
                raise ValueError("Validation failed:\n" + "\n".join(errs))

        ctx = Context(label=self._profile_name)
        ctx._contract_spec = self._contract_spec
        if data_source is not None:
            ctx._data_source = data_source

        # 日期範圍過濾（若已設定且 bars 有 timestamp）
        if self._date_range != (None, None) and "timestamp" in bars.columns:
            start, end = self._date_range
            if start is not None or end is not None:
                bars = _filter_by_date_range(bars, start, end)
        ctx._date_range = self._date_range

        for col in bars.columns:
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
                if until_stage and stage == until_stage:
                    break
                continue
            sp = self._stages[stage]
            for spec in sp.features:
                if not spec.compute_fn:
                    continue
                fn = registry.get(spec.compute_fn)
                if fn is None:
                    continue
                fn(ctx, **spec.params)

            if until_stage and stage == until_stage:
                break

        ctx._profile = self.resolve()
        ctx._executed_until = until_stage
        return ctx
