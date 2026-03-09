"""AssetClass enum and session/partition/schema definitions."""

from __future__ import annotations

import re
from enum import Enum
from typing import Any


class AssetClass(str, Enum):
    """Asset class enum. Add new types only after defining session, partition, schema."""

    FUTURES = "futures"
    EQUITY = "equity"
    CRYPTO = "crypto"


# Session defaults: (start_time, end_time, tz) or None for 24/7
ASSET_SESSION: dict[AssetClass, dict[str, str] | None] = {
    AssetClass.FUTURES: {"start": "09:30", "end": "16:00", "tz": "US/Eastern"},
    AssetClass.EQUITY: {"start": "09:30", "end": "16:00", "tz": "US/Eastern"},
    AssetClass.CRYPTO: None,  # 24/7
}

# Time partition granularity: "year" or "year/month"
ASSET_TIME_PARTITION: dict[AssetClass, str] = {
    AssetClass.FUTURES: "year",
    AssetClass.EQUITY: "year",
    AssetClass.CRYPTO: "year/month",
}

# Symbol validation regex per asset class
# No /, =, space (hive partition path conflict)
ASSET_SYMBOL_PATTERN: dict[AssetClass, re.Pattern[str]] = {
    AssetClass.FUTURES: re.compile(r"^[A-Z]{2,4}$"),
    AssetClass.EQUITY: re.compile(r"^[A-Za-z0-9]+(\.[A-Za-z]+)?$"),
    AssetClass.CRYPTO: re.compile(r"^[A-Z]+-[A-Z]+$"),
}


def get_session(asset_class: AssetClass | str) -> dict[str, str] | None:
    """Return session config for asset class."""
    ac = AssetClass(asset_class) if isinstance(asset_class, str) else asset_class
    return ASSET_SESSION.get(ac)


def get_time_partition(asset_class: AssetClass | str) -> str:
    """Return time partition granularity: 'year' or 'year/month'."""
    ac = AssetClass(asset_class) if isinstance(asset_class, str) else asset_class
    return ASSET_TIME_PARTITION.get(ac, "year")


def validate_symbol(symbol: str, asset_class: AssetClass | str) -> None:
    """Validate symbol naming. Raises ValueError if invalid."""
    if "/" in symbol or "=" in symbol or " " in symbol:
        raise ValueError(f"Symbol must not contain /, =, or space: {symbol!r}")
    ac = AssetClass(asset_class) if isinstance(asset_class, str) else asset_class
    pattern = ASSET_SYMBOL_PATTERN.get(ac)
    if pattern and not pattern.match(symbol):
        raise ValueError(
            f"Symbol {symbol!r} does not match {ac.value} pattern: {pattern.pattern}"
        )


def is_valid_asset_class(value: str) -> bool:
    """Check if string is a valid AssetClass enum value."""
    try:
        AssetClass(value)
        return True
    except ValueError:
        return False
