"""Tests for continuous_contract."""

import polars as pl
import pytest

from apx.datasource.finmind.continuous_contract import (
    extend_futures,
    get_contract_for_date,
    get_continuous_contract_series,
)


@pytest.fixture
def daily_df() -> pl.DataFrame:
    """Synthetic Taiwan futures daily with contract_date, date, close."""
    return pl.DataFrame({
        "date": ["2024-01-02", "2024-01-02", "2024-01-03", "2024-01-03"],
        "contract_date": ["202401", "202402", "202401", "202402"],
        "close": [100.0, 100.5, 101.0, 101.2],
    })


def test_extend_futures(daily_df: pl.DataFrame) -> None:
    """extend_futures adds expiry_date and days_to_expire."""
    result = extend_futures(daily_df)
    assert "expiry_date" in result.columns
    assert "days_to_expire" in result.columns
    assert result.filter(pl.col("contract_date") == "202401").height > 0


def test_extend_futures_filters_slash() -> None:
    """extend_futures filters out contract_date with /."""
    df = pl.DataFrame({
        "date": ["2024-01-02"],
        "contract_date": ["202401/202403"],
        "close": [100.0],
    })
    result = extend_futures(df)
    assert result.height == 0


def test_get_continuous_contract_series(daily_df: pl.DataFrame) -> None:
    """get_continuous_contract_series picks one contract per date."""
    extended = extend_futures(daily_df)
    result = get_continuous_contract_series(extended, min_days_to_expire=0)
    assert "date" in result.columns
    assert "contract_date" in result.columns
    assert result.height <= extended.select("date").unique().height


def test_get_contract_for_date() -> None:
    """get_contract_for_date returns contract or previous day."""
    pick_map = {"2024-01-02": "202401", "2024-01-03": "202402"}
    sorted_dates = ["2024-01-02", "2024-01-03"]
    assert get_contract_for_date("2024-01-02", pick_map, sorted_dates) == "202401"
    assert get_contract_for_date("2024-01-03", pick_map, sorted_dates) == "202402"
    assert get_contract_for_date("2024-01-04", pick_map, sorted_dates) == "202402"
    assert get_contract_for_date("2024-01-01", pick_map, sorted_dates) is None
