"""Fuel pump import: stage -> anomaly check -> apply (or quarantine) -> index -> report.

Rules (D17): a record-count change of more than 15% against the previous successful run of the same source
and scope quarantines the run for manual review. Records are never deleted: listings missing from a new run
are marked is_active_in_latest = false. Field changes are written to station_history.
"""

from __future__ import annotations

import uuid
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from decimal import Decimal

from fueltrip_api.models import (
    DataImportRun,
    DataQuarantine,
    DataSource,
    FuelBrand,
    FuelPump,
    FuelPumpSourceLink,
    FuelPumpStaging,
    StationHistory,
)
from sqlalchemy import func, select, text, update
from sqlalchemy.orm import Session

from fueltrip_pipelines.common import PumpRecord
from fueltrip_pipelines.transform import (
    DEDUPE_RADIUS_M,
    ValidationReport,
    dedupe,
    load_brand_aliases,
    normalise_brand,
)

QUARANTINE_THRESHOLD_PCT = Decimal("15")
TRACKED_FIELDS = ("name", "brand_raw", "address", "source_operating_status")


@dataclass
class ImportResult:
    run_id: str
    status: str
    seen: int
    valid: int
    staged: int
    inserted: int = 0
    updated: int = 0
    linked_cross_source: int = 0
    duplicates_in_batch: int = 0
    marked_missing: int = 0
    previous_count: int | None = None
    delta_pct: float | None = None


def sync_brands(db: Session) -> dict[str, uuid.UUID]:
    out: dict[str, uuid.UUID] = {}
    for code, display, aliases in load_brand_aliases():
        b = db.scalars(select(FuelBrand).where(FuelBrand.code == code)).first()
        if b is None:
            b = FuelBrand(code=code, display_name=display, aliases=aliases)
            db.add(b)
            db.flush()
        else:
            b.display_name, b.aliases = display, aliases
        out[code] = b.id
    return out


def _previous_count(db: Session, source: DataSource, scope: str) -> int | None:
    run = db.scalars(
        select(DataImportRun).where(DataImportRun.data_source_id == source.id,
                                    DataImportRun.status.in_(("succeeded", "released")),
                                    DataImportRun.report["scope"].astext == scope)
        .order_by(DataImportRun.finished_at.desc()).limit(1)
    ).first()
    return run.records_valid if run else None


def stage(db: Session, source: DataSource, records: list[PumpRecord], report: ValidationReport, *, pipeline: str,
          scope: str, release: str | None, checksum: str | None) -> tuple[DataImportRun, int, int]:
    aliases = load_brand_aliases()
    for r in records:
        r.brand_code = normalise_brand(r.brand_raw, aliases) or normalise_brand(r.name, aliases)
    kept, dups = dedupe(records)
    run = DataImportRun(data_source_id=source.id, pipeline=pipeline, source_release=release, source_checksum=checksum,
                        status="running", records_seen=report.seen, records_valid=len(kept),
                        records_duplicates=len(dups),
                        report={"scope": scope, "validation": asdict(report), "duplicates_in_batch": len(dups)})
    db.add(run)
    db.flush()
    db.bulk_insert_mappings(FuelPumpStaging, [  # type: ignore[arg-type]
        dict(import_run_id=run.id, source_record_id=r.source_record_id, name=r.name, brand_raw=r.brand_raw,
             brand_code=r.brand_code, address=r.address, lat=round(r.lat, 6), lon=round(r.lon, 6),
             source_operating_status=r.source_operating_status,
             raw={**r.raw, "contains_odbl_data": r.contains_odbl_data}) for r in kept
    ])
    return run, len(kept), len(dups)


def import_pumps(db: Session, source: DataSource, records: list[PumpRecord], report: ValidationReport, *,
                 pipeline: str, scope: str, release: str | None = None, checksum: str | None = None,
                 force: bool = False, is_test_fixture: bool = False) -> ImportResult:
    sync_brands(db)
    run, staged, ndup = stage(db, source, records, report, pipeline=pipeline, scope=scope, release=release,
                              checksum=checksum)
    prev = _previous_count(db, source, scope)
    result = ImportResult(str(run.id), "running", report.seen, report.valid, staged, duplicates_in_batch=ndup,
                          previous_count=prev)
    if prev:
        delta = (Decimal(staged) - Decimal(prev)) / Decimal(prev) * 100
        result.delta_pct = float(round(delta, 2))
        if abs(delta) > QUARANTINE_THRESHOLD_PCT and not force:
            db.add(DataQuarantine(import_run_id=run.id, reason="record_count_change", previous_count=prev,
                                  staged_count=staged, delta_pct=round(delta, 2)))
            run.status, run.finished_at = "quarantined", datetime.now(UTC)
            result.status = "quarantined"
            return result
    apply_run(db, run, is_test_fixture=is_test_fixture, result=result)
    run.status = "succeeded"
    result.status = "succeeded"
    return result


def apply_run(db: Session, run: DataImportRun, *, is_test_fixture: bool = False,
              result: ImportResult | None = None) -> ImportResult:
    """Apply staged rows of a run to fuel_pumps (used directly, or when a quarantine is released)."""
    source = db.get(DataSource, run.data_source_id)
    assert source is not None
    brand_ids = {b.code: b.id for b in db.scalars(select(FuelBrand))}
    result = result or ImportResult(str(run.id), run.status, run.records_seen, run.records_valid, run.records_valid)
    now = datetime.now(UTC)
    existing = {p.source_record_id: p for p in db.scalars(select(FuelPump).where(FuelPump.data_source_id == source.id))}
    seen_ids: set[str] = set()
    staged = db.scalars(select(FuelPumpStaging).where(FuelPumpStaging.import_run_id == run.id)).all()
    for s in staged:
        seen_ids.add(s.source_record_id)
        brand_id = brand_ids.get(s.brand_code) if s.brand_code else None
        odbl = bool((s.raw or {}).get("contains_odbl_data"))
        point = f"SRID=4326;POINT({float(s.lon)} {float(s.lat)})"
        pump = existing.get(s.source_record_id)
        if pump is not None:
            changed = False
            for f in TRACKED_FIELDS:
                old, new = getattr(pump, f), getattr(s, f)
                if old != new:
                    db.add(StationHistory(fuel_pump_id=pump.id, import_run_id=run.id, field=f,
                                          old_value=old, new_value=new))
                    setattr(pump, f, new)
                    changed = True
            if not pump.is_active_in_latest:
                db.add(StationHistory(fuel_pump_id=pump.id, import_run_id=run.id, field="is_active_in_latest",
                                      old_value="false", new_value="true"))
                pump.is_active_in_latest = True
                changed = True
            pump.fuel_brand_id = brand_id
            pump.location = point
            pump.last_seen_at, pump.last_import_run_id = now, run.id
            result.updated += int(changed)
            continue
        # Cross-source de-duplication: an existing listing from ANOTHER source within the radius is the same
        # station; link this record to it (provenance kept) instead of creating a second marker.
        match = db.execute(text("""
            SELECT p.id, ST_Distance(p.location, ST_GeogFromText(:pt)) AS d, b.code AS brand_code
            FROM fuel_pumps p LEFT JOIN fuel_brands b ON b.id = p.fuel_brand_id
            WHERE p.data_source_id <> :src AND p.is_test_fixture = :fx
              AND ST_DWithin(p.location, ST_GeogFromText(:pt), :r)
            ORDER BY d LIMIT 5"""), {"pt": point, "src": source.id, "r": DEDUPE_RADIUS_M, "fx": is_test_fixture}).all()
        linked = False
        for pid, dist, bcode in match:
            if s.brand_code is None or bcode is None or bcode == s.brand_code:
                if db.scalars(select(FuelPumpSourceLink).where(FuelPumpSourceLink.data_source_id == source.id,
                              FuelPumpSourceLink.source_record_id == s.source_record_id)).first() is None:
                    db.add(FuelPumpSourceLink(fuel_pump_id=pid, data_source_id=source.id,
                                              source_record_id=s.source_record_id, import_run_id=run.id,
                                              match_distance_m=round(Decimal(str(dist)), 1)))
                linked = True
                break
        if linked:
            result.linked_cross_source += 1
            continue
        pump = FuelPump(name=s.name, fuel_brand_id=brand_id, brand_raw=s.brand_raw, location=point, address=s.address,
                        data_source_id=source.id, source_record_id=s.source_record_id,
                        source_operating_status=s.source_operating_status, last_seen_at=now,
                        last_import_run_id=run.id, contains_odbl_data=odbl, is_test_fixture=is_test_fixture)
        db.add(pump)
        db.flush()
        db.add(FuelPumpSourceLink(fuel_pump_id=pump.id, data_source_id=source.id,
                                  source_record_id=s.source_record_id, import_run_id=run.id, match_distance_m=0))
        result.inserted += 1
    # Never delete: mark listings of this source that were not in this run as inactive.
    missing = [p for rid, p in existing.items() if rid not in seen_ids and p.is_active_in_latest]
    for p in missing:
        db.add(StationHistory(fuel_pump_id=p.id, import_run_id=run.id, field="is_active_in_latest",
                              old_value="true", new_value="false"))
    if missing:
        db.execute(update(FuelPump).where(FuelPump.id.in_([p.id for p in missing])).values(is_active_in_latest=False))
    result.marked_missing = len(missing)
    run.records_inserted, run.records_updated = result.inserted, result.updated
    run.records_marked_missing = result.marked_missing
    run.report = {**(run.report or {}), "linked_cross_source": result.linked_cross_source}
    run.finished_at = datetime.now(UTC)
    db.execute(text("ANALYZE fuel_pumps"))
    return result


def resolve_quarantine(db: Session, quarantine_id: str, action: str, reviewer: str, notes: str | None = None) -> str:
    q = db.get(DataQuarantine, uuid.UUID(quarantine_id))
    if q is None or q.status != "pending":
        raise ValueError("quarantine not found or already resolved")
    run = db.get(DataImportRun, q.import_run_id)
    assert run is not None
    q.reviewed_by, q.reviewed_at, q.notes = reviewer, datetime.now(UTC), notes
    if action == "release":
        apply_run(db, run, is_test_fixture=bool(run.data_source.is_test_fixture))
        q.status, run.status = "released", "released"
    elif action == "reject":
        q.status, run.status = "rejected", "rejected"  # staged rows are kept for audit, never deleted
    else:
        raise ValueError("action must be release or reject")
    return q.status


def pump_counts(db: Session) -> dict[str, int]:
    rows = db.execute(select(DataSource.code, func.count(FuelPump.id))
                      .join(FuelPump, FuelPump.data_source_id == DataSource.id)
                      .where(FuelPump.is_active_in_latest).group_by(DataSource.code)).all()
    return {code: n for code, n in rows}
