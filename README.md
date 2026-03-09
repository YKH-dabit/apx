# AlphaContext

Context-driven feature pipeline for CTA backtesting. All intermediate outputs (raw prices, technical indicators, signals, position sizing, risk controls) are unified as feature columns with structured keys and automatic dependency tracking.

## Quick Start

```bash
uv sync
uv run python main.py
```

## Usage

```python
from apx import ContainerProfile, FeatureSpec, StageProfile, Wire
from apx.context import Context
from apx.context_view import ContextView
from apx.reporting import generate_report

# Build profile and run pipeline
profile = ContainerProfile(name="exp", stages={...})
wire = Wire(profile)
ctx = wire.run(bars)  # bars: polars DataFrame with OHLCV

# Inspect results
view = ContextView(ctx)
report = generate_report(view)
print(report)
```

## Demos

| Command | Description |
|--------|-------------|
| `uv run python main.py` | Full pipeline demo with synthetic data |
| `uv run python demo.py` | Test scenarios from docs/TESTING.md |
| `uv run pytest tests/ -v` | Run unit tests |

## Project Structure

```
src/apx/
├── core.py          # FeatureKey, FeatureMeta
├── context.py       # Context (put/get/fork/save/load)
├── context_view.py  # Read-only view for analysis
├── profile.py       # FeatureSpec, StageProfile, ContainerProfile
├── wire.py          # Pipeline assembly and execution
├── compute/         # Feature compute functions (transform, signal, sizing, risk, execution)
├── evaluation/      # Performance metrics
├── robustness/      # Robustness analysis
└── reporting/       # Report generation
```

## Requirements

- Python >= 3.14
- polars, numpy, scipy, plotly, rich
