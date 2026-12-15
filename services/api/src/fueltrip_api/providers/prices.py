"""Fuel price source adapters (used by the ingestion pipeline).

No verified provider is approved yet (decision D16 is OPEN). The only production implementation is
`NoVerifiedPriceSource`, which returns nothing, so the app falls back to user-entered prices or shows
expenditure as unavailable. A future provider must implement `FuelPriceSource` and pass a terms review.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Protocol


@dataclass(frozen=True)
class PriceRecord:
    region_code: str
    region_name: str
    fuel_type: str
    price_inr: Decimal
    effective_date: date
    source_url: str
    retrieved_at: datetime


class FuelPriceSource(Protocol):
    code: str
    is_verified_source: bool

    def fetch(self, for_date: date) -> list[PriceRecord]: ...


class NoVerifiedPriceSource:
    code = "none"
    is_verified_source = False

    def fetch(self, for_date: date) -> list[PriceRecord]:
        return []


def normalise_region(name: str) -> str:
    """'Tamil Nadu' -> 'tamil-nadu'; also maps common spellings so lookups by state name are stable."""
    aliases = {"orissa": "odisha", "pondicherry": "puducherry", "nct of delhi": "delhi",
               "national capital territory of delhi": "delhi"}
    n = " ".join(name.strip().lower().replace("&", "and").split())
    n = aliases.get(n, n)
    return n.replace(" ", "-")
