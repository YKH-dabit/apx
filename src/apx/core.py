"""Core data structures: FeatureKey and FeatureMeta."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class FeatureKey:
    """
    Identity of a feature in the pipeline.
    stage: "raw" | "transform" | "signal" | "ensemble" | "sizing" | "risk" | "execution"
    name: semantic name, e.g. "sigma", "breakout", "target_position"
    params: {"lookback": 60, "method": "ewma"}, different params = different feature
    """

    stage: str
    name: str
    params: dict[str, Any] = field(default_factory=dict)

    def encode(self) -> str:
        """
        Serialize to column name: {stage}::{name}::{key1=val1,key2=val2}
        params sorted by key for deterministic output. Omit third segment when no params.
        """
        if not self.params:
            return f"{self.stage}::{self.name}"
        parts = []
        for k in sorted(self.params.keys()):
            v = self.params[k]
            if isinstance(v, str):
                parts.append(f"{k}={v}")
            elif isinstance(v, bool):
                parts.append(f"{k}={str(v).lower()}")
            else:
                parts.append(f"{k}={v}")
        return f"{self.stage}::{self.name}::{','.join(parts)}"

    @classmethod
    def from_column_name(cls, s: str) -> FeatureKey:
        """Deserialize from column name string."""
        parts = s.split("::", 2)
        if len(parts) == 2:
            return cls(stage=parts[0], name=parts[1], params={})
        if len(parts) == 3:
            params: dict[str, Any] = {}
            if parts[2]:
                for pair in parts[2].split(","):
                    if "=" in pair:
                        k, v = pair.split("=", 1)
                        k = k.strip()
                        v = v.strip()
                        if v.lower() == "true":
                            params[k] = True
                        elif v.lower() == "false":
                            params[k] = False
                        else:
                            try:
                                params[k] = int(v)
                            except ValueError:
                                try:
                                    params[k] = float(v)
                                except ValueError:
                                    params[k] = v
            return cls(stage=parts[0], name=parts[1], params=params)
        raise ValueError(f"Invalid column name format: {s}")

    def _sorted_params_tuple(self) -> tuple[tuple[str, Any], ...]:
        """For equality/hash: params as sorted tuple of (k, v)."""
        return tuple((k, self.params[k]) for k in sorted(self.params.keys()))

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, FeatureKey):
            return NotImplemented
        return (
            self.stage == other.stage
            and self.name == other.name
            and self._sorted_params_tuple() == other._sorted_params_tuple()
        )

    def __hash__(self) -> int:
        return hash((self.stage, self.name, self._sorted_params_tuple()))

    def matches_dep(self, dep_stage: str, dep_name: str) -> bool:
        """Check if this key satisfies a dependency (stage, name) - params ignored."""
        return self.stage == dep_stage and self.name == dep_name


@dataclass
class FeatureMeta:
    """
    Metadata attached to each feature.
    deps: list of (stage, name) - no params
    warmup: first N bars are warmup, values unreliable
    """

    key: FeatureKey
    deps: list[tuple[str, str]]
    warmup: int = 0
    computed_at: str | None = None
    description: str = ""

    def to_dict(self) -> dict[str, Any]:
        """For JSON serialization."""
        return {
            "stage": self.key.stage,
            "name": self.key.name,
            "params": self.key.params,
            "deps": [list(d) for d in self.deps],
            "warmup": self.warmup,
            "computed_at": self.computed_at,
            "description": self.description,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any], column_name: str) -> FeatureMeta:
        """From JSON deserialization. column_name used to reconstruct FeatureKey."""
        key = FeatureKey.from_column_name(column_name)
        deps_raw = d.get("deps", [])
        deps = (
            [tuple(x) for x in deps_raw]
            if deps_raw and isinstance(deps_raw[0], (list, tuple))
            else list(deps_raw)
        )
        return cls(
            key=key,
            deps=deps,
            warmup=d.get("warmup", 0),
            computed_at=d.get("computed_at"),
            description=d.get("description", ""),
        )
