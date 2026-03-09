"""Tests for compute: registry, compute functions."""

from apx.compute import get_registry


def test_registry_has_compute_functions() -> None:
    """get_registry contains compute_sigma, compute_breakout, compute_pnl, etc."""
    registry = get_registry()
    assert "compute_sigma" in registry
    assert "compute_breakout" in registry
    assert "compute_pnl" in registry
    assert "compute_equity" in registry
    assert "compute_composite_signal" in registry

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
