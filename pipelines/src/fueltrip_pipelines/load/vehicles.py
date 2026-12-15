"""Vehicle catalogue + mileage reference loader with provenance validation.

Input: data/vehicles/{brands,models,variants,mileage}.csv (see data/vehicles/SCHEMA.md).
A mileage row without full provenance is rejected; nothing is filled in or estimated.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from fueltrip_api.models import MileageReference, VehicleBrand, VehicleModel, VehicleVariant
from sqlalchemy import select
from sqlalchemy.orm import Session

from fueltrip_pipelines.common import ensure_source, read_csv

CATEGORIES = {"motorcycle", "scooter", "car"}
MILEAGE_CATEGORIES = {"official_claimed", "independent_test", "user_reported"}
REVIEW = {"pending", "approved", "rejected"}
REQUIRED_MILEAGE = ("brand_slug", "model_slug", "variant_slug", "kmpl", "category", "source_url",
                    "source_organization", "source_type")


def slugify(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


@dataclass
class CatalogueReport:
    brands: int = 0
    models: int = 0
    variants: int = 0
    mileage_loaded: int = 0
    errors: list[str] = field(default_factory=list)


def validate_mileage_row(i: int, r: dict[str, str]) -> list[str]:
    errs = [f"mileage row {i}: missing {k}" for k in REQUIRED_MILEAGE if not r.get(k)]
    if r.get("category") and r["category"] not in MILEAGE_CATEGORIES:
        errs.append(f"mileage row {i}: bad category {r['category']}")
    if r.get("source_url") and not r["source_url"].startswith(("https://", "http://")):
        errs.append(f"mileage row {i}: source_url must be a URL")
    try:
        k = Decimal(r.get("kmpl", ""))
        if not Decimal(0) < k < Decimal(200):
            errs.append(f"mileage row {i}: kmpl out of range")
    except InvalidOperation:
        errs.append(f"mileage row {i}: kmpl not a number")
    status = r.get("review_status") or "pending"
    if status not in REVIEW:
        errs.append(f"mileage row {i}: bad review_status")
    if status == "approved" and not (r.get("reviewer") and r.get("verified_on")):
        errs.append(f"mileage row {i}: approved rows need reviewer and verified_on")
    if r.get("is_test_fixture", "").lower() in ("1", "true", "yes"):
        errs.append(f"mileage row {i}: test fixtures are not allowed in data/vehicles")
    return errs


def validate_dir(d: Path) -> list[str]:
    errs: list[str] = []
    for name in ("brands.csv", "models.csv", "variants.csv", "mileage.csv"):
        if not (d / name).exists():
            errs.append(f"missing {name}")
    if errs:
        return errs
    for i, r in enumerate(read_csv(d / "models.csv"), 2):
        if r.get("category") not in CATEGORIES:
            errs.append(f"models row {i}: category must be motorcycle|scooter|car")
    for i, r in enumerate(read_csv(d / "variants.csv"), 2):
        if r.get("fuel_type", "petrol") != "petrol":
            errs.append(f"variants row {i}: v1 supports petrol only")
        if r.get("model_year_verified", "").lower() == "true" and not r.get("spec_source_url"):
            errs.append(f"variants row {i}: verified model year needs spec_source_url")
    for i, r in enumerate(read_csv(d / "mileage.csv"), 2):
        errs += validate_mileage_row(i, r)
    return errs


def load_catalogue(db: Session, d: Path, *, is_test_fixture: bool = False) -> CatalogueReport:
    rep = CatalogueReport()
    if not is_test_fixture:
        rep.errors = validate_dir(d)
        if rep.errors:
            return rep
    src = ensure_source(db, "curated_vehicle_csv") if not is_test_fixture else None
    brands: dict[str, VehicleBrand] = {}
    for r in read_csv(d / "brands.csv"):
        b = db.scalars(select(VehicleBrand).where(VehicleBrand.slug == r["slug"])).first()
        if b is None:
            b = VehicleBrand(name=r["name"], slug=r["slug"], is_test_fixture=is_test_fixture)
            db.add(b)
            rep.brands += 1
        brands[r["slug"]] = b
    db.flush()
    models: dict[tuple[str, str], VehicleModel] = {}
    for r in read_csv(d / "models.csv"):
        b = brands[r["brand_slug"]]
        m = db.scalars(select(VehicleModel).where(VehicleModel.brand_id == b.id,
                                                  VehicleModel.slug == r["slug"])).first()
        if m is None:
            m = VehicleModel(brand_id=b.id, name=r["name"], slug=r["slug"], category=r["category"],
                             is_test_fixture=is_test_fixture)
            db.add(m)
            rep.models += 1
        models[(r["brand_slug"], r["slug"])] = m
    db.flush()
    variants: dict[tuple[str, str, str], VehicleVariant] = {}
    for r in read_csv(d / "variants.csv"):
        m = models[(r["brand_slug"], r["model_slug"])]
        v = db.scalars(select(VehicleVariant).where(VehicleVariant.model_id == m.id,
                                                    VehicleVariant.slug == r["slug"])).first()
        if v is None:
            v = VehicleVariant(model_id=m.id, slug=r["slug"], is_test_fixture=is_test_fixture)
            db.add(v)
            rep.variants += 1
        v.name = r["name"]
        v.engine_cc = int(r["engine_cc"]) if r.get("engine_cc") else None
        v.fuel_type = r.get("fuel_type") or "petrol"
        v.transmission = r.get("transmission") or None
        v.model_year_from = int(r["model_year_from"]) if r.get("model_year_from") else None
        v.model_year_to = int(r["model_year_to"]) if r.get("model_year_to") else None
        v.model_year_verified = r.get("model_year_verified", "").lower() == "true"
        v.spec_source_url = r.get("spec_source_url") or None
        variants[(r["brand_slug"], r["model_slug"], r["slug"])] = v
    db.flush()
    for r in read_csv(d / "mileage.csv"):
        v = variants[(r["brand_slug"], r["model_slug"], r["variant_slug"])]
        exists = db.scalars(select(MileageReference).where(
            MileageReference.variant_id == v.id, MileageReference.category == r["category"],
            MileageReference.source_url == r["source_url"], MileageReference.kmpl == Decimal(r["kmpl"]))).first()
        if exists:
            exists.review_status = r.get("review_status") or exists.review_status
            exists.reviewer = r.get("reviewer") or exists.reviewer
            exists.verified_on = date.fromisoformat(r["verified_on"]) if r.get("verified_on") else exists.verified_on
            continue
        db.add(MileageReference(
            variant_id=v.id, kmpl=Decimal(r["kmpl"]), category=r["category"], source_url=r["source_url"],
            source_organization=r["source_organization"], source_type=r["source_type"],
            test_methodology=r.get("test_methodology") or None,
            verified_on=date.fromisoformat(r["verified_on"]) if r.get("verified_on") else None,
            reviewer=r.get("reviewer") or None, review_status=r.get("review_status") or "pending",
            notes=r.get("notes") or None, data_source_id=src.id if src else None, is_test_fixture=is_test_fixture))
        rep.mileage_loaded += 1
    return rep
