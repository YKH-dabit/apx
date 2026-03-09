"""Tests for TickToOHLCV."""

from datetime import datetime

import polars as pl
import pytest

from apx.datasource.finmind.tick_to_ohlcv import TickToOHLCV


def test_tick_to_ohlcv_basic() -> None:
    """TickToOHLCV aggregates tick to 1-min bars."""
    df = pl.DataFrame({
        "match_time": [
            datetime(2024, 1, 2, 8, 45, 1),
            datetime(2024, 1, 2, 8, 45, 30),
            datetime(2024, 1, 2, 8, 46, 0),
        ],
        "price": [100.0, 100.2, 100.5],
        "volume": [1.0, 2.0, 1.5],
    })
    t = TickToOHLCV(group_n=1)
    result = t.apply(df)
    assert "timestamp" in result.columns
    assert "open" in result.columns
    assert "high" in result.columns
    assert "low" in result.columns
    assert "close" in result.columns
    assert "volume" in result.columns
    assert result.height == 2
    assert result["open"][0] == 100.0
    assert result["close"][0] == 100.2
    assert result["volume"][0] == 3.0
