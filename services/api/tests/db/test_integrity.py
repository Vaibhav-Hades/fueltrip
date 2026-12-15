"""Database integrity: append-only prices, no pump deletes, quarantine, cross-source de-duplication."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

import pytest
from fueltrip_api.models import DataImportRun, DataQuarantine, FuelPrice, FuelPump, FuelPumpSourceLink
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError, IntegrityError


def test_price_values_cannot_be_updated(db):
    p = db.scalars(select(FuelPrice).limit(1)).first()
    with pytest.raises(DBAPIError, match="append-only"):
        db.execute(text("UPDATE fuel_prices SET price_inr = price_inr + 1 WHERE id = :i"), {"i": p.id})
        db.flush()


def test_prices_cannot_be_deleted(db):
    with pytest.raises(DBAPIError, match="append-only"):
        db.execute(text("DELETE FROM fuel_prices"))


def test_pumps_cannot_be_deleted(db):
    with pytest.raises(DBAPIError, match="never deleted"):
        db.execute(text("DELETE FROM fuel_pumps"))


def test_mileage_requires_reviewer_when_approved(db):
    vid = db.execute(text("SELECT id FROM vehicle_variants LIMIT 1")).scalar()
    with pytest.raises(IntegrityError):
        db.execute(text("""INSERT INTO mileage_references (id, variant_id, kmpl, category, source_url,
            source_organization, source_type, review_status, is_test_fixture, created_at)
            VALUES (gen_random_uuid(), :v, 40, 'official_claimed', 'https://x.invalid/abc', 'X', 'test', 'approved',
            true, now())"""), {"v": vid})


def test_mileage_rejects_invalid_category(db):
    vid = db.execute(text("SELECT id FROM vehicle_variants LIMIT 1")).scalar()
    with pytest.raises(IntegrityError):
        db.execute(text("""INSERT INTO mileage_references (id, variant_id, kmpl, category, source_url,
            source_organization, source_type, review_status, is_test_fixture, created_at)
            VALUES (gen_random_uuid(), :v, 40, 'guess', 'https://x.invalid/abc', 'X', 'test', 'pending',
            true, now())"""),
                   {"v": vid})


def _records(n, lat0=17.30, prefix="q"):
    from fueltrip_pipelines.common import PumpRecord

    return [PumpRecord(source_record_id=f"{prefix}{i}", lat=lat0 + i * 0.01, lon=78.30, name=f"TEST FIXTURE Q{i}")
            for i in range(n)]


def _import(db, source, recs, force=False):
    from fueltrip_pipelines.load.pumps import import_pumps
    from fueltrip_pipelines.transform import ValidationReport, validate

    rep = ValidationReport()
    return import_pumps(db, source, list(validate(recs, rep)), rep, pipeline="test", scope="q-scope", force=force,
                        is_test_fixture=True)


def test_count_change_over_15_percent_is_quarantined_then_released(db):
    from fueltrip_pipelines.common import ensure_source
    from fueltrip_pipelines.load.pumps import resolve_quarantine

    src = ensure_source(db, "test_fixture_quarantine", name="TEST FIXTURE quarantine", kind="fuel_pumps",
                        is_test_fixture=True)
    first = _import(db, src, _records(10), force=True)
    assert first.status == "succeeded" and first.inserted == 10
    second = _import(db, src, _records(5))
    assert second.status == "quarantined" and second.delta_pct == -50.0
    active = db.scalar(select(func.count()).select_from(FuelPump).where(FuelPump.data_source_id == src.id,
                                                                       FuelPump.is_active_in_latest))
    assert active == 10  # live data untouched while quarantined
    q = db.scalars(select(DataQuarantine).where(DataQuarantine.import_run_id == second.run_id)).one()
    assert q.status == "pending" and q.previous_count == 10 and q.staged_count == 5
    resolve_quarantine(db, str(q.id), "release", reviewer="test-suite")
    total = db.scalar(select(func.count()).select_from(FuelPump).where(FuelPump.data_source_id == src.id))
    active = db.scalar(select(func.count()).select_from(FuelPump).where(FuelPump.data_source_id == src.id,
                                                                       FuelPump.is_active_in_latest))
    assert total == 10 and active == 5  # nothing deleted; missing listings only marked inactive
    assert db.get(DataImportRun, q.import_run_id).status == "released"


def test_small_change_is_applied(db):
    from fueltrip_pipelines.common import ensure_source

    src = ensure_source(db, "test_fixture_small", name="TEST FIXTURE small", kind="fuel_pumps", is_test_fixture=True)
    _import(db, src, _records(20, lat0=16.0, prefix="s"), force=True)
    res = _import(db, src, _records(21, lat0=16.0, prefix="s"))
    assert res.status == "succeeded" and res.inserted == 1


def test_cross_source_duplicate_is_linked_not_duplicated(db):
    from fueltrip_pipelines.common import PumpRecord, ensure_source

    a = db.scalars(select(FuelPump).where(FuelPump.name == "TEST FIXTURE Pump A")).one()
    lat = float(db.execute(text("SELECT ST_Y(location::geometry) FROM fuel_pumps WHERE id=:i"), {"i": a.id}).scalar())
    lon = float(db.execute(text("SELECT ST_X(location::geometry) FROM fuel_pumps WHERE id=:i"), {"i": a.id}).scalar())
    src = ensure_source(db, "test_fixture_second", name="TEST FIXTURE second source", kind="fuel_pumps",
                        is_test_fixture=True)
    res = _import(db, src, [PumpRecord("dup-1", lat + 0.0003, lon, "Indian Oil", "IOCL")], force=True)
    assert res.inserted == 0 and res.linked_cross_source == 1
    link = db.scalars(select(FuelPumpSourceLink).where(FuelPumpSourceLink.source_record_id == "dup-1")).one()
    assert link.fuel_pump_id == a.id and Decimal(link.match_distance_m) < 80


def test_price_alert_resolution_writes_new_row(db):
    from fueltrip_api.models import PriceAlert
    from fueltrip_api.providers.prices import PriceRecord
    from fueltrip_pipelines.common import ensure_source
    from fueltrip_pipelines.load.prices import ingest, resolve_alert

    src = ensure_source(db, "test_fixture_prices")
    today = datetime.now(UTC).date()
    mk = lambda p: PriceRecord("assam", "Assam", "petrol", Decimal(p), today, "https://fixtures.invalid/a",  # noqa: E731
                               datetime.now(UTC))
    ingest(db, src, [PriceRecord("assam", "Assam", "petrol", Decimal("95.00"), today.replace(day=1),
                                 "https://fixtures.invalid/a", datetime.now(UTC))], verified_source=True,
           is_test_fixture=True)
    ingest(db, src, [mk("102.00")], verified_source=True, is_test_fixture=True)
    alert = db.scalars(select(PriceAlert).where(PriceAlert.region_code == "assam")).one()
    before = db.scalar(select(func.count()).select_from(FuelPrice).where(FuelPrice.region_code == "assam"))
    new = resolve_alert(db, alert.id, "correct", "test-suite", Decimal("101.50"))
    after = db.scalar(select(func.count()).select_from(FuelPrice).where(FuelPrice.region_code == "assam"))
    assert after == before + 1 and new.price_inr == Decimal("101.50") and alert.status == "corrected"
    flagged = db.get(FuelPrice, alert.new_price_id)
    assert flagged.price_inr == Decimal("102.00") and flagged.review_state == "corrected"  # history preserved
