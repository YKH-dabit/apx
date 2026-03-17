"""Context - data holder for the feature pipeline."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING

import polars as pl

from apx.core import FeatureKey, FeatureMeta

if TYPE_CHECKING:
    from apx.contract import ContractSpec
    from apx.profile import ResolvedProfile


def _load_meta_dict(path: Path) -> dict:
    """Load metadata dict. Order: yaml > json > parquet internal."""
    # 1. meta.yaml
    if (path / "meta.yaml").exists():
        import yaml
        return yaml.safe_load((path / "meta.yaml").read_text(encoding="utf-8")) or {}
    # 2. meta.yml
    if (path / "meta.yml").exists():
        import yaml
        return yaml.safe_load((path / "meta.yml").read_text(encoding="utf-8")) or {}
    # 3. meta.json
    if (path / "meta.json").exists():
        return json.loads((path / "meta.json").read_text(encoding="utf-8"))
    # 4. parquet internal metadata
    parquet_path = path / "data.parquet"
    if parquet_path.exists():
        try:
            pm = pl.read_parquet_metadata(parquet_path)
        except AttributeError:
            pm = {}
        raw = pm.get("apx_meta") if isinstance(pm, dict) else None
        if raw:
            return json.loads(raw)
    raise FileNotFoundError(
        "No metadata found (meta.yaml, meta.yml, meta.json, or parquet metadata)"
    )


class Context:
    """
    Data holder: polars DataFrame + metadata dict.
    Copy-on-write: fork() does not copy _df; get() checks overlay then base; put() always writes to overlay.
    """

    STAGE_ORDER = ("raw", "transform", "signal", "ensemble", "sizing", "risk", "execution")

    def __init__(
        self,
        label: str = "",
        base: Context | None = None,
        profile: ResolvedProfile | None = None,
    ):
        self._df: pl.DataFrame = pl.DataFrame()
        self._metadata: dict[str, FeatureMeta] = {}
        self._base: Context | None = base
        self._overlay_columns: set[str] = set()
        self._profile: ResolvedProfile | None = profile
        self._label: str = label
        self._date_range: tuple[str | None, str | None] = (None, None)
        self._contract_spec: ContractSpec = self._resolve_contract_spec(base)
        self._executed_until: str | None = self._resolve_executed_until(base)

    def _resolve_executed_until(self, base: Context | None) -> str | None:
        if base is not None and hasattr(base, "_executed_until"):
            return base._executed_until
        return None

    def _resolve_contract_spec(self, base: Context | None) -> "ContractSpec":
        from apx.contract import DEFAULT_CONTRACT_SPEC
        if base is not None and hasattr(base, "_contract_spec"):
            return base._contract_spec
        return DEFAULT_CONTRACT_SPEC

    @property
    def contract_spec(self) -> "ContractSpec":
        """Get contract specification."""
        return self._contract_spec

    @property
    def point_value(self) -> float:
        """Get contract multiplier (shortcut)."""
        return self._contract_spec.point_value

    @property
    def executed_until(self) -> str | None:
        """Last executed stage, or None if unknown."""
        return self._executed_until

    @property
    def can_continue_from(self) -> list[str]:
        """List of stages that can be continued from."""
        from apx.wire import Wire
        if self._executed_until is None:
            return []
        return Wire.stages_after(self._executed_until)

    @property
    def date_range(self) -> tuple[str | None, str | None]:
        """回測日期範圍 (start, end)，ISO 格式。"""
        return self._date_range

    def put(
        self,
        key: FeatureKey,
        series: pl.Series,
        deps: list[tuple[str, str]] | None = None,
        warmup: int = 0,
        description: str = "",
    ) -> None:
        """Write feature. Encode key to column name, add to _df, register _metadata."""
        col_name = key.encode()
        deps = deps or []

        if self._df.is_empty():
            self._df = pl.DataFrame({col_name: series})
        else:
            self._df = self._df.with_columns(series.alias(col_name))

        self._overlay_columns.add(col_name)
        self._metadata[col_name] = FeatureMeta(
            key=key,
            deps=deps,
            warmup=warmup,
            computed_at=datetime.now(timezone.utc).isoformat(),
            description=description,
        )

    def get(self, key: FeatureKey) -> pl.Series:
        """Read feature. Check overlay first, then base chain."""
        col_name = key.encode()

        if col_name in self._overlay_columns:
            return self._df[col_name]

        if self._base is not None:
            return self._base.get(key)

        raise KeyError(f"Feature not found: {key.encode()}")

    def get_by_stage_name(self, stage: str, name: str) -> pl.Series:
        """Get any feature matching (stage, name). Params ignored (for deps)."""
        for k in self._all_keys():
            if k.matches_dep(stage, name):
                return self.get(k)
        raise KeyError(f"No feature found for ({stage}, {name})")

    def has(self, key: FeatureKey) -> bool:
        """Check if feature exists."""
        col_name = key.encode()
        if col_name in self._overlay_columns:
            return True
        if self._base is not None:
            return self._base.has(key)
        return False

    def _all_keys(self) -> list[FeatureKey]:
        """Collect all FeatureKeys from self and base, overlay overrides base."""
        seen: set[str] = set()
        keys: list[FeatureKey] = []

        def collect(ctx: Context | None) -> None:
            if ctx is None:
                return
            collect(ctx._base)
            for col in ctx._overlay_columns:
                if col not in seen:
                    seen.add(col)
                    keys.append(FeatureKey.from_column_name(col))

        collect(self)
        return keys

    def keys(
        self,
        stage: str | None = None,
        name: str | None = None,
    ) -> list[FeatureKey]:
        """Filter existing features. No args = list all."""
        all_keys = self._all_keys()
        if stage is not None:
            all_keys = [k for k in all_keys if k.stage == stage]
        if name is not None:
            all_keys = [k for k in all_keys if k.name == name]
        return all_keys

    def _find_key_for_dep(self, dep_stage: str, dep_name: str) -> FeatureKey | None:
        """Find any FeatureKey matching (dep_stage, dep_name)."""
        for k in self._all_keys():
            if k.matches_dep(dep_stage, dep_name):
                return k
        return None

    def fork(self, label: str = "") -> Context:
        """Create child Context. base points to self, overlay empty."""
        child = Context(label=label, base=self)
        return child

    def _all_metadata(self) -> dict[str, FeatureMeta]:
        """Merge metadata from base + overlay (overlay overrides)."""
        result: dict[str, FeatureMeta] = {}
        if self._base is not None:
            result.update(self._base._all_metadata())
        for col in self._overlay_columns:
            result[col] = self._metadata[col]
        return result

    def effective_start(self) -> int:
        """Max warmup across all features."""
        meta = self._all_metadata()
        return max((m.warmup for m in meta.values()), default=0)

    def snapshot(self) -> pl.DataFrame:
        """Merge base chain + overlay into full DataFrame."""
        if self._base is None:
            return self._df.clone()

        base_df = self._base.snapshot()
        if not self._overlay_columns:
            return base_df

        overlay_df = self._df.select(list(self._overlay_columns))
        return base_df.with_columns(overlay_df)

    def save(self, path: str) -> None:
        """Write data.parquet + meta.json per section 7."""
        p = Path(path)
        p.mkdir(parents=True, exist_ok=True)

        df = self.snapshot()
        meta = self._all_metadata()
        features_dict: dict[str, dict] = {}
        for col_name, fm in meta.items():
            features_dict[col_name] = fm.to_dict()

        profile_data = None
        if self._profile is not None:
            profile_data = {
                "name": self._profile.name,
                "stages": _serialize_stages(self._profile.stages),
                "patches": [
                    {
                        "action": pr.action,
                        "stage": pr.stage,
                        "feature_name": pr.feature_name,
                        "params": pr.params,
                        "timestamp": pr.timestamp,
                    }
                    for pr in self._profile.patches
                ],
            }

        meta_dict = {
            "label": self._label,
            "profile": profile_data,
            "features": features_dict,
            "contract_spec": self._contract_spec.to_dict(),
        }
        meta_str = json.dumps(meta_dict, indent=2)
        (p / "meta.json").write_text(meta_str, encoding="utf-8")
        # Write parquet with embedded metadata for fallback load (yaml > json > parquet)
        try:
            df.write_parquet(p / "data.parquet", metadata={"apx_meta": json.dumps(meta_dict)})
        except TypeError:
            df.write_parquet(p / "data.parquet")

    @classmethod
    def load(cls, path: str) -> Context:
        """Load from path (data.parquet + metadata). Metadata load order: yaml > json > parquet internal."""
        p = Path(path)
        df = pl.read_parquet(p / "data.parquet")
        meta_dict = _load_meta_dict(p)
        features = meta_dict.get("features", {})

        ctx = cls(label=meta_dict.get("label", ""))
        ctx._df = df
        ctx._overlay_columns = set(df.columns)
        if "contract_spec" in meta_dict:
            from apx.contract import ContractSpec
            ctx._contract_spec = ContractSpec.from_dict(meta_dict["contract_spec"])
        for col_name in df.columns:
            if col_name in features:
                fm = FeatureMeta.from_dict(features[col_name], col_name)
            else:
                key = FeatureKey.from_column_name(col_name)
                fm = FeatureMeta(key=key, deps=[], warmup=0, description="")
            ctx._metadata[col_name] = fm

        return ctx


def _serialize_stages(stages: dict) -> dict:
    """Serialize StageProfile dict for JSON."""

    out: dict = {}
    for name, sp in stages.items():
        out[name] = {
            "name": sp.name,
            "stage": sp.stage,
            "features": [
                {
                    "name": f.name,
                    "params": f.params,
                    "compute_fn": f.compute_fn,
                    "deps": [list(d) for d in f.deps],
                    "warmup": f.warmup,
                }
                for f in sp.features
            ],
        }
    return out
