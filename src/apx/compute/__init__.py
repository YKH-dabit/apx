"""Compute function registry and built-in compute functions."""

from __future__ import annotations

from collections.abc import Callable

_FN_REGISTRY: dict[str, Callable] = {}


def register(name: str):
    """Decorator to register a compute function."""

    def decorator(fn: Callable):
        _FN_REGISTRY[name] = fn
        return fn

    return decorator


def get_registry() -> dict[str, Callable]:
    """Get the compute function registry."""
    return _FN_REGISTRY


def _register_builtins() -> None:
    """Register all built-in compute functions (import triggers @register decorators)."""
    from apx.compute import ensemble, execution, raw, risk, signal, sizing, transform  # noqa: F401


_register_builtins()
