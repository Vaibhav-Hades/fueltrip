"""Database schema (SQLAlchemy 2). Every data row is traceable to a data source and an import run.

Rules encoded here:
- Mileage figures carry category, source URL, organisation, methodology, verification date and reviewer.
- Fuel prices are append-only (a database trigger in the migration blocks updates to values and deletes).
- Fuel pumps are listings: verification_status defaults to 'listed_unverified'; nothing marks them operational.
- Test fixtures are flagged with is_test_fixture and refused by production code paths.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from geoalchemy2 import Geography
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


def _uuid() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)


def _created() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


# --------------------------------------------------------------------------- provenance
class DataSource(Base):
    __tablename__ = "data_sources"
    id: Mapped[uuid.UUID] = _uuid()
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)  # fuel_pumps | mileage | fuel_prices
    licence: Mapped[str | None] = mapped_column(String(120))
    licence_url: Mapped[str | None] = mapped_column(Text)
    attribution: Mapped[str | None] = mapped_column(Text)
    homepage_url: Mapped[str | None] = mapped_column(Text)
    commercial_use_reviewed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_test_fixture: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _created()
    __table_args__ = (CheckConstraint("kind IN ('fuel_pumps','mileage','fuel_prices')", name="ck_source_kind"),)


class DataImportRun(Base):
    __tablename__ = "data_import_runs"
    id: Mapped[uuid.UUID] = _uuid()
    data_source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("data_sources.id"), nullable=False)
    pipeline: Mapped[str] = mapped_column(String(64), nullable=False)
    source_release: Mapped[str | None] = mapped_column(String(120))
    source_checksum: Mapped[str | None] = mapped_column(String(128))
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="running")
    started_at: Mapped[datetime] = _created()
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    records_seen: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_valid: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_inserted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_updated: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_duplicates: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_marked_missing: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    report: Mapped[dict | None] = mapped_column(JSONB)
    error: Mapped[str | None] = mapped_column(Text)
    data_source: Mapped[DataSource] = relationship()
    __table_args__ = (
        CheckConstraint(
            "status IN ('running','succeeded','failed','quarantined','released','rejected')", name="ck_run_status"
        ),
    )


class DataQuarantine(Base):
    __tablename__ = "data_quarantine"
    id: Mapped[uuid.UUID] = _uuid()
    import_run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("data_import_runs.id"), nullable=False)
    reason: Mapped[str] = mapped_column(String(64), nullable=False)
    previous_count: Mapped[int | None] = mapped_column(Integer)
    staged_count: Mapped[int | None] = mapped_column(Integer)
    delta_pct: Mapped[Decimal | None] = mapped_column(Numeric(7, 2))
    status: Mapped[str] = mapped_column(String(16), default="pending", nullable=False)
    raised_at: Mapped[datetime] = _created()
    reviewed_by: Mapped[str | None] = mapped_column(String(120))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str | None] = mapped_column(Text)
    __table_args__ = (CheckConstraint("status IN ('pending','released','rejected')", name="ck_quarantine_status"),)


class FuelPumpStaging(Base):
    """Validated, normalised rows of one import run. Kept (never deleted) for quarantine review and audit."""

    __tablename__ = "fuel_pump_staging"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    import_run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("data_import_runs.id"), nullable=False, index=True)
    source_record_id: Mapped[str] = mapped_column(String(120), nullable=False)
    name: Mapped[str | None] = mapped_column(Text)
    brand_raw: Mapped[str | None] = mapped_column(Text)
    brand_code: Mapped[str | None] = mapped_column(String(64))
    address: Mapped[str | None] = mapped_column(Text)
    lat: Mapped[float] = mapped_column(Numeric(9, 6), nullable=False)
    lon: Mapped[float] = mapped_column(Numeric(9, 6), nullable=False)
    source_operating_status: Mapped[str | None] = mapped_column(String(32))
    raw: Mapped[dict | None] = mapped_column(JSONB)


# --------------------------------------------------------------------------- fuel pumps
class FuelBrand(Base):
    __tablename__ = "fuel_brands"
    id: Mapped[uuid.UUID] = _uuid()
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    aliases: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list, nullable=False)


class FuelPump(Base):
    __tablename__ = "fuel_pumps"
    id: Mapped[uuid.UUID] = _uuid()
    name: Mapped[str | None] = mapped_column(Text)  # unknown names stay NULL, never invented
    fuel_brand_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("fuel_brands.id"))
    brand_raw: Mapped[str | None] = mapped_column(Text)
    location = mapped_column(Geography(geometry_type="POINT", srid=4326, spatial_index=False), nullable=False)
    address: Mapped[str | None] = mapped_column(Text)
    data_source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("data_sources.id"), nullable=False)
    source_record_id: Mapped[str] = mapped_column(String(120), nullable=False)
    source_operating_status: Mapped[str | None] = mapped_column(String(32))  # as stated by the source only
    verification_status: Mapped[str] = mapped_column(String(32), default="listed_unverified", nullable=False)
    first_imported_at: Mapped[datetime] = _created()
    last_import_run_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("data_import_runs.id"))
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_active_in_latest: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    contains_odbl_data: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_test_fixture: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(),
                                                 onupdate=func.now(), nullable=False)
    data_source: Mapped[DataSource] = relationship()
    fuel_brand: Mapped[FuelBrand | None] = relationship()
    __table_args__ = (
        UniqueConstraint("data_source_id", "source_record_id", name="uq_pump_source_record"),
        CheckConstraint(
            "verification_status IN ('listed_unverified','community_confirmed','operator_confirmed','reported_closed')",
            name="ck_pump_verification",
        ),
        Index("ix_fuel_pumps_location", "location", postgresql_using="gist"),
    )


class FuelPumpSourceLink(Base):
    """Every source record that was merged into a pump (de-duplication keeps full provenance)."""

    __tablename__ = "fuel_pump_source_links"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    fuel_pump_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("fuel_pumps.id"), nullable=False, index=True)
    data_source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("data_sources.id"), nullable=False)
    source_record_id: Mapped[str] = mapped_column(String(120), nullable=False)
    import_run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("data_import_runs.id"), nullable=False)
    match_distance_m: Mapped[Decimal | None] = mapped_column(Numeric(8, 1))
    created_at: Mapped[datetime] = _created()
    __table_args__ = (UniqueConstraint("data_source_id", "source_record_id", name="uq_link_source_record"),)


class StationHistory(Base):
    __tablename__ = "station_history"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    fuel_pump_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("fuel_pumps.id"), nullable=False, index=True)
    import_run_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("data_import_runs.id"))
    field: Mapped[str] = mapped_column(String(64), nullable=False)
    old_value: Mapped[str | None] = mapped_column(Text)
    new_value: Mapped[str | None] = mapped_column(Text)
    changed_at: Mapped[datetime] = _created()


# --------------------------------------------------------------------------- vehicles
class VehicleBrand(Base):
    __tablename__ = "vehicle_brands"
    id: Mapped[uuid.UUID] = _uuid()
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    is_test_fixture: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    models: Mapped[list[VehicleModel]] = relationship(back_populates="brand")


class VehicleModel(Base):
    __tablename__ = "vehicle_models"
    id: Mapped[uuid.UUID] = _uuid()
    brand_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("vehicle_brands.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(16), nullable=False)
    is_test_fixture: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    brand: Mapped[VehicleBrand] = relationship(back_populates="models")
    variants: Mapped[list[VehicleVariant]] = relationship(back_populates="model")
    __table_args__ = (
        UniqueConstraint("brand_id", "slug", name="uq_model_brand_slug"),
        CheckConstraint("category IN ('motorcycle','scooter','car')", name="ck_model_category"),
    )


class VehicleVariant(Base):
    __tablename__ = "vehicle_variants"
    id: Mapped[uuid.UUID] = _uuid()
    model_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("vehicle_models.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    slug: Mapped[str] = mapped_column(String(160), nullable=False)
    engine_cc: Mapped[int | None] = mapped_column(Integer)
    fuel_type: Mapped[str] = mapped_column(String(16), default="petrol", nullable=False)
    transmission: Mapped[str | None] = mapped_column(String(32))
    model_year_from: Mapped[int | None] = mapped_column(Integer)
    model_year_to: Mapped[int | None] = mapped_column(Integer)
    model_year_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    spec_source_url: Mapped[str | None] = mapped_column(Text)
    is_test_fixture: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    model: Mapped[VehicleModel] = relationship(back_populates="variants")
    mileage_references: Mapped[list[MileageReference]] = relationship(back_populates="variant")
    __table_args__ = (
        UniqueConstraint("model_id", "slug", name="uq_variant_model_slug"),
        CheckConstraint("fuel_type IN ('petrol')", name="ck_variant_fuel_petrol_v1"),
        CheckConstraint("engine_cc IS NULL OR engine_cc BETWEEN 50 AND 8000", name="ck_variant_cc"),
    )


class MileageReference(Base):
    __tablename__ = "mileage_references"
    id: Mapped[uuid.UUID] = _uuid()
    variant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("vehicle_variants.id"), nullable=False, index=True)
    kmpl: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    category: Mapped[str] = mapped_column(String(24), nullable=False)
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    source_organization: Mapped[str] = mapped_column(String(200), nullable=False)
    source_type: Mapped[str] = mapped_column(String(64), nullable=False)
    test_methodology: Mapped[str | None] = mapped_column(Text)
    verified_on: Mapped[date | None] = mapped_column(Date)
    reviewer: Mapped[str | None] = mapped_column(String(120))
    review_status: Mapped[str] = mapped_column(String(16), default="pending", nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    data_source_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("data_sources.id"))
    is_test_fixture: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = _created()
    variant: Mapped[VehicleVariant] = relationship(back_populates="mileage_references")
    __table_args__ = (
        CheckConstraint("kmpl > 0 AND kmpl < 200", name="ck_mileage_range"),
        CheckConstraint("category IN ('official_claimed','independent_test','user_reported')", name="ck_mileage_cat"),
        CheckConstraint("review_status IN ('pending','approved','rejected')", name="ck_mileage_review"),
        CheckConstraint(
            "review_status <> 'approved' OR (reviewer IS NOT NULL AND verified_on IS NOT NULL)",
            name="ck_mileage_approved_has_reviewer",
        ),
        CheckConstraint("length(source_url) > 8", name="ck_mileage_source_url"),
    )


# --------------------------------------------------------------------------- prices
class FuelPrice(Base):
    """Append-only. Values never change after insert (trigger); a confirmed or corrected price is a new row."""

    __tablename__ = "fuel_prices"
    id: Mapped[uuid.UUID] = _uuid()
    region_code: Mapped[str] = mapped_column(String(64), nullable=False)  # normalised state/UT name
    region_name: Mapped[str] = mapped_column(String(120), nullable=False)
    fuel_type: Mapped[str] = mapped_column(String(16), default="petrol", nullable=False)
    price_inr: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    data_source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("data_sources.id"), nullable=False)
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)  # verified | unverified
    review_state: Mapped[str] = mapped_column(String(16), default="none", nullable=False)
    import_run_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("data_import_runs.id"))
    is_test_fixture: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = _created()
    data_source: Mapped[DataSource] = relationship()
    __table_args__ = (
        CheckConstraint("price_inr > 0 AND price_inr < 1000", name="ck_price_range"),
        CheckConstraint("status IN ('verified','unverified')", name="ck_price_status"),
        CheckConstraint("review_state IN ('none','under_review','confirmed','corrected')", name="ck_price_review"),
        Index("ix_fuel_prices_lookup", "region_code", "fuel_type", "effective_date"),
    )


class PriceAlert(Base):
    __tablename__ = "price_alerts"
    id: Mapped[uuid.UUID] = _uuid()
    region_code: Mapped[str] = mapped_column(String(64), nullable=False)
    fuel_type: Mapped[str] = mapped_column(String(16), nullable=False)
    previous_price_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("fuel_prices.id"), nullable=False)
    new_price_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("fuel_prices.id"), nullable=False)
    resolved_price_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("fuel_prices.id"))
    delta_inr: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="open", nullable=False)
    raised_at: Mapped[datetime] = _created()
    reviewed_by: Mapped[str | None] = mapped_column(String(120))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str | None] = mapped_column(Text)
    __table_args__ = (CheckConstraint("status IN ('open','confirmed','corrected')", name="ck_alert_status"),)
