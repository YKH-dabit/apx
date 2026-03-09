"""Continuous contract: extend_futures, get_continuous_contract_series, get_contract_for_date."""

from __future__ import annotations

from datetime import datetime

import polars as pl


def _third_wednesday(year: int, month: int) -> datetime:
    """Third Wednesday of the given month (TAIFEX TX futures expiry)."""
    first = datetime(year, month, 1)
    first_wed = 1 + (2 - first.weekday()) % 7
    return datetime(year, month, first_wed + 14)


def _contract_expiry_date(contract_date: str) -> str:
    """Parse YYYYMM to expiry date (3rd Wednesday)."""
    y, m = int(contract_date[:4]), int(contract_date[4:6])
    return _third_wednesday(y, m).strftime("%Y-%m-%d")


def extend_futures(df: pl.DataFrame) -> pl.DataFrame:
    """
    Add expiry_date and days_to_expire, inserted after contract_date.

    Filters out contract_date with slash format (e.g. "201801/201803").
    Requires contract_date and date columns.
    """
    if "contract_date" not in df.columns:
        return df

    df = df.filter((~pl.col("contract_date").str.contains("/")) & 
    (~pl.col("contract_date").str.contains("W")))
    if df.is_empty():
        return df

    unique_contracts = df.select("contract_date").unique()["contract_date"].to_list()
    expiry_dates = pl.DataFrame({
        "contract_date": unique_contracts,
        "expiry_date": [_contract_expiry_date(c) for c in unique_contracts],
    })
    extended = df.join(expiry_dates, on="contract_date").with_columns(
        (
            pl.col("expiry_date").str.to_date() - pl.col("date").str.to_date()
        ).dt.total_days().alias("days_to_expire")
    )
    cols = extended.columns
    contract_idx = cols.index("contract_date")
    before = cols[: contract_idx + 1]
    after = cols[contract_idx + 1 :]
    extra = ["expiry_date", "days_to_expire"]
    after = [c for c in after if c not in extra]
    new_order = before + extra + after
    return extended.select(new_order)


def get_continuous_contract_series(
    df: pl.DataFrame,
    min_days_to_expire: int,
    *,
    date_col: str = "date",
    contract_date_col: str = "contract_date",
    days_to_expire_col: str = "days_to_expire",
    value_col: str = "close",
    trading_session: str | None = "position",
) -> pl.DataFrame:
    """
    Extract continuous contract series: for each date, pick the contract
    with minimum days_to_expire that is >= min_days_to_expire.
    """
    out = df
    if trading_session is not None and "trading_session" in df.columns:
        out = out.filter(pl.col("trading_session") == trading_session)
    out = out.filter(pl.col(days_to_expire_col) >= min_days_to_expire)
    return (
        out.sort(date_col, days_to_expire_col)
        .group_by(date_col)
        .first()
        .select(date_col, contract_date_col, value_col, days_to_expire_col)
        .sort(date_col)
    )


def get_contract_for_date(
    dt: str,
    pick_contracte_date_map: dict[str, str],
    sorted_dates: list[str] | None = None,
) -> str | None:
    """
    Return contract for dt, or nearest previous day (e.g. Saturday/holiday -> Friday).
    """
    if dt in pick_contracte_date_map:
        return pick_contracte_date_map[dt]
    if sorted_dates is None:
        sorted_dates = sorted(pick_contracte_date_map.keys())
    for i in range(len(sorted_dates) - 1, -1, -1):
        if sorted_dates[i] <= dt:
            return pick_contracte_date_map[sorted_dates[i]]
    return None
