"""Time range split utilities for in-sample / out-of-sample and walk-forward evaluation."""

from __future__ import annotations

from dataclasses import dataclass

import polars as pl


@dataclass
class TimeRangeSplit:
    """Train and test date ranges for a single split."""

    train_start: str  # ISO format
    train_end: str
    test_start: str
    test_end: str


def _ts_to_iso(ts: pl.Series, idx: int) -> str:
    """Convert timestamp at index to ISO string."""
    val = ts[idx]
    if val is None:
        raise ValueError(f"Timestamp at index {idx} is null")
    if hasattr(val, "isoformat"):
        return val.isoformat()
    return str(val)


def in_sample_out_of_sample(
    bars: pl.DataFrame,
    split_date: str,
) -> TimeRangeSplit:
    """
    按指定日期切分為 IS/OOS。

    Args:
        bars: OHLCV DataFrame with timestamp column
        split_date: ISO date string; train = [min, split_date), test = [split_date, max]

    Returns:
        TimeRangeSplit with train_start, train_end, test_start, test_end in ISO format
    """
    if "timestamp" not in bars.columns:
        raise ValueError("bars must have 'timestamp' column")
    if bars.is_empty():
        raise ValueError("bars cannot be empty")

    sorted_bars = bars.sort("timestamp")
    ts = sorted_bars["timestamp"]

    min_ts = _ts_to_iso(ts, 0)
    max_ts = _ts_to_iso(ts, len(ts) - 1)

    return TimeRangeSplit(
        train_start=min_ts,
        train_end=split_date,
        test_start=split_date,
        test_end=max_ts,
    )


def walk_forward_splits(
    bars: pl.DataFrame,
    train_pct: float = 0.7,
    n_splits: int = 1,
    expanding: bool = False,
) -> list[TimeRangeSplit]:
    """
    Walk-forward 切分，支援 rolling 和 expanding window。

    Args:
        bars: OHLCV DataFrame with timestamp column
        train_pct: Fraction of data for training (0 < train_pct < 1)
        n_splits: Number of splits; test periods are non-overlapping
        expanding: If True, train window expands from start; if False, train window rolls

    Returns:
        List of TimeRangeSplit, each with non-overlapping test periods
    """
    if "timestamp" not in bars.columns:
        raise ValueError("bars must have 'timestamp' column")
    if bars.is_empty():
        raise ValueError("bars cannot be empty")
    if not 0 < train_pct < 1:
        raise ValueError("train_pct must be between 0 and 1")
    if n_splits < 1:
        raise ValueError("n_splits must be >= 1")

    sorted_bars = bars.sort("timestamp")
    n = len(sorted_bars)
    ts = sorted_bars["timestamp"]

    test_size_pct = (1.0 - train_pct) / n_splits
    train_size_pct = train_pct

    result: list[TimeRangeSplit] = []

    for i in range(n_splits):
        # Test window: [train_end, next_train_end)
        test_start_pct = train_pct + i * test_size_pct
        test_end_pct = train_pct + (i + 1) * test_size_pct

        if expanding:
            train_start_idx = 0
            train_end_idx = int(n * test_start_pct)
        else:
            train_start_idx = int(n * (i * test_size_pct))
            train_end_idx = int(n * test_start_pct)

        test_start_idx = int(n * test_start_pct)
        test_end_idx = int(n * test_end_pct)

        if test_start_idx >= test_end_idx or test_end_idx > n or train_end_idx <= train_start_idx:
            continue

        result.append(
            TimeRangeSplit(
                train_start=_ts_to_iso(ts, train_start_idx),
                train_end=_ts_to_iso(ts, train_end_idx - 1),
                test_start=_ts_to_iso(ts, test_start_idx),
                test_end=_ts_to_iso(ts, test_end_idx - 1),
            )
        )

    return result
