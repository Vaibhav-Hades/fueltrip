"""Shared pipeline helpers: DB sessions, data-source registry, the test-fixture guard."""

from __future__ import annotations

import csv
import hashlib
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from fueltrip_api.core.config import get_settings
from fueltrip_api.db.session import session_factory
from fueltrip_api.models import DataSource

REPO_ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = REPO_ROOT / "data"
FIXTURE_DIR = REPO_ROOT / "services" / "api" / "tests" / "fixtures"

# Registry of real data sources. Licence facts are recorded as understood at time of writing and are
# flagged for legal review before any commercial launch (see docs/licences.md).
SOURCES: dict[str, dict] = {
    "osm_geofabrik": dict(
        name="OpenStreetMap (Geofabrik extract)", kind="fuel_pumps", licence="ODbL-1.0",
        licence_url="https://opendatacommons.org/licenses/odbl/1-0/",
        attribution="© OpenStreetMap contributors", homepage_url="https://download.geofabrik.de/asia/india.html",
        notes="Share-alike applies to derivative databases used publicly. Review before commercial launch."),
    "overture_places": dict(
        name="Overture Maps Foundation – Places", kind="fuel_pumps", licence="CDLA-Permissive-2.0 (verify per release)",
        licence_url="https://cdla.dev/permissive-2-0/", attribution="© Overture Maps Foundation",
        homepage_url="https://docs.overturemaps.org/", notes="Records may derive from upstream sources incl. OSM."),
    "curated_vehicle_csv": dict(
        name="FuelTrip curated vehicle catalogue", kind="mileage", licence="Facts with per-row citations",
        attribution=None, homepage_url=None, notes="Every mileage row cites its own source URL."),
}


class FixtureGuardError(RuntimeError):
    pass


def assert_fixture_target_allowed(session: Session) -> None:
    """Test fixtures may only be written to development/test databases with fixtures enabled."""
    s = get_settings()
    db_name = make_url(str(session.get_bind().url)).database or ""
    if s.app_env == "production" or not s.allow_test_fixtures:
        raise FixtureGuardError("Refusing to load test fixtures: FUELTRIP_ALLOW_TEST_FIXTURES is off or env=production")
    if not (db_name.endswith("_dev") or db_name.endswith("_test")):
        raise FixtureGuardError(f"Refusing to load test fixtures into database '{db_name}' (must end with _dev/_test)")


def session() -> Session:
    return session_factory()()


def ensure_source(db: Session, code: str, **overrides) -> DataSource:  # type: ignore[no-untyped-def]
    src = db.scalars(select(DataSource).where(DataSource.code == code)).first()
    if src:
        return src
    spec = {**SOURCES.get(code, {}), **overrides}
    if not spec:
        raise KeyError(f"Unknown data source {code}")
    src = DataSource(code=code, **spec)
    db.add(src)
    db.flush()
    return src


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while b := f.read(chunk):
            h.update(b)
    return h.hexdigest()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return [{k.strip(): (v or "").strip() for k, v in row.items()} for row in csv.DictReader(f)]


@dataclass
class PumpRecord:
    """A normalised pump listing from one source (never with invented fields)."""

    source_record_id: str
    lat: float
    lon: float
    name: str | None = None
    brand_raw: str | None = None
    address: str | None = None
    source_operating_status: str | None = None
    contains_odbl_data: bool = False
    raw: dict = field(default_factory=dict)
    brand_code: str | None = None
