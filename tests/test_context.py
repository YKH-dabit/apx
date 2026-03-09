"""Tests for Context: put/get/fork/save/load."""

import tempfile
from pathlib import Path

import polars as pl

from apx import Context, FeatureKey


def test_context_put_get() -> None:
    """put then get roundtrip."""
    ctx = Context(label="test")
    s = pl.Series("close", [1.0, 2.0, 3.0])
    key = FeatureKey("raw", "close")
    ctx.put(key, s, deps=[], warmup=0, description="test")
    got = ctx.get(key)
    assert got.to_list() == s.to_list()


def test_context_has_keys() -> None:
    """has(key), keys()."""
    ctx = Context(label="test")
    key = FeatureKey("raw", "close")
    ctx.put(key, pl.Series("close", [1.0, 2.0]), deps=[])
    assert ctx.has(key)
    assert not ctx.has(FeatureKey("raw", "nonexistent"))
    assert len(ctx.keys()) == 1
    assert len(ctx.keys(stage="raw")) == 1


def test_context_get_by_stage_name() -> None:
    """get_by_stage_name(stage, name)."""
    ctx = Context(label="test")
    ctx.put(FeatureKey("raw", "close"), pl.Series("close", [1.0, 2.0, 3.0]))
    sigma_key = FeatureKey("transform", "sigma", {"lookback": 60})
    ctx.put(sigma_key, pl.Series("sigma", [0.01] * 3), deps=[("raw", "close")], warmup=60)
    sigma = ctx.get_by_stage_name("transform", "sigma")
    assert len(sigma) == 3


def test_context_fork() -> None:
    """fork: child overlay empty, get from base, put overwrites."""
    ctx = Context(label="parent")
    key = FeatureKey("raw", "close")
    ctx.put(key, pl.Series("close", [1.0, 2.0, 3.0]))
    child = ctx.fork(label="child")
    assert len(child._overlay_columns) == 0
    assert child.get(key).to_list() == [1.0, 2.0, 3.0]
    child.put(key, pl.Series("close", [10.0, 20.0, 30.0]))
    assert child.get(key).to_list() == [10.0, 20.0, 30.0]


def test_context_snapshot() -> None:
    """snapshot merges base + overlay."""
    ctx = Context(label="test")
    ctx.put(FeatureKey("raw", "close"), pl.Series("close", [1.0, 2.0]))
    snap = ctx.snapshot()
    assert "raw::close" in snap.columns


def test_context_effective_start() -> None:
    """effective_start = max(warmup)."""
    ctx = Context(label="test")
    ctx.put(FeatureKey("raw", "close"), pl.Series("close", [1.0, 2.0]), warmup=0)
    ctx.put(FeatureKey("transform", "sigma", {"lookback": 60}), pl.Series("sigma", [0.01] * 2), deps=[("raw", "close")], warmup=60)
    assert ctx.effective_start() == 60


def test_context_save_load() -> None:
    """save/load: keys count preserved."""
    ctx = Context(label="test")
    ctx.put(FeatureKey("raw", "close"), pl.Series("close", [1.0, 2.0, 3.0]))
    ctx.put(FeatureKey("raw", "open"), pl.Series("open", [0.9, 1.9, 2.9]))
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "ctx"
        ctx.save(str(path))
        loaded = Context.load(str(path))
        assert len(loaded.keys()) == len(ctx.keys())
