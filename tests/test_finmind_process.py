"""Tests for ProcessTwFuturesTick."""

import polars as pl
import pytest

from apx.datasource.finmind.process import ProcessTwFuturesTick


def test_process_tw_futures_tick() -> None:
    """ProcessTwFuturesTick: date->match_time, volume/2, filter contract_date."""
    df = pl.DataFrame({
        "date": ["2024-01-02 08:45:01", "2024-01-02 08:45:02"],
        "price": [100.0, 100.1],
        "volume": [10.0, 20.0],
        "contract_date": ["202401", "202402"],
    })
    t = ProcessTwFuturesTick()
    result = t.apply(df)
    assert "match_time" in result.columns
    assert "date" not in result.columns
    assert result["volume"].to_list() == [5.0, 10.0]
    assert result.height == 2


def test_process_filters_slash_and_w() -> None:
    """ProcessTwFuturesTick filters contract_date with / or W."""
    df = pl.DataFrame({
        "date": ["2024-01-02 08:45:01", "2024-01-02 08:45:02"],
        "price": [100.0, 100.1],
        "volume": [10.0, 20.0],
        "contract_date": ["202401/202403", "202401W"],
    })
    t = ProcessTwFuturesTick()
    result = t.apply(df)
    assert result.height == 0
