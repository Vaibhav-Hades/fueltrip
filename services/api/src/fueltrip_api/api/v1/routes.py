"""Versioned REST API (/api/v1). No accounts, no trip history: nothing about a user's trip is persisted."""

from __future__ import annotations

import uuid
from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from fueltrip_api import __version__
from fueltrip_api.api.deps import get_geocoder, get_route_store, get_routing
from fueltrip_api.core.config import Settings, get_settings
from fueltrip_api.core.errors import AppError, NotFound
from fueltrip_api.db.session import get_db
from fueltrip_api.models import (
    DataImportRun,
    DataSource,
    FuelPump,
    MileageReference,
    VehicleBrand,
    VehicleModel,
    VehicleVariant,
)
from fueltrip_api.providers.geocoding import GeocodingProvider
from fueltrip_api.providers.prices import normalise_region
from fueltrip_api.providers.routing import LatLon, RoutingProvider
from fueltrip_api.schemas import (
    BrandOut,
    CostOut,
    DataSourceOut,
    EstimateIn,
    EstimateOut,
    HealthOut,
    MileageOut,
    MileageRefOut,
    ModelOut,
    PlaceOut,
    PlacesOut,
    PriceOut,
    PumpOut,
    PumpsOut,
    QuantitiesOut,
    RegionalPriceOut,
    RouteIn,
    RouteOut,
    VariantMileageOut,
    VariantOut,
)
from fueltrip_api.services import fuel as fuelcalc
from fueltrip_api.services import mileage as mileage_svc
from fueltrip_api.services import prices as price_svc
from fueltrip_api.services.pumps import near_route
from fueltrip_api.services.route_store import RouteStore

router = APIRouter(prefix="/api/v1")
OSM_ATTRIBUTION = "© OpenStreetMap contributors"


def _uuid(value: str, code: str = "invalid_id") -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except ValueError as exc:
        raise AppError(code, 422) from exc


# ------------------------------------------------------------------------------------------ health
@router.get("/health", response_model=HealthOut, tags=["meta"])
def health(db: Session = Depends(get_db), settings: Settings = Depends(get_settings)) -> HealthOut:
    try:
        db.execute(text("SELECT 1"))
        db_ok = "ok"
    except Exception:  # noqa: BLE001
        db_ok = "unavailable"
    return HealthOut(status="ok" if db_ok == "ok" else "degraded", version=__version__,
                     environment=settings.app_env, database=db_ok,  # type: ignore[arg-type]
                     routing_provider=settings.routing_provider, geocoding_provider=settings.geocoding_provider,
                     test_fixtures_enabled=settings.allow_test_fixtures)


@router.get("/meta/data-sources", response_model=list[DataSourceOut], tags=["meta"])
def data_sources(db: Session = Depends(get_db), settings: Settings = Depends(get_settings)) -> list[DataSourceOut]:
    q = select(DataSource)
    if not settings.allow_test_fixtures:
        q = q.where(DataSource.is_test_fixture.is_(False))
    out: list[DataSourceOut] = []
    for s in db.scalars(q.order_by(DataSource.kind, DataSource.name)):
        run = db.scalars(select(DataImportRun).where(DataImportRun.data_source_id == s.id,
                                                     DataImportRun.status.in_(("succeeded", "released")))
                         .order_by(DataImportRun.finished_at.desc()).limit(1)).first()
        count = db.scalar(select(func.count()).select_from(FuelPump).where(
            FuelPump.data_source_id == s.id, FuelPump.is_active_in_latest)) if s.kind == "fuel_pumps" else None
        o = DataSourceOut.model_validate(s)
        o.last_import_at = run.finished_at if run else None
        o.last_import_release = run.source_release if run else None
        o.records = count
        out.append(o)
    return out


# ------------------------------------------------------------------------------------------ vehicles
def _fixture_filter(stmt, model, settings: Settings):  # type: ignore[no-untyped-def]
    return stmt if settings.allow_test_fixtures else stmt.where(model.is_test_fixture.is_(False))


@router.get("/vehicles/brands", response_model=list[BrandOut], tags=["vehicles"])
def list_brands(category: str | None = Query(None, pattern="^(motorcycle|scooter|car)$"),
                db: Session = Depends(get_db), settings: Settings = Depends(get_settings)) -> list[BrandOut]:
    stmt = (select(VehicleBrand, func.count(VehicleModel.id))
            .join(VehicleModel, VehicleModel.brand_id == VehicleBrand.id)
            .group_by(VehicleBrand.id).order_by(VehicleBrand.name))
    if category:
        stmt = stmt.where(VehicleModel.category == category)
    stmt = _fixture_filter(stmt, VehicleBrand, settings)
    return [BrandOut(id=str(b.id), name=b.name, slug=b.slug, model_count=n, is_test_fixture=b.is_test_fixture)
            for b, n in db.execute(stmt)]


@router.get("/vehicles/models", response_model=list[ModelOut], tags=["vehicles"])
def list_models(brand_id: str | None = None,
                category: str | None = Query(None, pattern="^(motorcycle|scooter|car)$"),
                q: str | None = Query(None, min_length=1, max_length=60),
                db: Session = Depends(get_db), settings: Settings = Depends(get_settings)) -> list[ModelOut]:
    stmt = (select(VehicleModel, VehicleBrand.name, func.count(VehicleVariant.id))
            .join(VehicleBrand, VehicleBrand.id == VehicleModel.brand_id)
            .outerjoin(VehicleVariant, VehicleVariant.model_id == VehicleModel.id)
            .group_by(VehicleModel.id, VehicleBrand.name).order_by(VehicleBrand.name, VehicleModel.name))
    if brand_id:
        stmt = stmt.where(VehicleModel.brand_id == _uuid(brand_id))
    if category:
        stmt = stmt.where(VehicleModel.category == category)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where((VehicleModel.name.ilike(like)) | (VehicleBrand.name.ilike(like)))
    stmt = _fixture_filter(stmt, VehicleModel, settings)
    return [ModelOut(id=str(m.id), brand_id=str(m.brand_id), brand_name=bn, name=m.name, category=m.category,
                     variant_count=n, is_test_fixture=m.is_test_fixture) for m, bn, n in db.execute(stmt.limit(200))]


@router.get("/vehicles/variants", response_model=list[VariantOut], tags=["vehicles"])
def list_variants(model_id: str, db: Session = Depends(get_db),
                  settings: Settings = Depends(get_settings)) -> list[VariantOut]:
    official = (select(MileageReference.variant_id).where(MileageReference.category == "official_claimed",
                                                          MileageReference.review_status == "approved"))
    if not settings.allow_test_fixtures:
        official = official.where(MileageReference.is_test_fixture.is_(False))
    official_ids = set(db.scalars(official))
    stmt = (select(VehicleVariant, VehicleModel, VehicleBrand.name)
            .join(VehicleModel, VehicleModel.id == VehicleVariant.model_id)
            .join(VehicleBrand, VehicleBrand.id == VehicleModel.brand_id)
            .where(VehicleVariant.model_id == _uuid(model_id)).order_by(VehicleVariant.name))
    stmt = _fixture_filter(stmt, VehicleVariant, settings)
    return [VariantOut(id=str(v.id), model_id=str(m.id), model_name=m.name, brand_name=bn, category=m.category,
                       name=v.name, engine_cc=v.engine_cc, fuel_type=v.fuel_type, transmission=v.transmission,
                       model_year_from=v.model_year_from if v.model_year_verified else None,
                       model_year_to=v.model_year_to if v.model_year_verified else None,
                       model_year_verified=v.model_year_verified, has_approved_official_mileage=v.id in official_ids,
                       is_test_fixture=v.is_test_fixture) for v, m, bn in db.execute(stmt)]


def _ref_out(r: MileageReference) -> MileageRefOut:
    return MileageRefOut(id=str(r.id), kmpl=r.kmpl, category=r.category, source_url=r.source_url,  # type: ignore[arg-type]
                         source_organization=r.source_organization, source_type=r.source_type,
                         test_methodology=r.test_methodology, verified_on=r.verified_on, reviewer=r.reviewer,
                         notes=r.notes, is_test_fixture=r.is_test_fixture)


@router.get("/vehicles/{variant_id}/mileage", response_model=VariantMileageOut, tags=["vehicles"])
def variant_mileage(variant_id: str, db: Session = Depends(get_db),
                    settings: Settings = Depends(get_settings)) -> VariantMileageOut:
    vid = _uuid(variant_id)
    if db.get(VehicleVariant, vid) is None:
        raise NotFound("variant_not_found")
    refs = mileage_svc.approved_references(db, vid, settings.allow_test_fixtures)
    by = {c: [_ref_out(r) for r in refs if r.category == c]
          for c in ("official_claimed", "independent_test", "user_reported")}
    return VariantMileageOut(variant_id=str(vid), **by)


# ------------------------------------------------------------------------------------------ locations
@router.get("/locations/search", response_model=PlacesOut, tags=["locations"])
def search_locations(q: str = Query(min_length=2, max_length=120), lat: float | None = Query(None, ge=6, le=37.2),
                     lon: float | None = Query(None, ge=68, le=97.5), lang: str = Query("en", pattern="^[a-z]{2}$"),
                     limit: int = Query(6, ge=1, le=10),
                     geocoder: GeocodingProvider = Depends(get_geocoder)) -> PlacesOut:
    bias = (lat, lon) if lat is not None and lon is not None else None
    places = geocoder.search(q.strip(), bias, limit, lang)
    return PlacesOut(results=[PlaceOut(**{k: getattr(p, k) for k in PlaceOut.model_fields}) for p in places],
                     provider=geocoder.name, attribution=OSM_ATTRIBUTION)


@router.get("/locations/reverse", response_model=PlaceOut | None, tags=["locations"])
def reverse_location(lat: float = Query(ge=6, le=37.2), lon: float = Query(ge=68, le=97.5),
                     lang: str = Query("en", pattern="^[a-z]{2}$"),
                     geocoder: GeocodingProvider = Depends(get_geocoder)) -> PlaceOut | None:
    p = geocoder.reverse(lat, lon, lang)
    return PlaceOut(**{k: getattr(p, k) for k in PlaceOut.model_fields}) if p else None


# ------------------------------------------------------------------------------------------ routing
@router.post("/trips/route", response_model=RouteOut, tags=["trips"])
def plan_route(body: RouteIn, routing: RoutingProvider = Depends(get_routing),
               store: RouteStore = Depends(get_route_store), settings: Settings = Depends(get_settings)) -> RouteOut:
    if abs(body.start.lat - body.destination.lat) < 1e-5 and abs(body.start.lon - body.destination.lon) < 1e-5:
        raise AppError("same_start_and_destination", 422)
    route = routing.route(LatLon(body.start.lat, body.start.lon), LatLon(body.destination.lat, body.destination.lon),
                          body.vehicle_category)
    rid = store.put(route)
    return RouteOut(route_id=rid, distance_m=round(route.distance_m, 1), duration_s=round(route.duration_s),
                    geometry={"type": "LineString", "coordinates": route.coordinates},
                    start=body.start, destination=body.destination, provider=route.provider, profile=route.profile,
                    warnings=route.warnings, is_test_fixture=route.is_test_fixture,
                    expires_in_s=settings.route_cache_ttl_s)


def _route_or_404(store: RouteStore, route_id: str):  # type: ignore[no-untyped-def]
    route = store.get(route_id)
    if route is None:
        raise NotFound("route_expired_or_unknown")
    return route


# ------------------------------------------------------------------------------------------ fuel
@router.get("/fuel/prices", response_model=RegionalPriceOut, tags=["fuel"])
def fuel_prices(region: str = Query(min_length=2, max_length=80), fuel_type: str = Query("petrol", pattern="^petrol$"),
                db: Session = Depends(get_db), settings: Settings = Depends(get_settings)) -> RegionalPriceOut:
    rp = price_svc.regional_price(db, normalise_region(region), fuel_type, settings.price_staleness_days,
                                  settings.allow_test_fixtures)
    p = rp.price
    shown = p if rp.state in ("verified", "under_review") else None
    any_verified_source = db.scalar(select(func.count()).select_from(DataSource).where(
        DataSource.kind == "fuel_prices", DataSource.is_test_fixture.is_(False))) or 0
    return RegionalPriceOut(region=region, fuel_type=fuel_type, state=rp.state,  # type: ignore[arg-type]
                            price_inr=shown.price_inr if shown else None,
                            effective_date=p.effective_date if p else None,
                            source_name=p.data_source.name if p else None, source_url=p.source_url if p else None,
                            is_today=rp.is_today, last_known_available=rp.last_known_offered,
                            is_test_fixture=bool(p and p.is_test_fixture),
                            verified_source_configured=any_verified_source > 0)


@router.post("/fuel/estimate", response_model=EstimateOut, tags=["fuel"])
def fuel_estimate(body: EstimateIn, db: Session = Depends(get_db), store: RouteStore = Depends(get_route_store),
                  settings: Settings = Depends(get_settings)) -> EstimateOut:
    route = _route_or_404(store, body.route_id)
    notes = ["vehicle_age_does_not_adjust_mileage"] if body.vehicle_age_years is not None else []
    category = None
    refs: list[MileageReference] = []
    if body.variant_id:
        variant = db.get(VehicleVariant, _uuid(body.variant_id))
        if variant is None or (variant.is_test_fixture and not settings.allow_test_fixtures):
            raise NotFound("variant_not_found")
        category = variant.model.category
        refs = mileage_svc.approved_references(db, variant.id, settings.allow_test_fixtures)
    choice = mileage_svc.choose(refs, body.user_mileage_kmpl)
    mileage = MileageOut(basis=choice.basis, kmpl=choice.kmpl,  # type: ignore[arg-type]
                         reference=_ref_out(choice.reference) if choice.reference else None,
                         comparisons=[_ref_out(r) for r in choice.comparisons])

    regional = None
    if body.region:
        regional = price_svc.regional_price(db, normalise_region(body.region), "petrol",
                                            settings.price_staleness_days, settings.allow_test_fixtures)
    if body.price_choice == "user" and body.user_price_inr is None:
        raise AppError("user_price_required", 422)
    ep = price_svc.resolve_for_estimate(regional, body.price_choice, body.user_price_inr)
    price = PriceOut(state=ep.state, price_inr=ep.price_inr,  # type: ignore[arg-type]
                     displayed_previous_price_inr=(regional.price.price_inr if ep.state == "under_review"
                                                   and regional and regional.price else None),
                     effective_date=ep.effective_date, source_name=ep.source_name, source_url=ep.source_url,
                     is_today=ep.is_today, last_known_available=bool(regional and regional.last_known_offered),
                     is_test_fixture=ep.is_test_fixture, warnings=ep.warnings)

    quantities = cost = None
    if choice.kmpl is not None:
        qn = fuelcalc.quantities(Decimal(str(route.distance_m)), choice.kmpl, body.reserve_pct)
        quantities = QuantitiesOut(distance_km=qn.distance_km, base_litres=qn.base_litres, reserve_pct=qn.reserve_pct,
                                   reserve_litres=qn.reserve_litres, planning_litres=qn.planning_litres)
        if ep.price_inr is not None:
            c = fuelcalc.cost(qn, ep.price_inr)
            cost = CostOut(price_per_litre=c.price_per_litre, base_cost=c.base_cost, reserve_cost=c.reserve_cost,
                           planning_cost=c.planning_cost)
    else:
        notes.append("mileage_unavailable_enter_your_own")
    if cost is None:
        notes.append("expenditure_unavailable")
    return EstimateOut(route_id=body.route_id, vehicle_category=category, mileage=mileage, quantities=quantities,
                       price=price, cost=cost, vehicle_age_years=body.vehicle_age_years, notes=notes)


# ------------------------------------------------------------------------------------------ pumps
@router.get("/pumps/near-route", response_model=PumpsOut, tags=["pumps"])
def pumps_near_route(route_id: str = Query(min_length=8, max_length=64), corridor_m: int | None = Query(None),
                     db: Session = Depends(get_db), store: RouteStore = Depends(get_route_store),
                     settings: Settings = Depends(get_settings)) -> PumpsOut:
    corridor = corridor_m or settings.pump_corridor_default_m
    if not settings.pump_corridor_min_m <= corridor <= settings.pump_corridor_max_m:
        raise AppError("corridor_out_of_range", 422, {"min_m": settings.pump_corridor_min_m,
                                                      "max_m": settings.pump_corridor_max_m})
    route = _route_or_404(store, route_id)
    rows = near_route(db, route, corridor, settings.allow_test_fixtures)
    pumps = [PumpOut(id=r.id, name=r.name, brand=r.brand_name or r.brand_raw, brand_code=r.brand_code, lat=r.lat,
                     lon=r.lon, address=r.address, distance_from_route_m=round(r.distance_from_route_m, 1),
                     distance_along_route_m=round(r.distance_along_route_m, 1),
                     verification_status=r.verification_status, source=r.source_name, source_code=r.source_code,
                     source_licence=r.source_licence, source_record_id=r.source_record_id,
                     last_updated=r.last_seen_at or r.first_imported_at, last_verified_at=r.last_verified_at,
                     is_test_fixture=r.is_test_fixture) for r in rows]
    notes = ["operational_status_not_verified", "distance_is_straight_line_not_detour"]
    if not pumps:
        notes.append("no_pumps_found_in_data_not_proof_of_absence")
    return PumpsOut(route_id=route_id, corridor_m=corridor,
                    allowed_corridors_m=sorted({settings.pump_corridor_min_m, 2000, settings.pump_corridor_max_m}),
                    count=len(pumps), pumps=pumps, notes=notes)
