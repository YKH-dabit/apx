"""Profile system: FeatureSpec, StageProfile, ContainerProfile, ResolvedProfile, PatchRecord."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class FeatureSpec:
    """Configuration for a single feature."""

    name: str
    params: dict[str, Any] = field(default_factory=dict)
    compute_fn: str = ""
    deps: list[tuple[str, str]] = field(default_factory=list)
    warmup: int = 0


@dataclass
class StageProfile:
    """Configuration for a single stage."""

    name: str
    stage: str
    features: list[FeatureSpec] = field(default_factory=list)


@dataclass
class ContainerProfile:
    """Top-level container. One level only, no nesting."""

    name: str
    stages: dict[str, StageProfile] = field(default_factory=dict)


@dataclass
class PatchRecord:
    """Record of a patch operation for audit."""

    action: str  # "set_stage" | "patch" | "add_feature" | "remove_feature"
    stage: str
    feature_name: str | None
    params: dict[str, Any] | None
    timestamp: str


@dataclass
class ResolvedProfile:
    """Full resolved configuration snapshot from Wire.resolve() or run()."""

    name: str
    stages: dict[str, StageProfile]
    patches: list[PatchRecord]
    created_at: str
