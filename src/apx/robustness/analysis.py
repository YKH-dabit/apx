"""Robustness analysis from ContextView."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from apx.context_view import ContextView


def robustness_report(view: ContextView) -> dict:
    """Produce robustness report from ContextView (placeholder for full analysis)."""
    meta = view.meta
    ctx = getattr(view, "_ctx", None)
    effective_start = ctx.effective_start() if ctx is not None else 0
    return {
        "n_features": len(meta),
        "effective_start": effective_start,
        "profile": str(view.profile) if view.profile else None,
    }
