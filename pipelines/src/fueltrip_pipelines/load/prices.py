"""Fuel price ingestion (append-only) with the ₹5/litre verification alert (D17, D18).

No verified provider is configured (D16 OPEN). This module is exercised by tests with test-only fixtures.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from fueltrip_api.models import DataImportRun, DataSource, FuelPrice, PriceAlert
from fueltrip_api.providers.prices import FuelPriceSource, PriceRecord

ALERT_THRESHOLD_INR = Decimal("5.00")


@dataclass
class PriceIngestResult:
    inserted: int = 0
    alerts: int = 0
    skipped_duplicates: int = 0


def _latest_verified(db: Session, region: str, fuel: str, fixture: bool) -> FuelPrice | None:
    return db.scalars(select(FuelPrice).where(
        FuelPrice.region_code == region, FuelPrice.fuel_type == fuel, FuelPrice.status == "verified",
        FuelPrice.review_state.in_(("none", "confirmed")), FuelPrice.is_test_fixture.is_(fixture))
        .order_by(FuelPrice.effective_date.desc(), FuelPrice.created_at.desc()).limit(1)).first()


def ingest(db: Session, source: DataSource, records: list[PriceRecord], *, verified_source: bool,
           is_test_fixture: bool = False) -> PriceIngestResult:
    res = PriceIngestResult()
    run = DataImportRun(data_source_id=source.id, pipeline="prices", status="running", records_seen=len(records))
    db.add(run)
    db.flush()
    for rec in records:
        dup = db.scalars(select(FuelPrice).where(
            FuelPrice.region_code == rec.region_code, FuelPrice.fuel_type == rec.fuel_type,
            FuelPrice.effective_date == rec.effective_date, FuelPrice.price_inr == rec.price_inr,
            FuelPrice.data_source_id == source.id)).first()
        if dup:
            res.skipped_duplicates += 1
            continue
        prev = _latest_verified(db, rec.region_code, rec.fuel_type, is_test_fixture) if verified_source else None
        alert = prev is not None and abs(rec.price_inr - prev.price_inr) > ALERT_THRESHOLD_INR
        row = FuelPrice(region_code=rec.region_code, region_name=rec.region_name, fuel_type=rec.fuel_type,
                        price_inr=rec.price_inr, effective_date=rec.effective_date, data_source_id=source.id,
                        source_url=rec.source_url, retrieved_at=rec.retrieved_at,
                        status="verified" if verified_source else "unverified",
                        review_state="under_review" if alert else "none", import_run_id=run.id,
                        is_test_fixture=is_test_fixture)
        db.add(row)
        db.flush()
        res.inserted += 1
        if alert and prev is not None:
            db.add(PriceAlert(region_code=rec.region_code, fuel_type=rec.fuel_type, previous_price_id=prev.id,
                              new_price_id=row.id, delta_inr=rec.price_inr - prev.price_inr))
            res.alerts += 1
    run.records_valid = run.records_inserted = res.inserted
    run.status, run.finished_at = "succeeded", datetime.now(UTC)
    return res


def resolve_alert(db: Session, alert_id, action: str, reviewer: str, corrected_price: Decimal | None = None,  # type: ignore[no-untyped-def]
                  notes: str | None = None) -> FuelPrice:
    """Confirm or correct an alert. Always writes a NEW verified row; earlier rows are never modified."""
    alert = db.get(PriceAlert, alert_id)
    if alert is None or alert.status != "open":
        raise ValueError("alert not found or already resolved")
    flagged = db.get(FuelPrice, alert.new_price_id)
    assert flagged is not None
    value = flagged.price_inr if action == "confirm" else corrected_price
    if action not in ("confirm", "correct") or value is None:
        raise ValueError("action must be confirm, or correct with a corrected price")
    new_row = FuelPrice(region_code=flagged.region_code, region_name=flagged.region_name, fuel_type=flagged.fuel_type,
                        price_inr=value, effective_date=flagged.effective_date, data_source_id=flagged.data_source_id,
                        source_url=flagged.source_url, retrieved_at=datetime.now(UTC), status="verified",
                        review_state="confirmed", import_run_id=flagged.import_run_id,
                        is_test_fixture=flagged.is_test_fixture)
    if action == "correct":
        # Only review_state may change on an existing row (enforced by a database trigger).
        flagged.review_state = "corrected"
    db.add(new_row)
    db.flush()
    alert.status = "confirmed" if action == "confirm" else "corrected"
    alert.resolved_price_id, alert.reviewed_by, alert.reviewed_at, alert.notes = (new_row.id, reviewer,
                                                                                  datetime.now(UTC), notes)
    return new_row


def run_source(db: Session, source_impl: FuelPriceSource, source: DataSource) -> PriceIngestResult:
    records = source_impl.fetch(datetime.now(UTC).date())
    return ingest(db, source, records, verified_source=source_impl.is_verified_source)
