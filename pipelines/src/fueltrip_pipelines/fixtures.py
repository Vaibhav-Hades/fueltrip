"""Load TEST-ONLY fixtures into a development or test database (guarded; never production)."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from fueltrip_api.providers.prices import PriceRecord, normalise_region
from fueltrip_pipelines.common import FIXTURE_DIR, PumpRecord, assert_fixture_target_allowed, ensure_source
from fueltrip_pipelines.load.prices import ingest as ingest_prices
from fueltrip_pipelines.load.pumps import import_pumps
from fueltrip_pipelines.load.vehicles import load_catalogue
from fueltrip_pipelines.transform import ValidationReport, validate

FIXTURE_SOURCE = dict(kind="fuel_pumps", licence="Test fixture", attribution="TEST FIXTURE – not real data",
                      is_test_fixture=True, notes="Generated for automated tests only.")


def load_fixtures(db: Session, *, prices: bool = True) -> dict:
    assert_fixture_target_allowed(db)
    out: dict = {}
    out["vehicles"] = load_catalogue(db, FIXTURE_DIR / "vehicles", is_test_fixture=True).__dict__
    src = ensure_source(db, "test_fixture_pumps", name="TEST FIXTURE pumps", **FIXTURE_SOURCE)
    data = json.loads((FIXTURE_DIR / "pumps.json").read_text(encoding="utf-8"))
    recs = [PumpRecord(**p) for p in data["pumps"]]
    rep = ValidationReport()
    res = import_pumps(db, src, list(validate(recs, rep)), rep, pipeline="fixtures", scope="fixtures",
                       release="fixture-1", force=True, is_test_fixture=True)
    out["pumps"] = res.__dict__
    if prices:
        pdata = json.loads((FIXTURE_DIR / "prices.json").read_text(encoding="utf-8"))
        psrc = ensure_source(db, "test_fixture_prices", name=pdata["verified_source_name"], kind="fuel_prices",
                             licence="Test fixture", attribution="TEST FIXTURE – not a real price",
                             is_test_fixture=True)
        today = datetime.now(UTC).date()
        rows = [PriceRecord(region_code=normalise_region(pdata["region"]), region_name=pdata["region"],
                            fuel_type="petrol", price_inr=Decimal(r["price_inr"]),
                            effective_date=today - timedelta(days=r["days_ago"]),
                            source_url="https://fixtures.invalid/prices", retrieved_at=datetime.now(UTC))
                for r in sorted(pdata["rows"], key=lambda r: -r["days_ago"])]
        out["prices"] = ingest_prices(db, psrc, rows, verified_source=True, is_test_fixture=True).__dict__
    return out
