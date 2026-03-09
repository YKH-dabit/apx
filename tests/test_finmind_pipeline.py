"""Tests for FinMind pipeline run_tick_to_ohlcv."""

from pathlib import Path

import polars as pl
import pytest

from apx.datasource.finmind.pipeline import run_tick_to_ohlcv
from apx.datasource.finmind.process import ProcessTwFuturesTick
from apx.data import DataRegistry


@pytest.fixture
def raw_tick_for_pipeline(tmp_path: Path) -> Path:
    """Create raw tick with match_time (already processed)."""
    raw_dir = tmp_path / "taiwan_futures_tick" / "raw" / "MTX"
    raw_dir.mkdir(parents=True, exist_ok=True)
    from datetime import datetime
    df = pl.DataFrame({
        "date": [
            "2024-01-02 08:45:01",
            "2024-01-02 08:45:30",
            "2024-01-02 08:46:00",
        ],
        "price": [100.0, 100.2, 100.5],
        "volume": [5.0, 10.0, 7.5],
        "contract_date": ["202401", "202401", "202401"],
    })
    df.write_parquet(raw_dir / "2024-01-02.parquet")
    return tmp_path


def test_run_tick_to_ohlcv(raw_tick_for_pipeline: Path) -> None:
    """run_tick_to_ohlcv: raw tick -> processed parquet -> DataRegistry load."""
    processed_dir = raw_tick_for_pipeline / "processed"
    report = run_tick_to_ohlcv(
        symbol="MTX",
        data_dir=raw_tick_for_pipeline,
        base_path=processed_dir,
        start_date="2024-01-02",
        end_date="2024-01-02",
        group_n=1,
        instrument={"exchange": "TAIFEX", "point_value": 50},
    )
    assert report.output_rows == 2
    assert "year=2024" in report.partitions_written
    reg = DataRegistry(processed_dir)
    df = reg.load("futures", "MTX", start="2024-01-01", end="2024-12-31")
    assert len(df) == 2
    base_cols = ["timestamp", "open", "high", "low", "close", "volume"]
    for c in base_cols:
        assert c in df.columns
