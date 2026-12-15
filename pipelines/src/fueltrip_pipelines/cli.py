"""fueltrip-pipelines: repeatable, auditable data imports.

  fueltrip-pipelines download-osm --region southern-zone
  fueltrip-pipelines ingest-osm --pbf infra/volumes/osm/southern-zone-latest.osm.pbf --scope southern-zone
  fueltrip-pipelines ingest-overture --scope india [--release 2026-11-18.0] [--bbox lon1,lat1,lon2,lat2]
  fueltrip-pipelines quarantine list | release <id> --reviewer NAME | reject <id> --reviewer NAME
  fueltrip-pipelines validate-vehicles [--dir data/vehicles]
  fueltrip-pipelines load-vehicles [--dir data/vehicles]
  fueltrip-pipelines ingest-prices            (no verified source configured: D16 OPEN)
  fueltrip-pipelines price-alert resolve <id> --action confirm|correct [--price 101.20] --reviewer NAME
  fueltrip-pipelines seed-fixtures            (TEST-ONLY; dev/test databases only)
  fueltrip-pipelines report
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import uuid
from decimal import Decimal
from pathlib import Path

import httpx
from fueltrip_api.models import (
    DataImportRun,
    DataQuarantine,
    FuelPump,
    MileageReference,
    PriceAlert,
    VehicleModel,
)
from fueltrip_api.providers.prices import NoVerifiedPriceSource
from sqlalchemy import func, select

from fueltrip_pipelines.common import DATA_DIR, REPO_ROOT, ensure_source, session, sha256_file


def _print(obj: object) -> None:
    print(json.dumps(obj, indent=2, default=str))


def cmd_download_osm(a: argparse.Namespace) -> None:
    name = "india" if a.region == "india" else f"india/{a.region}"
    url = f"https://download.geofabrik.de/asia/{name}-latest.osm.pbf"
    out = REPO_ROOT / "infra" / "volumes" / "osm" / f"{a.region}-latest.osm.pbf"
    out.parent.mkdir(parents=True, exist_ok=True)
    headers = {"User-Agent": "FuelTrip-pipelines/0.1"}
    with httpx.stream("GET", url, headers=headers, follow_redirects=True,
                      timeout=httpx.Timeout(60.0, read=600.0)) as r:
        r.raise_for_status()
        with out.open("wb") as f:
            for chunk in r.iter_bytes(1 << 20):
                f.write(chunk)
    md5 = httpx.get(url + ".md5", headers=headers, follow_redirects=True, timeout=60).text.split()[0]
    _print({"file": str(out), "bytes": out.stat().st_size, "md5_published": md5})


def _ingest(records_iter, source_code: str, pipeline: str, scope: str, release: str | None, checksum: str | None,
            force: bool, bbox=None, filter_non_fuel: bool = False) -> None:  # type: ignore[no-untyped-def]
    from fueltrip_pipelines.load.pumps import import_pumps
    from fueltrip_pipelines.transform import INDIA_BBOX, ValidationReport, validate

    t0 = time.time()
    rep = ValidationReport()
    records = list(validate(records_iter, rep, bbox or INDIA_BBOX, filter_non_fuel=filter_non_fuel))
    with session() as db:
        src = ensure_source(db, source_code)
        res = import_pumps(db, src, records, rep, pipeline=pipeline, scope=scope, release=release, checksum=checksum,
                           force=force)
        db.commit()
    _print({**res.__dict__, "seconds": round(time.time() - t0, 1)})
    if res.status == "quarantined":
        print("Import quarantined for manual review: fueltrip-pipelines quarantine list", file=sys.stderr)


def cmd_ingest_osm(a: argparse.Namespace) -> None:
    from fueltrip_pipelines.sources.osm_geofabrik import read_fuel_stations

    pbf = Path(a.pbf)
    checksum = sha256_file(pbf)
    release = a.release or time.strftime("%Y-%m-%d", time.gmtime(pbf.stat().st_mtime))
    _ingest(read_fuel_stations(pbf), "osm_geofabrik", "osm_geofabrik", a.scope, release, checksum, a.force)


def cmd_ingest_overture(a: argparse.Namespace) -> None:
    from fueltrip_pipelines.sources.overture import INDIA_BBOX, latest_release, read_gas_stations

    release = a.release or latest_release()
    bbox = tuple(float(x) for x in a.bbox.split(",")) if a.bbox else INDIA_BBOX
    _ingest(read_gas_stations(release, bbox), "overture_places", "overture", a.scope, release, None, a.force, bbox,
            filter_non_fuel=True)


def cmd_quarantine(a: argparse.Namespace) -> None:
    from fueltrip_pipelines.load.pumps import resolve_quarantine

    with session() as db:
        if a.action == "list":
            rows = db.scalars(select(DataQuarantine).order_by(DataQuarantine.raised_at.desc())).all()
            _print([{"id": q.id, "status": q.status, "reason": q.reason, "previous": q.previous_count,
                     "staged": q.staged_count, "delta_pct": q.delta_pct, "run": q.import_run_id} for q in rows])
            return
        if not a.reviewer:
            sys.exit("--reviewer is required")
        status = resolve_quarantine(db, a.id, a.action, a.reviewer, a.notes)
        db.commit()
        _print({"id": a.id, "status": status})


def cmd_validate_vehicles(a: argparse.Namespace) -> None:
    from fueltrip_pipelines.load.vehicles import validate_dir

    errs = validate_dir(Path(a.dir))
    _print({"errors": errs, "ok": not errs})
    if errs:
        sys.exit(1)


def cmd_load_vehicles(a: argparse.Namespace) -> None:
    from fueltrip_pipelines.load.vehicles import load_catalogue

    with session() as db:
        rep = load_catalogue(db, Path(a.dir))
        if rep.errors:
            db.rollback()
            _print({"errors": rep.errors})
            sys.exit(1)
        db.commit()
    _print(rep.__dict__)


def cmd_ingest_prices(_: argparse.Namespace) -> None:
    src_impl = NoVerifiedPriceSource()
    records = src_impl.fetch(time.gmtime() and __import__("datetime").date.today())
    _print({"source": src_impl.code, "verified_source": src_impl.is_verified_source, "records": len(records),
            "note": "No verified petrol price source is approved (decision D16 OPEN). Nothing was loaded."})


def cmd_price_alert(a: argparse.Namespace) -> None:
    from fueltrip_pipelines.load.prices import resolve_alert

    with session() as db:
        if a.action == "list":
            _print([{"id": x.id, "region": x.region_code, "delta": x.delta_inr, "status": x.status}
                    for x in db.scalars(select(PriceAlert).order_by(PriceAlert.raised_at.desc()))])
            return
        row = resolve_alert(db, uuid.UUID(a.id), a.resolution, a.reviewer,
                            Decimal(a.price) if a.price else None, a.notes)
        db.commit()
        _print({"new_price_id": row.id, "price_inr": row.price_inr})


def cmd_seed_fixtures(a: argparse.Namespace) -> None:
    from fueltrip_pipelines.fixtures import load_fixtures

    with session() as db:
        out = load_fixtures(db, prices=not a.no_prices)
        db.commit()
    _print(out)


def cmd_report(_: argparse.Namespace) -> None:
    with session() as db:
        runs = db.scalars(select(DataImportRun).order_by(DataImportRun.started_at.desc()).limit(10)).all()
        _print({
            "active_pumps": dict(db.execute(select(FuelPump.is_test_fixture, func.count()).where(
                FuelPump.is_active_in_latest).group_by(FuelPump.is_test_fixture)).all()),
            "vehicle_models": db.scalar(select(func.count()).select_from(VehicleModel)),
            "approved_mileage_refs": db.scalar(select(func.count()).select_from(MileageReference).where(
                MileageReference.review_status == "approved", MileageReference.is_test_fixture.is_(False))),
            "recent_runs": [{"pipeline": r.pipeline, "status": r.status, "release": r.source_release,
                             "valid": r.records_valid, "inserted": r.records_inserted, "updated": r.records_updated,
                             "missing": r.records_marked_missing, "report": r.report} for r in runs],
        })


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="fueltrip-pipelines", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("download-osm")
    s.add_argument("--region", default="southern-zone")
    s.set_defaults(fn=cmd_download_osm)
    s = sub.add_parser("ingest-osm")
    s.add_argument("--pbf", required=True)
    s.add_argument("--scope", required=True)
    s.add_argument("--release")
    s.add_argument("--force", action="store_true", help="skip the 15%% quarantine check (first load only)")
    s.set_defaults(fn=cmd_ingest_osm)
    s = sub.add_parser("ingest-overture")
    s.add_argument("--scope", required=True)
    s.add_argument("--release")
    s.add_argument("--bbox")
    s.add_argument("--force", action="store_true")
    s.set_defaults(fn=cmd_ingest_overture)
    s = sub.add_parser("quarantine")
    s.add_argument("action", choices=["list", "release", "reject"])
    s.add_argument("id", nargs="?")
    s.add_argument("--reviewer")
    s.add_argument("--notes")
    s.set_defaults(fn=cmd_quarantine)
    for name, fn in (("validate-vehicles", cmd_validate_vehicles), ("load-vehicles", cmd_load_vehicles)):
        s = sub.add_parser(name)
        s.add_argument("--dir", default=str(DATA_DIR / "vehicles"))
        s.set_defaults(fn=fn)
    s = sub.add_parser("ingest-prices")
    s.set_defaults(fn=cmd_ingest_prices)
    s = sub.add_parser("price-alert")
    s.add_argument("action", choices=["list", "resolve"])
    s.add_argument("id", nargs="?")
    s.add_argument("--resolution", choices=["confirm", "correct"], default="confirm")
    s.add_argument("--price")
    s.add_argument("--reviewer", default="")
    s.add_argument("--notes")
    s.set_defaults(fn=cmd_price_alert)
    s = sub.add_parser("seed-fixtures")
    s.add_argument("--no-prices", action="store_true")
    s.set_defaults(fn=cmd_seed_fixtures)
    s = sub.add_parser("report")
    s.set_defaults(fn=cmd_report)
    a = p.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
