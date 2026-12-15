"""Fuel price state machine (decisions D4, D16, D18).

Regional state (what the database knows):
  verified      latest verified price is within the staleness window and no alert is open
  under_review  an open price alert exists: the previous verified price is shown with its date, never as current
  unavailable   no verified price, or the last one is stale (it may still be offered as an explicit choice)

Estimate state (after the user's choice):
  verified | under_review | user_entered | last_known_by_choice | unavailable
Cost is only calculated for verified, user_entered and last_known_by_choice.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from fueltrip_api.models import FuelPrice, PriceAlert


@dataclass
class RegionalPrice:
    state: str  # verified | under_review | unavailable
    price: FuelPrice | None  # verified price shown (current or last known)
    is_today: bool
    last_known_offered: bool
    open_alert: PriceAlert | None = None


@dataclass
class EstimatePrice:
    state: str
    price_inr: Decimal | None
    effective_date: date | None
    source_name: str | None
    source_url: str | None
    is_today: bool
    is_test_fixture: bool
    warnings: list[str] = field(default_factory=list)


def today_ist(tz: str = "Asia/Kolkata") -> date:
    return datetime.now(ZoneInfo(tz)).date()


def regional_price(db: Session, region_code: str, fuel_type: str, staleness_days: int, allow_fixtures: bool,
                   today: date | None = None) -> RegionalPrice:
    today = today or today_ist()
    q = select(FuelPrice).where(
        FuelPrice.region_code == region_code, FuelPrice.fuel_type == fuel_type, FuelPrice.status == "verified",
        FuelPrice.review_state.in_(("none", "confirmed")),
    )
    if not allow_fixtures:
        q = q.where(FuelPrice.is_test_fixture.is_(False))
    latest = db.scalars(q.order_by(FuelPrice.effective_date.desc(), FuelPrice.created_at.desc()).limit(1)).first()
    alert_q = select(PriceAlert).where(PriceAlert.region_code == region_code, PriceAlert.fuel_type == fuel_type,
                                       PriceAlert.status == "open")
    alert = db.scalars(alert_q.order_by(PriceAlert.raised_at.desc()).limit(1)).first()
    if latest is None:
        return RegionalPrice("unavailable", None, False, False, alert)
    if alert is not None:
        return RegionalPrice("under_review", latest, False, True, alert)
    if (today - latest.effective_date) > timedelta(days=staleness_days):
        return RegionalPrice("unavailable", latest, False, True)
    return RegionalPrice("verified", latest, latest.effective_date == today, False)


def resolve_for_estimate(regional: RegionalPrice | None, choice: str, user_price: Decimal | None) -> EstimatePrice:
    """choice: 'auto' (use a verified price if there is one), 'last_known' or 'user'."""
    if choice == "user":
        if user_price is None:
            raise ValueError("user price required")
        return EstimatePrice("user_entered", user_price, None, None, None, False, False, ["user_provided_price"])

    p = regional.price if regional else None
    if choice == "last_known" and p is not None and regional and regional.state in ("under_review", "unavailable",
                                                                                      "verified"):
        warnings = ["last_known_price_may_be_outdated"]
        if regional.state == "under_review":
            warnings.append("new_price_under_review")
        return EstimatePrice("last_known_by_choice", p.price_inr, p.effective_date, p.data_source.name, p.source_url,
                             False, p.is_test_fixture, warnings)

    if regional and regional.state == "verified" and p is not None:
        return EstimatePrice("verified", p.price_inr, p.effective_date, p.data_source.name, p.source_url,
                             regional.is_today, p.is_test_fixture, [])
    if regional and regional.state == "under_review" and p is not None:
        # Previous verified value is displayed but NOT used for cost unless the user chooses it.
        return EstimatePrice("under_review", None, p.effective_date, p.data_source.name, p.source_url, False,
                             p.is_test_fixture, ["new_price_under_review"])
    warnings = ["last_known_price_available"] if (regional and regional.last_known_offered) else []
    return EstimatePrice("unavailable", None, None, None, None, False, False, warnings)
