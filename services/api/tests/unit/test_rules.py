"""Mileage priority (D14), price states (D4/D18), privacy scrubbing and polyline decoding."""

import logging
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest

from fueltrip_api.core.logging import PrivacyFilter, scrub
from fueltrip_api.providers.prices import normalise_region
from fueltrip_api.providers.routing import decode_polyline
from fueltrip_api.services import mileage, prices


def ref(category, kmpl):
    return SimpleNamespace(category=category, kmpl=Decimal(kmpl))


# ------------------------------------------------------------------ mileage priority
def test_user_mileage_has_top_priority():
    c = mileage.choose([ref("official_claimed", "40"), ref("independent_test", "35")], Decimal("33"))
    assert c.basis == "user_entered" and c.kmpl == Decimal("33")


def test_official_claimed_is_fallback():
    c = mileage.choose([ref("independent_test", "35"), ref("official_claimed", "40")], None)
    assert c.basis == "official_claimed" and c.kmpl == Decimal("40")
    assert [r.category for r in c.comparisons] == ["independent_test"]


def test_independent_test_is_never_the_base():
    c = mileage.choose([ref("independent_test", "35")], None)
    assert c.basis == "unavailable" and c.kmpl is None
    assert len(c.comparisons) == 1


def test_no_reference_means_unavailable():
    assert mileage.choose([], None).basis == "unavailable"


# ------------------------------------------------------------------ price states
def price(value, eff, fixture=False):
    return SimpleNamespace(price_inr=Decimal(value), effective_date=eff, data_source=SimpleNamespace(name="Src"),
                           source_url="https://example.invalid/price", is_test_fixture=fixture)


def test_verified_price_used_automatically():
    rp = prices.RegionalPrice("verified", price("100.00", date(2026, 12, 15)), True, False)
    ep = prices.resolve_for_estimate(rp, "auto", None)
    assert ep.state == "verified" and ep.price_inr == Decimal("100.00") and ep.is_today


def test_under_review_never_used_for_cost_automatically():
    rp = prices.RegionalPrice("under_review", price("100.00", date(2026, 12, 14)), False, True)
    ep = prices.resolve_for_estimate(rp, "auto", None)
    assert ep.state == "under_review" and ep.price_inr is None
    assert "new_price_under_review" in ep.warnings
    assert ep.is_today is False


def test_last_known_requires_explicit_choice_and_warns():
    rp = prices.RegionalPrice("under_review", price("100.00", date(2026, 12, 14)), False, True)
    ep = prices.resolve_for_estimate(rp, "last_known", None)
    assert ep.state == "last_known_by_choice" and ep.price_inr == Decimal("100.00")
    assert "last_known_price_may_be_outdated" in ep.warnings and ep.is_today is False


def test_stale_price_is_unavailable_but_offered():
    rp = prices.RegionalPrice("unavailable", price("100.00", date(2026, 12, 1)), False, True)
    ep = prices.resolve_for_estimate(rp, "auto", None)
    assert ep.state == "unavailable" and ep.price_inr is None
    assert "last_known_price_available" in ep.warnings


def test_user_entered_price_is_labelled():
    ep = prices.resolve_for_estimate(None, "user", Decimal("104.50"))
    assert ep.state == "user_entered" and ep.price_inr == Decimal("104.50")
    assert "user_provided_price" in ep.warnings


def test_nothing_known_is_unavailable():
    ep = prices.resolve_for_estimate(None, "auto", None)
    assert ep.state == "unavailable" and ep.price_inr is None


def test_user_choice_without_price_rejected():
    with pytest.raises(ValueError):
        prices.resolve_for_estimate(None, "user", None)


@pytest.mark.parametrize("raw,code", [("Tamil Nadu", "tamil-nadu"), ("Orissa", "odisha"),
                                       ("NCT of Delhi", "delhi"), ("  andhra  pradesh ", "andhra-pradesh")])
def test_region_normalisation(raw, code):
    assert normalise_region(raw) == code


# ------------------------------------------------------------------ privacy
def test_scrub_removes_coordinates_and_search_text():
    s = scrub("GET /api/v1/locations/search?q=Charminar&lat=17.3850&lon=78.4867 200")
    assert "Charminar" not in s and "17.3850" not in s and "78.4867" not in s


def test_privacy_filter_on_records(caplog):
    lg = logging.getLogger("test.privacy")
    lg.addFilter(PrivacyFilter())
    with caplog.at_level(logging.INFO):
        lg.info("route from %s to %s", "17.38501,78.48670", "18.000123,79.581234")
    assert "17.38501" not in caplog.text and "79.581234" not in caplog.text


# ------------------------------------------------------------------ routing helpers
def test_decode_polyline6():
    # Encoded with precision 6 from [(lat 38.5, lon -120.2), (40.7, -120.95), (43.252, -126.453)]
    pts = decode_polyline("_izlhA~rlgdF_{geC~ywl@_kwzCn`{nI", 6)
    assert pts[0] == pytest.approx((-120.2, 38.5))
    assert pts[-1] == pytest.approx((-126.453, 43.252))
