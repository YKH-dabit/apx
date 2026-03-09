"""Pytest fixtures for AlphaContext tests."""

import numpy as np
import polars as pl
import pytest

from apx import ContainerProfile, FeatureSpec, StageProfile, Wire


@pytest.fixture
def synthetic_bars() -> pl.DataFrame:
    """Generate synthetic OHLCV bars (n=100)."""
    np.random.seed(42)
    n = 100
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


@pytest.fixture
def default_profile() -> ContainerProfile:
    """Default experiment profile."""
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


@pytest.fixture
def ctx(synthetic_bars: pl.DataFrame, default_profile: ContainerProfile):
    """Context from Wire.run(bars)."""
    wire = Wire(default_profile)
    return wire.run(synthetic_bars)
