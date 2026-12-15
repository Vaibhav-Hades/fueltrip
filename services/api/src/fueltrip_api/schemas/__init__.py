"""Request/response schemas (Pydantic 2). Decimal values are serialised as strings to avoid float rounding."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer

DecimalStr = Annotated[Decimal, PlainSerializer(lambda v: format(v, "f"), return_type=str)]
Category = Literal["motorcycle", "scooter", "car"]
INDIA_LAT = Field(ge=6.0, le=37.2)
INDIA_LON = Field(ge=68.0, le=97.5)


class Point(BaseModel):
    lat: float = INDIA_LAT
    lon: float = INDIA_LON


# ---------------------------------------------------------------- health / meta
class HealthOut(BaseModel):
    status: Literal["ok", "degraded"]
    version: str
    environment: str
    database: Literal["ok", "unavailable"]
    routing_provider: str
    geocoding_provider: str
    test_fixtures_enabled: bool


class DataSourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    code: str
    name: str
    kind: str
    licence: str | None
    licence_url: str | None
    attribution: str | None
    homepage_url: str | None
    is_test_fixture: bool
    last_import_at: datetime | None = None
    last_import_release: str | None = None
    records: int | None = None


# ---------------------------------------------------------------- vehicles
class BrandOut(BaseModel):
    id: str
    name: str
    slug: str
    model_count: int
    is_test_fixture: bool


class ModelOut(BaseModel):
    id: str
    brand_id: str
    brand_name: str
    name: str
    category: Category
    variant_count: int
    is_test_fixture: bool


class VariantOut(BaseModel):
    id: str
    model_id: str
    model_name: str
    brand_name: str
    category: Category
    name: str
    engine_cc: int | None
    fuel_type: str
    transmission: str | None
    model_year_from: int | None
    model_year_to: int | None
    model_year_verified: bool
    has_approved_official_mileage: bool
    is_test_fixture: bool


class MileageRefOut(BaseModel):
    id: str
    kmpl: DecimalStr
    category: Literal["official_claimed", "independent_test", "user_reported"]
    source_url: str
    source_organization: str
    source_type: str
    test_methodology: str | None
    verified_on: date | None
    reviewer: str | None
    notes: str | None
    is_test_fixture: bool


class VariantMileageOut(BaseModel):
    variant_id: str
    official_claimed: list[MileageRefOut]
    independent_test: list[MileageRefOut]
    user_reported: list[MileageRefOut]


# ---------------------------------------------------------------- locations
class PlaceOut(BaseModel):
    name: str
    label: str
    lat: float
    lon: float
    kind: str | None
    state: str | None
    district: str | None
    provider: str


class PlacesOut(BaseModel):
    results: list[PlaceOut]
    provider: str
    attribution: str


# ---------------------------------------------------------------- routing
class RouteIn(BaseModel):
    start: Point
    destination: Point
    vehicle_category: Category


class RouteOut(BaseModel):
    route_id: str
    distance_m: float
    duration_s: float
    geometry: dict
    start: Point
    destination: Point
    provider: str
    profile: str
    warnings: list[str]
    is_test_fixture: bool
    expires_in_s: int


# ---------------------------------------------------------------- fuel
class EstimateIn(BaseModel):
    route_id: str = Field(min_length=8, max_length=64)
    variant_id: str | None = None
    user_mileage_kmpl: Decimal | None = Field(default=None, gt=Decimal("0"), lt=Decimal("200"))
    vehicle_age_years: int | None = Field(default=None, ge=0, le=60)
    reserve_pct: Literal[0, 10, 20] = 0
    region: str | None = Field(default=None, max_length=80)  # state/UT name from geocoding
    price_choice: Literal["auto", "last_known", "user"] = "auto"
    user_price_inr: Decimal | None = Field(default=None, gt=Decimal("0"), lt=Decimal("1000"))


class MileageOut(BaseModel):
    basis: Literal["user_entered", "official_claimed", "unavailable"]
    kmpl: DecimalStr | None
    reference: MileageRefOut | None
    comparisons: list[MileageRefOut]


class QuantitiesOut(BaseModel):
    distance_km: DecimalStr
    base_litres: DecimalStr
    reserve_pct: int
    reserve_litres: DecimalStr
    planning_litres: DecimalStr


class PriceOut(BaseModel):
    state: Literal["verified", "under_review", "user_entered", "last_known_by_choice", "unavailable"]
    price_inr: DecimalStr | None
    displayed_previous_price_inr: DecimalStr | None = None
    effective_date: date | None
    source_name: str | None
    source_url: str | None
    is_today: bool
    last_known_available: bool
    is_test_fixture: bool
    warnings: list[str]


class CostOut(BaseModel):
    price_per_litre: DecimalStr
    base_cost: DecimalStr
    reserve_cost: DecimalStr
    planning_cost: DecimalStr


class EstimateOut(BaseModel):
    route_id: str
    vehicle_category: Category | None
    mileage: MileageOut
    quantities: QuantitiesOut | None
    price: PriceOut
    cost: CostOut | None
    vehicle_age_years: int | None
    notes: list[str]


class RegionalPriceOut(BaseModel):
    region: str
    fuel_type: str
    state: Literal["verified", "under_review", "unavailable"]
    price_inr: DecimalStr | None
    effective_date: date | None
    source_name: str | None
    source_url: str | None
    is_today: bool
    last_known_available: bool
    is_test_fixture: bool
    verified_source_configured: bool


# ---------------------------------------------------------------- pumps
class PumpOut(BaseModel):
    id: str
    name: str | None
    brand: str | None
    brand_code: str | None
    lat: float
    lon: float
    address: str | None
    distance_from_route_m: float
    distance_along_route_m: float
    verification_status: str
    source: str
    source_code: str
    source_licence: str | None
    source_record_id: str
    last_updated: datetime | None
    last_verified_at: datetime | None
    is_test_fixture: bool


class PumpsOut(BaseModel):
    route_id: str
    corridor_m: int
    allowed_corridors_m: list[int]
    count: int
    pumps: list[PumpOut]
    distance_kind: Literal["geographical_distance_from_route"] = "geographical_distance_from_route"
    notes: list[str]
