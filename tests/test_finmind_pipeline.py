"""Tests for FinMind pipeline run_tick_to_ohlcv."""

from pathlib import Path

import polars as pl
import pytest

from apx.datasource.finmind.pipeline import run_tick_to_ohlcv, run_tick_to_ohlcv_chunked
from apx.datasource.finmind.tick_to_ohlcv import TickToOHLCV
from apx.data import DataRegistry


@pytest.fixture
def raw_tick_for_pipeline(tmp_path: Path) -> Path:
    """Create raw tick with match_time (already processed)."""
    raw_dir = tmp_path / "taiwan_futures_tick" / "raw" / "MTX"
    raw_dir.mkdir(parents=True, exist_ok=True)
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

    # Extra columns from TickToOHLCV
    assert "vwap" in df.columns
    assert "tick_count" in df.columns

    # Catalog schema.extra
    cols = reg.columns("futures", "MTX")
    assert "vwap" in cols["extra"]
    assert "tick_count" in cols["extra"]

    # column_info
    info = reg.column_info("futures", "MTX", "vwap")
    assert info["source"] == "computed"
    assert info["compute_transform"] == "TickToOHLCV"

    # load(columns="base")
    df_base = reg.load("futures", "MTX", start="2024-01-01", end="2024-12-31", columns="base")
    assert list(df_base.columns) == base_cols

    # load(columns=[...])
    df_partial = reg.load("futures", "MTX", start="2024-01-01", end="2024-12-31", columns=["timestamp", "close", "vwap"])
    assert list(df_partial.columns) == ["timestamp", "close", "vwap"]


def test_tick_to_ohlcv_extra_columns() -> None:
    """TickToOHLCV.extra_columns returns vwap, tick_count, stddev, skewness, kurtosis."""
    t = TickToOHLCV(group_n=1)
    ec = t.extra_columns
    assert "vwap" in ec
    assert "tick_count" in ec
    assert "stddev" in ec
    assert "skewness" in ec
    assert "kurtosis" in ec
    assert ec["vwap"]["source"] == "computed"
    assert ec["tick_count"]["dtype"] == "int64"


def test_registry_resample_extra_columns(raw_tick_for_pipeline: Path) -> None:
    """Resample preserves extra columns with correct agg (tick_count=sum, vwap=last)."""
    processed_dir = raw_tick_for_pipeline / "processed"
    run_tick_to_ohlcv(
        symbol="MTX",
        data_dir=raw_tick_for_pipeline,
        base_path=processed_dir,
        start_date="2024-01-02",
        end_date="2024-01-02",
        group_n=1,
        instrument={"exchange": "TAIFEX", "point_value": 50},
    )
    reg = DataRegistry(processed_dir)
    df = reg.load("futures", "MTX", start="2024-01-01", end="2024-12-31", resolution="5min")
    assert "vwap" in df.columns
    assert "tick_count" in df.columns
    assert len(df) <= 2


def test_run_tick_to_ohlcv_chunked(raw_tick_for_pipeline: Path) -> None:
    """run_tick_to_ohlcv_chunked produces same output as run_tick_to_ohlcv (memory-safe)."""
    processed_dir = raw_tick_for_pipeline / "processed"
    report = run_tick_to_ohlcv_chunked(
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
    assert "vwap" in df.columns


def test_symbols_with_column(raw_tick_for_pipeline: Path) -> None:
    """symbols_with_column returns symbols that have the extra column."""
    processed_dir = raw_tick_for_pipeline / "processed"
    run_tick_to_ohlcv(
        symbol="MTX",
        data_dir=raw_tick_for_pipeline,
        base_path=processed_dir,
        start_date="2024-01-02",
        end_date="2024-01-02",
        group_n=1,
        instrument={"exchange": "TAIFEX", "point_value": 50},
    )
    reg = DataRegistry(processed_dir)
    syms = reg.symbols_with_column("vwap")
    assert ("futures", "MTX") in syms
