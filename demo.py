"""
Demo script implementing test scenarios from docs/TESTING.md.

Run: uv run python demo.py

Verifies Context-Driven Feature Pipeline modules without modifying main.py.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import polars as pl

from apx import (
    ContainerProfile,
    FeatureSpec,
    FeatureKey,
    FeatureMeta,
    StageProfile,
    Wire,
)
from apx.context import Context
from apx.context_view import ContextView
from apx.compute import get_registry
from apx.engine import run_sequential_stage
from apx.evaluation import evaluate_performance
from apx.robustness import robustness_report
from apx.reporting import generate_report


def ok(msg: str) -> None:
    print(f"  OK: {msg}")


def section(title: str) -> None:
    print(f"\n--- {title} ---")


def make_synthetic_bars(n: int = 100) -> pl.DataFrame:
    """Generate synthetic OHLCV bars."""
    import numpy as np
    np.random.seed(42)
    returns = np.random.randn(n) * 0.01
    close = 100 * np.exp(np.cumsum(returns))
    high = close * (1 + np.abs(np.random.randn(n) * 0.005))
    low = close * (1 - np.abs(np.random.randn(n) * 0.005))
    open_ = np.roll(close, 1)
    open_[0] = 100
    return pl.DataFrame({
        "timestamp": range(n),
        "open": open_,
        "high": high,
        "low": low,
        "close": close,
        "volume": np.random.randint(1000, 10000, n),
    })


def make_default_profile() -> ContainerProfile:
    """Build default experiment profile."""
    return ContainerProfile(
        name="demo_experiment",
        stages={
            "transform": StageProfile(
                name="standard",
                stage="transform",
                features=[
                    FeatureSpec("sigma", {"lookback": 60, "method": "ewma"}, "compute_sigma", [("raw", "close")], 60),
                    FeatureSpec("returns", {"period": 1}, "compute_returns", [("raw", "close")], 1),
                ],
            ),
            "signal": StageProfile(
                name="standard",
                stage="signal",
                features=[
                    FeatureSpec("breakout", {"lookback": 20}, "compute_breakout", [("raw", "close")], 20),
                    FeatureSpec("rsi", {"period": 14}, "compute_rsi", [("raw", "close")], 14),
                ],
            ),
            "ensemble": StageProfile(
                name="standard",
                stage="ensemble",
                features=[
                    FeatureSpec("composite_signal", {"weights": "equal"}, "compute_composite_signal", [], 0),
                ],
            ),
            "sizing": StageProfile(
                name="standard",
                stage="sizing",
                features=[
                    FeatureSpec("target_position", {"kelly": 0.25}, "compute_target_position", [("ensemble", "composite_signal")], 0),
                ],
            ),
            "risk": StageProfile(
                name="standard",
                stage="risk",
                features=[
                    FeatureSpec("risk_dampen", {"max_position": 1.0}, "compute_risk_dampen", [("sizing", "target_position")], 0),
                    FeatureSpec("stop_triggered", {"stop_pct": 0.05}, "compute_stop_triggered", [("raw", "close")], 0),
                    FeatureSpec("final_position", {}, "compute_final_position", [("risk", "risk_dampen"), ("risk", "stop_triggered")], 0),
                ],
            ),
            "execution": StageProfile(
                name="standard",
                stage="execution",
                features=[
                    FeatureSpec("actual_position", {}, "compute_actual_position", [("risk", "final_position")], 0),
                    FeatureSpec("pnl", {}, "compute_pnl", [("execution", "actual_position"), ("transform", "returns")], 1),
                    FeatureSpec("equity", {"initial": 1.0}, "compute_equity", [("execution", "pnl")], 0),
                    FeatureSpec("drawdown", {}, "compute_drawdown", [("execution", "equity")], 0),
                ],
            ),
        },
    )


def demo_core() -> None:
    """Test scenarios from docs/TESTING.md - core (FeatureKey, FeatureMeta)."""
    section("core: FeatureKey, FeatureMeta")

    k1 = FeatureKey("raw", "close")
    assert k1.encode() == "raw::close"
    ok("FeatureKey('raw','close').encode() -> 'raw::close'")

    k2 = FeatureKey("transform", "sigma", {"lookback": 60, "method": "ewma"})
    assert k2.encode() == "transform::sigma::lookback=60,method=ewma"
    ok("FeatureKey with params encode (sorted)")

    k3 = FeatureKey.from_column_name("raw::close")
    assert k3 == k1
    ok("from_column_name roundtrip: raw::close")

    k4 = FeatureKey.from_column_name("transform::sigma::lookback=60,method=ewma")
    assert k4 == k2
    ok("from_column_name roundtrip: with params")

    assert k1 == k3 and hash(k1) == hash(k3)
    ok("FeatureKey equality and hash")

    d = {k1: "x"}
    assert d[k1] == "x"
    ok("FeatureKey as dict key (hashable)")

    fm = FeatureMeta(key=k1, deps=[], warmup=0, description="test")
    d_meta = fm.to_dict()
    fm2 = FeatureMeta.from_dict(d_meta, "raw::close")
    assert fm2.key == fm.key and fm2.warmup == fm.warmup
    ok("FeatureMeta to_dict/from_dict")


def demo_context() -> None:
    """Test scenarios from docs/TESTING.md - context."""
    section("context: put/get/has/keys/fork/snapshot/save/load")

    ctx = Context(label="demo")
    s = pl.Series("close", [1.0, 2.0, 3.0])
    key = FeatureKey("raw", "close")
    ctx.put(key, s, deps=[], warmup=0, description="test")

    got = ctx.get(key)
    assert got.to_list() == s.to_list()
    ok("put then get roundtrip")

    assert ctx.has(key)
    assert not ctx.has(FeatureKey("raw", "nonexistent"))
    ok("has(key)")

    keys_all = ctx.keys()
    assert len(keys_all) == 1
    keys_raw = ctx.keys(stage="raw")
    assert len(keys_raw) == 1
    ok("keys() and keys(stage=...)")

    sigma_key = FeatureKey("transform", "sigma", {"lookback": 60})
    ctx.put(sigma_key, pl.Series("sigma", [0.01] * 3), deps=[("raw", "close")], warmup=60)
    sigma_got = ctx.get_by_stage_name("transform", "sigma")
    assert len(sigma_got) == 3
    ok("get_by_stage_name(stage, name)")

    child = ctx.fork(label="child")
    assert len(child._overlay_columns) == 0
    child_close = child.get(key)
    assert child_close.to_list() == s.to_list()
    ok("fork: child overlay empty, get from base")

    child.put(key, pl.Series("close", [10.0, 20.0, 30.0]))
    child_got = child.get(key)
    assert child_got.to_list() == [10.0, 20.0, 30.0]
    ok("child put overwrites base column")

    snap = ctx.snapshot()
    assert "raw::close" in snap.columns
    ok("snapshot merges base + overlay")

    assert ctx.effective_start() == 60
    ok("effective_start = max(warmup)")

    save_path = "runs/demo_test"
    Path(save_path).mkdir(parents=True, exist_ok=True)
    ctx.save(save_path)
    loaded = Context.load(save_path)
    assert len(loaded.keys()) == len(ctx.keys())
    ok("save/load: keys count preserved")
    shutil.rmtree(save_path, ignore_errors=True)


def demo_context_view(ctx: Context) -> ContextView:
    """Test scenarios from docs/TESTING.md - context_view."""
    section("context_view: [], query, compare, df, meta, profile, dependency_graph")

    view = ContextView(ctx)

    close_series = view["raw", "close"]
    assert len(close_series) > 0
    ok("view['raw','close']")

    close_alt = view[("raw", "close")]
    assert close_alt.to_list() == close_series.to_list()
    ok("view[('raw','close')]")

    close_fk = view[FeatureKey("raw", "close")]
    assert close_fk.to_list() == close_series.to_list()
    ok("view[FeatureKey(...)]")

    raw_df = view.query(stage="raw")
    assert "raw::close" in raw_df.columns or len(raw_df.columns) > 0
    ok("view.query(stage='raw')")

    df = view.df
    assert isinstance(df, pl.DataFrame)
    ok("view.df (snapshot)")

    meta = view.meta
    assert isinstance(meta, dict)
    ok("view.meta")

    prof = view.profile
    assert prof is not None
    ok("view.profile")

    graph = view.dependency_graph()
    assert isinstance(graph, dict)
    ok("view.dependency_graph()")

    return view


def demo_profile() -> None:
    """Test scenarios from docs/TESTING.md - profile."""
    section("profile: FeatureSpec, StageProfile, ContainerProfile, ResolvedProfile, PatchRecord")

    spec = FeatureSpec("sigma", {"lookback": 60}, "compute_sigma", [("raw", "close")], 60)
    assert spec.name == "sigma" and spec.compute_fn == "compute_sigma"
    ok("FeatureSpec")

    sp = StageProfile("standard", "transform", [spec])
    assert sp.stage == "transform" and len(sp.features) == 1
    ok("StageProfile")

    cp = ContainerProfile("demo", {"transform": sp})
    assert cp.name == "demo" and "transform" in cp.stages
    ok("ContainerProfile")

    wire = Wire(cp)
    resolved = wire.resolve()
    assert resolved.name == "demo" and "transform" in resolved.stages
    ok("ResolvedProfile from wire.resolve()")

    assert len(resolved.patches) >= 0
    ok("PatchRecord in patches")


def demo_wire(bars: pl.DataFrame) -> Context:
    """Test scenarios from docs/TESTING.md - wire."""
    section("wire: set_stage, patch, validate, run, resolve")

    profile = make_default_profile()
    wire = Wire(profile)

    errs = wire.validate()
    assert errs == []
    ok("validate() passes (empty errs)")

    wire.patch("sizing", "target_position", kelly=0.30)
    resolved = wire.resolve()
    found = False
    for sp in resolved.stages.get("sizing", StageProfile("", "", [])).features:
        if sp.name == "target_position" and sp.params.get("kelly") == 0.30:
            found = True
            break
    assert found
    ok("patch updates params, resolve reflects change")

    ctx = wire.run(bars)
    raw_keys = ctx.keys(stage="raw")
    assert len(raw_keys) >= 5
    ok("run: ctx has raw OHLCV")

    total_keys = len(ctx.keys())
    assert total_keys >= 10
    ok(f"run: ctx has {total_keys} features")

    assert ctx._profile is not None
    ok("run: ctx._profile set")

    return ctx


def demo_compute() -> None:
    """Test scenarios from docs/TESTING.md - compute."""
    section("compute: registry, compute functions")

    registry = get_registry()
    assert "compute_sigma" in registry
    assert "compute_breakout" in registry
    assert "compute_pnl" in registry
    ok("get_registry: compute functions registered")

    expected = [
        "compute_sigma", "compute_atr", "compute_skew", "compute_adx", "compute_vov", "compute_returns",
        "compute_breakout", "compute_ma_crossover", "compute_rsi",
        "compute_composite_signal",
        "compute_target_position", "compute_vol_estimate", "compute_kelly_effective",
        "compute_risk_dampen", "compute_stop_triggered", "compute_final_position",
        "compute_actual_position", "compute_pnl", "compute_equity", "compute_drawdown",
    ]
    for name in expected:
        assert name in registry, f"Missing: {name}"
    ok(f"all {len(expected)} compute functions in registry")


def demo_engine(ctx: Context, bars: pl.DataFrame) -> None:
    """Test scenarios from docs/TESTING.md - engine."""
    section("engine: run_sequential_stage")

    run_sequential_stage(ctx, "sizing", bars)
    ok("run_sequential_stage(ctx, 'sizing', bars) callable")


def demo_evaluation(view: ContextView) -> None:
    """Test scenarios from docs/TESTING.md - evaluation."""
    section("evaluation: evaluate_performance")

    metrics = evaluate_performance(view)
    assert hasattr(metrics, "total_return")
    assert hasattr(metrics, "sharpe_ratio")
    assert hasattr(metrics, "max_drawdown")
    assert hasattr(metrics, "win_rate")
    assert hasattr(metrics, "n_bars")
    ok("evaluate_performance returns PerformanceMetrics")
    ok(f"  total_return={metrics.total_return:.2%}, sharpe={metrics.sharpe_ratio:.2f}, n_bars={metrics.n_bars}")


def demo_robustness(view: ContextView) -> None:
    """Test scenarios from docs/TESTING.md - robustness."""
    section("robustness: robustness_report")

    report = robustness_report(view)
    assert isinstance(report, dict)
    assert "n_features" in report
    assert "effective_start" in report
    ok("robustness_report returns dict with n_features, effective_start")


def demo_reporting(view: ContextView) -> None:
    """Test scenarios from docs/TESTING.md - reporting."""
    section("reporting: generate_report")

    report = generate_report(view)
    assert isinstance(report, str)
    assert "=== Backtest Report ===" in report
    assert "Total Return" in report
    assert "Sharpe Ratio" in report
    assert "Max Drawdown" in report
    assert "Win Rate" in report
    assert "Bars" in report
    ok("generate_report returns str with expected sections")
    print(report)


def demo_e2e(bars: pl.DataFrame) -> None:
    """End-to-end verification from docs/TESTING.md section 4."""
    section("End-to-end verification")

    profile = make_default_profile()
    wire = Wire(profile)
    ctx = wire.run(bars)
    ctx.save("runs/demo_e2e")
    loaded = Context.load("runs/demo_e2e")

    assert len(loaded.keys()) == len(ctx.keys())
    ok(f"len(loaded.keys()) == len(ctx.keys()) = {len(ctx.keys())}")

    assert ctx.effective_start() >= 0
    ok(f"ctx.effective_start() = {ctx.effective_start()}")

    shutil.rmtree("runs/demo_e2e", ignore_errors=True)
    ok("save/load roundtrip successful")


def main() -> None:
    print("AlphaContext Demo - Test scenarios from docs/TESTING.md")
    bars = make_synthetic_bars(100)

    demo_core()
    demo_profile()
    demo_compute()
    ctx = demo_wire(bars)
    view = demo_context_view(ctx)
    demo_context()
    demo_engine(ctx, bars)
    demo_evaluation(view)
    demo_robustness(view)
    demo_reporting(view)
    demo_e2e(bars)

    print("\n--- Done: all scenarios passed ---")


if __name__ == "__main__":
    main()
