"""Tests for FinMindTickSource."""

from pathlib import Path

import polars as pl
import pytest

from apx.datasource.finmind.source import FinMindTickSource


@pytest.fixture
def raw_tick_dir(tmp_path: Path) -> Path:
    """Create raw tick parquets for MTX."""
    raw_dir = tmp_path / "taiwan_futures_tick" / "raw" / "MTX"
    raw_dir.mkdir(parents=True, exist_ok=True)
    df = pl.DataFrame({
        "date": ["2024-01-02 08:45:01", "2024-01-02 08:45:02"],
        "price": [100.0, 100.1],
        "volume": [10.0, 20.0],
        "contract_date": ["202401", "202401"],
    })
    df.write_parquet(raw_dir / "2024-01-02.parquet")
    df2 = pl.DataFrame({
        "date": ["2024-01-03 08:45:01"],
        "price": [101.0],
        "volume": [15.0],
        "contract_date": ["202401"],
    })
    df2.write_parquet(raw_dir / "2024-01-03.parquet")
    return tmp_path


def test_finmind_tick_source_read(raw_tick_dir: Path) -> None:
    """FinMindTickSource reads raw parquets in date range."""
    source = FinMindTickSource(
        data_dir=raw_tick_dir,
        symbol="MTX",
        start_date="2024-01-02",
        end_date="2024-01-03",
    )
    df = source.read()
    assert df.height == 3
    assert "date" in df.columns
    assert source.symbol == "MTX"
    assert source.asset_class == "futures"
