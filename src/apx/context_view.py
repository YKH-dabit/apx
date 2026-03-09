"""ContextView - read-only interface for external analysis."""

from __future__ import annotations

from typing import TYPE_CHECKING

import polars as pl

from apx.core import FeatureKey

if TYPE_CHECKING:
    from apx.context import Context  # noqa: F401


class ContextView:
    """Read-only view over Context for external analysis."""

    def __init__(self, ctx: Context):
        self._ctx = ctx

    def __getitem__(self, key: FeatureKey | tuple) -> pl.Series:
        """Syntax sugar: view["raw", "close"] or view[FeatureKey(...)]"""
        if isinstance(key, FeatureKey):
            return self._ctx.get(key)
        if isinstance(key, (tuple, list)) and len(key) >= 2:
            stage, nm = key[0], key[1]
            prms = dict(key[2]) if len(key) > 2 else {}
            fk = FeatureKey(stage, nm, prms)
            return self._ctx.get(fk)
        raise TypeError("ContextView[] requires (stage, name) or FeatureKey")

    def query(self, stage: str | None = None, name: str | None = None) -> pl.DataFrame:
        """Filter multiple features, return sub-DataFrame."""
        keys = self._ctx.keys(stage=stage, name=name)
        if not keys:
            return pl.DataFrame()
        col_names = [k.encode() for k in keys]
        df = self._ctx.snapshot()
        return df.select([c for c in col_names if c in df.columns])

    def compare(self, other: ContextView, key: FeatureKey) -> pl.DataFrame:
        """Compare same feature across two Contexts (left join)."""
        col_name = key.encode()
        df_self = self._ctx.snapshot()
        df_other = other._ctx.snapshot()
        if col_name not in df_self.columns or col_name not in df_other.columns:
            raise KeyError(f"Feature {col_name} not in both contexts")
        return pl.DataFrame({
            "self": df_self[col_name],
            "other": df_other[col_name],
        })

    @property
    def df(self) -> pl.DataFrame:
        """Raw DataFrame (snapshot)."""
        return self._ctx.snapshot()

    @property
    def meta(self) -> dict:
        """Raw metadata."""
        return self._ctx._all_metadata()

    @property
    def profile(self):
        """ResolvedProfile that produced this Context."""
        return self._ctx._profile

    def dependency_graph(self) -> dict:
        """Dependency graph as adjacency list. Keys are column names, values are lists of dep column names."""
        meta = self._ctx._all_metadata()
        graph: dict[str, list[str]] = {}
        all_keys = self._ctx._all_keys()

        for col_name, fm in meta.items():
            deps_cols: list[str] = []
            for dep_stage, dep_name in fm.deps:
                for k in all_keys:
                    if k.matches_dep(dep_stage, dep_name):
                        deps_cols.append(k.encode())
                        break
            graph[col_name] = deps_cols
        return graph
