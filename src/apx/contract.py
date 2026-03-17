"""Contract specification for notional PnL calculation."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ContractSpec:
    """
    Contract specification for notional value calculation.

    Attributes:
        point_value: Points per contract (multiplier), default 1.0
        tick_size: Minimum price increment, default 0.01
        currency: Quote currency, default "USD"
        margin_rate: Margin ratio, default 1.0 (no leverage)
        exchange: Exchange identifier, default ""
        extra: Custom attributes
    """

    point_value: float = 1.0
    tick_size: float = 0.01
    currency: str = "USD"
    margin_rate: float = 1.0
    exchange: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, d: dict) -> ContractSpec:
        """Create ContractSpec from dict."""
        return cls(
            point_value=d.get("point_value", 1.0),
            tick_size=d.get("tick_size", 0.01),
            currency=d.get("currency", "USD"),
            margin_rate=d.get("margin_rate", 1.0),
            exchange=d.get("exchange", ""),
            extra={
                k: v
                for k, v in d.items()
                if k not in ("point_value", "tick_size", "currency", "margin_rate", "exchange")
            },
        )

    def to_dict(self) -> dict:
        """Convert to dict."""
        return {
            "point_value": self.point_value,
            "tick_size": self.tick_size,
            "currency": self.currency,
            "margin_rate": self.margin_rate,
            "exchange": self.exchange,
            **self.extra,
        }


DEFAULT_CONTRACT_SPEC = ContractSpec()

TAIFEX_TX = ContractSpec(point_value=200.0, tick_size=1.0, currency="TWD", exchange="TAIFEX")
TAIFEX_MTX = ContractSpec(point_value=50.0, tick_size=1.0, currency="TWD", exchange="TAIFEX")
CME_ES = ContractSpec(point_value=50.0, tick_size=0.25, currency="USD", exchange="CME")
CME_NQ = ContractSpec(point_value=20.0, tick_size=0.25, currency="USD", exchange="CME")
