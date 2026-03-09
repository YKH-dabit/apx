"""Main entry point - demo of Context-Driven Feature Pipeline."""

import polars as pl

from apx import ContainerProfile, FeatureSpec, StageProfile, Wire
from apx.context import Context
from apx.context_view import ContextView
from apx.reporting import generate_report


def make_default_profile() -> ContainerProfile:
    """Build default experiment profile."""
    return ContainerProfile(
        name="default_experiment",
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


def make_synthetic_bars(n: int = 500) -> pl.DataFrame:
    """Generate synthetic OHLCV bars for demo."""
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


def main():
    print("Context-Driven Feature Pipeline Demo\n")
    profile = make_default_profile()
    wire = Wire(profile)
    bars = make_synthetic_bars(500)

    errs = wire.validate()
    if errs:
        print("Validation errors:", errs)
        return
    print("Running pipeline...")
    ctx = wire.run(bars)
    view = ContextView(ctx)

    print(f"Context label: {ctx._label}")
    print(f"Features: {len(ctx.keys())}")
    print(f"Effective start: {ctx.effective_start()}")

    report = generate_report(view)
    print("\n" + report)

    ctx.save("runs/demo")
    loaded = Context.load("runs/demo")
    print(f"\nSaved and loaded: {len(loaded.keys())} features")


if __name__ == "__main__":
    main()
