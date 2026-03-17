"""Base OHLCV schema and validation."""

from __future__ import annotations

import polars as pl

BASE_COLUMNS = ("timestamp", "open", "high", "low", "close", "volume")


class SchemaValidationError(Exception):
    """Raised when schema validation fails."""

    pass


def validate_schema(
    df: pl.DataFrame,
    required_columns: tuple[str, ...] = BASE_COLUMNS,
    check_monotonic: bool = True,
    check_ohlc_consistency: bool = True,
    check_no_nulls: bool = True,
) -> None:
    """
    Validate DataFrame against base OHLCV schema.
    Raises SchemaValidationError with details on failure.
    """
    errors: list[str] = []

    for col in required_columns:
        if col not in df.columns:
            errors.append(f"Missing required column: {col}")
    if errors:
        raise SchemaValidationError("; ".join(errors))

    ts_col = "timestamp"

    if check_monotonic:
        ts = df[ts_col]
        diff = ts.diff()
        dup_mask = (diff.dt.total_microseconds() == 0) & diff.is_not_null()
        if dup_mask.any():
            dup_idx = dup_mask.arg_true()
            errors.append(f"Duplicate timestamps at rows: {dup_idx.head(5).to_list()}")
        if not ts.is_sorted():
            dec_mask = ts.diff() < 0
            if dec_mask.any():
                dec_idx = dec_mask.arg_true()
                errors.append(f"Non-monotonic timestamps at rows: {dec_idx.head(5).to_list()}")
        if errors:
            raise SchemaValidationError("; ".join(errors))

    if check_ohlc_consistency:
        o, h, lo, c = df["open"], df["high"], df["low"], df["close"]
        bad_low = (lo > o) | (lo > c)
        bad_high = (h < o) | (h < c)
        if bad_low.any() or bad_high.any():
            bad_rows = (bad_low | bad_high).arg_true()
            errors.append(
                f"OHLC inconsistency (low > open/close or high < open/close) at rows: {bad_rows.head(10).to_list()}"
            )
        if bad_low.any() or bad_high.any():
            raise SchemaValidationError("; ".join(errors))

    if check_no_nulls:
        for col in required_columns:
            null_count = df[col].null_count()
            if null_count > 0:
                errors.append(f"Column {col} has {null_count} nulls")
        if errors:
            raise SchemaValidationError("; ".join(errors))

    if "volume" in df.columns:
        neg_vol = df["volume"] < 0
        if neg_vol.any():
            raise SchemaValidationError(
                f"Negative volume at rows: {neg_vol.arg_true().head(10).to_list()}"
            )
