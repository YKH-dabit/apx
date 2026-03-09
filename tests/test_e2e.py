"""End-to-end tests: run, save/load, evaluation, reporting."""

import tempfile
from pathlib import Path


from apx import Context, Wire
from apx.context_view import ContextView
from apx.evaluation import evaluate_performance
from apx.reporting import generate_report


def test_e2e_save_load(synthetic_bars, default_profile) -> None:
    """run -> save -> load: keys count preserved."""
    wire = Wire(default_profile)
    ctx = wire.run(synthetic_bars)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "ctx"
        ctx.save(str(path))
        loaded = Context.load(str(path))
        assert len(loaded.keys()) == len(ctx.keys())


def test_evaluation_reporting(ctx) -> None:
    """evaluate_performance, generate_report return expected types."""
    view = ContextView(ctx)
    metrics = evaluate_performance(view)
    assert hasattr(metrics, "total_return")
    assert hasattr(metrics, "sharpe_ratio")
    assert hasattr(metrics, "max_drawdown")
    assert hasattr(metrics, "win_rate")
    assert hasattr(metrics, "n_bars")

    report = generate_report(view)
    assert isinstance(report, str)
    assert "=== Backtest Report ===" in report
    assert "Total Return" in report
    assert "Sharpe Ratio" in report
    assert "Max Drawdown" in report
    assert "Win Rate" in report
    assert "Bars" in report
