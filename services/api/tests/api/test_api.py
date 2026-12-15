"""API tests against a real PostGIS database seeded with TEST-ONLY fixtures (fixture routing/geocoding)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

START = {"lat": 17.4399, "lon": 78.5011}
DEST = {"lat": 17.5130, "lon": 78.8888}


def route(client, category="motorcycle", start=START, dest=DEST):
    return client.post("/api/v1/trips/route", json={"start": start, "destination": dest, "vehicle_category": category})


def variant_id(client, model_slug_part: str, variant_name_part: str) -> str:
    models = client.get("/api/v1/vehicles/models", params={"q": "Fixture"}).json()
    m = next(m for m in models if model_slug_part in m["name"].lower())
    vs = client.get("/api/v1/vehicles/variants", params={"model_id": m["id"]}).json()
    return next(v["id"] for v in vs if variant_name_part in v["name"].lower())


# ------------------------------------------------------------------ meta & vehicles
def test_health(client):
    r = client.get("/api/v1/health").json()
    assert r["status"] == "ok" and r["database"] == "ok" and r["test_fixtures_enabled"] is True


def test_vehicle_catalogue_by_category(client):
    for cat in ("motorcycle", "scooter", "car"):
        brands = client.get("/api/v1/vehicles/brands", params={"category": cat}).json()
        assert brands and all(b["is_test_fixture"] for b in brands)
        models = client.get("/api/v1/vehicles/models", params={"category": cat}).json()
        assert {m["category"] for m in models} == {cat}


def test_vehicle_search_empty_state(client):
    assert client.get("/api/v1/vehicles/models", params={"q": "zzz-no-such-vehicle"}).json() == []


def test_mileage_endpoint_separates_categories_and_hides_pending(client):
    vid = variant_id(client, "motorcycle", "official figure")
    m = client.get(f"/api/v1/vehicles/{vid}/mileage").json()
    assert [r["kmpl"] for r in m["official_claimed"]] == ["40.00"]  # the 99.00 'pending' row is never exposed
    assert [r["kmpl"] for r in m["independent_test"]] == ["36.00"]
    ref = m["official_claimed"][0]
    for k in ("source_url", "source_organization", "source_type", "test_methodology", "verified_on", "reviewer"):
        assert ref[k]


# ------------------------------------------------------------------ locations
def test_location_search(client):
    r = client.get("/api/v1/locations/search", params={"q": "bhongir"}).json()
    assert r["results"][0]["name"] == "Bhongir" and "OpenStreetMap" in r["attribution"]


def test_location_search_provider_unavailable(client):
    r = client.get("/api/v1/locations/search", params={"q": "unavailable test"})
    assert r.status_code == 503 and r.json()["error"]["code"] == "provider_unavailable"


def test_location_outside_india_rejected(client):
    r = client.get("/api/v1/locations/search", params={"q": "abc", "lat": 51.5, "lon": -0.1})
    assert r.status_code == 422


# ------------------------------------------------------------------ routing
@pytest.mark.parametrize("category,profile", [("car", "auto"), ("motorcycle", "motorcycle"),
                                               ("scooter", "motor_scooter")])
def test_route_profiles(client, category, profile):
    r = route(client, category).json()
    assert r["profile"] == profile and r["distance_m"] > 40000
    assert r["geometry"]["type"] == "LineString" and len(r["geometry"]["coordinates"]) > 100
    for k in ("start", "destination", "provider", "warnings", "duration_s"):
        assert k in r


def test_invalid_destination(client):
    r = route(client, "car", dest={"lat": 10.0, "lon": 92.0})
    assert r.status_code == 422 and r.json()["error"]["code"] == "route_not_found"


def test_routing_provider_unavailable(client):
    r = route(client, "car", start={"lat": 12.9716, "lon": 77.5946}, dest={"lat": 13.0827, "lon": 80.2707})
    assert r.status_code == 503 and r.json()["error"]["code"] == "provider_unavailable"


def test_same_start_and_destination(client):
    assert route(client, "car", dest=START).status_code == 422


# ------------------------------------------------------------------ fuel estimate
def estimate(client, **kw):
    rid = route(client, kw.pop("category", "motorcycle")).json()["route_id"]
    return client.post("/api/v1/fuel/estimate", json={"route_id": rid, **kw}).json()


def test_estimate_official_mileage_with_reserve_and_verified_price(client):
    vid = variant_id(client, "motorcycle", "official figure")
    e = estimate(client, variant_id=vid, reserve_pct=10, region="Telangana", vehicle_age_years=7)
    assert e["mileage"]["basis"] == "official_claimed" and e["mileage"]["kmpl"] == "40.00"
    assert [c["category"] for c in e["mileage"]["comparisons"]] == ["independent_test"]
    q = e["quantities"]
    assert Decimal(q["planning_litres"]) == Decimal(q["base_litres"]) + Decimal(q["reserve_litres"])
    assert e["price"]["state"] == "verified" and e["price"]["is_today"] is True and e["price"]["is_test_fixture"]
    assert Decimal(e["cost"]["price_per_litre"]) == Decimal("100.50")
    assert "vehicle_age_does_not_adjust_mileage" in e["notes"]


def test_vehicle_age_never_changes_numbers(client):
    vid = variant_id(client, "car", "car variant")
    young = estimate(client, category="car", variant_id=vid, vehicle_age_years=0)
    old = estimate(client, category="car", variant_id=vid, vehicle_age_years=25)
    assert young["quantities"] == old["quantities"] and young["mileage"]["kmpl"] == old["mileage"]["kmpl"]


def test_user_mileage_overrides_official(client):
    vid = variant_id(client, "motorcycle", "official figure")
    e = estimate(client, variant_id=vid, user_mileage_kmpl="33")
    assert e["mileage"]["basis"] == "user_entered" and e["mileage"]["kmpl"] == "33"


def test_independent_only_means_mileage_unavailable(client):
    vid = variant_id(client, "motorcycle", "independent test only")
    e = estimate(client, variant_id=vid)
    assert e["mileage"]["basis"] == "unavailable" and e["quantities"] is None and e["cost"] is None
    assert e["mileage"]["comparisons"][0]["category"] == "independent_test"
    assert "mileage_unavailable_enter_your_own" in e["notes"]


def test_missing_mileage_variant(client):
    vid = variant_id(client, "car", "without mileage")
    e = estimate(client, category="car", variant_id=vid)
    assert e["mileage"]["basis"] == "unavailable" and e["quantities"] is None


def test_scooter_estimate(client):
    vid = variant_id(client, "scooter", "scooter variant")
    e = estimate(client, category="scooter", variant_id=vid)
    assert e["vehicle_category"] == "scooter" and e["mileage"]["kmpl"] == "50.00"


def test_missing_price_means_expenditure_unavailable(client):
    e = estimate(client, user_mileage_kmpl="40", region="Goa")
    assert e["price"]["state"] == "unavailable" and e["cost"] is None and e["quantities"] is not None
    assert "expenditure_unavailable" in e["notes"]


def test_user_entered_price(client):
    e = estimate(client, user_mileage_kmpl="40", price_choice="user", user_price_inr="104.25")
    assert e["price"]["state"] == "user_entered" and e["cost"]["price_per_litre"] == "104.25"


def test_user_choice_without_price_is_rejected(client):
    rid = route(client).json()["route_id"]
    r = client.post("/api/v1/fuel/estimate", json={"route_id": rid, "user_mileage_kmpl": "40", "price_choice": "user"})
    assert r.status_code == 422


def test_reserve_only_allowed_values(client):
    rid = route(client).json()["route_id"]
    r = client.post("/api/v1/fuel/estimate", json={"route_id": rid, "user_mileage_kmpl": "40", "reserve_pct": 15})
    assert r.status_code == 422


def test_unknown_route_id(client):
    r = client.post("/api/v1/fuel/estimate", json={"route_id": "deadbeefdeadbeef", "user_mileage_kmpl": "40"})
    assert r.status_code == 404 and r.json()["error"]["code"] == "route_expired_or_unknown"


# ------------------------------------------------------------------ price states via the pipeline (fixtures)
@pytest.fixture(scope="module")
def price_scenarios(database):
    from fueltrip_api.db.session import session_factory
    from fueltrip_api.providers.prices import PriceRecord
    from fueltrip_pipelines.common import ensure_source
    from fueltrip_pipelines.load.prices import ingest

    today = datetime.now(UTC).date()
    with session_factory()() as db:
        src = ensure_source(db, "test_fixture_prices")

        def rec(region, price, days):
            return PriceRecord(region.lower().replace(" ", "-"), region, "petrol", Decimal(price),
                               today - timedelta(days=days), "https://fixtures.invalid/p", datetime.now(UTC))

        ingest(db, src, [rec("Karnataka", "100.00", 1)], verified_source=True, is_test_fixture=True)
        res = ingest(db, src, [rec("Karnataka", "106.00", 0)], verified_source=True, is_test_fixture=True)
        ingest(db, src, [rec("Kerala", "101.00", 10)], verified_source=True, is_test_fixture=True)
        db.commit()
    return res


def test_price_change_over_5_triggers_review(client, price_scenarios):
    assert price_scenarios.alerts == 1
    r = client.get("/api/v1/fuel/prices", params={"region": "Karnataka"}).json()
    assert r["state"] == "under_review"
    assert r["price_inr"] == "100.00"  # previous verified value is shown, not the new one
    assert r["is_today"] is False


def test_under_review_not_used_for_cost_unless_chosen(client, price_scenarios):
    auto = estimate(client, user_mileage_kmpl="40", region="Karnataka")
    assert auto["price"]["state"] == "under_review" and auto["cost"] is None
    assert auto["price"]["displayed_previous_price_inr"] == "100.00"
    chosen = estimate(client, user_mileage_kmpl="40", region="Karnataka", price_choice="last_known")
    assert chosen["price"]["state"] == "last_known_by_choice" and chosen["cost"]["price_per_litre"] == "100.00"
    assert "last_known_price_may_be_outdated" in chosen["price"]["warnings"]


def test_stale_price_is_unavailable_but_choosable(client, price_scenarios):
    r = client.get("/api/v1/fuel/prices", params={"region": "Kerala"}).json()
    assert r["state"] == "unavailable" and r["price_inr"] is None and r["last_known_available"] is True
    e = estimate(client, user_mileage_kmpl="40", region="Kerala", price_choice="last_known")
    assert e["price"]["state"] == "last_known_by_choice" and e["price"]["is_today"] is False


# ------------------------------------------------------------------ pumps near route
def pumps(client, corridor=None, category="car"):
    rid = route(client, category).json()["route_id"]
    params = {"route_id": rid}
    if corridor:
        params["corridor_m"] = corridor
    return client.get("/api/v1/pumps/near-route", params=params)


def test_pumps_default_corridor(client):
    r = pumps(client).json()
    names = [p["name"] for p in r["pumps"]]
    assert r["corridor_m"] == 1000 and r["distance_kind"] == "geographical_distance_from_route"
    assert "TEST FIXTURE Pump A" in names and "TEST FIXTURE Pump D" in names
    assert None in names  # unknown name stays unknown
    assert "TEST FIXTURE Pump D duplicate" not in names  # duplicate merged
    assert "TEST FIXTURE Pump far away" not in names
    assert all(p["distance_from_route_m"] <= 1000 for p in r["pumps"])
    along = [p["distance_along_route_m"] for p in r["pumps"]]
    assert along == sorted(along)
    assert all(p["verification_status"] == "listed_unverified" for p in r["pumps"])
    assert "operational_status_not_verified" in r["notes"]


def test_pumps_wider_corridor_finds_more(client):
    narrow = pumps(client, 1000).json()
    wide = pumps(client, 3000).json()
    assert wide["count"] > narrow["count"]
    assert "TEST FIXTURE Pump C (1.8 km off)" in [p["name"] for p in wide["pumps"]]


@pytest.mark.parametrize("corridor", [500, 5000])
def test_corridor_limits(client, corridor):
    assert pumps(client, corridor).status_code == 422


def test_no_pumps_found(client, db):
    # A recorded route exists only for Secunderabad->Bhongir, so emulate an empty area via a tiny corridor
    # against a route in an area with no fixture pumps: reuse the store with a synthetic far-away route.
    from fueltrip_api.api.deps import get_route_store
    from fueltrip_api.providers.routing import LatLon, Route

    store = get_route_store()
    rid = store.put(Route(10000, 600, [(92.70, 11.60), (92.75, 11.65)], LatLon(11.6, 92.7), LatLon(11.65, 92.75),
                          "fixture", "auto", ["test_fixture_route"], True))
    r = client.get("/api/v1/pumps/near-route", params={"route_id": rid}).json()
    assert r["count"] == 0 and "no_pumps_found_in_data_not_proof_of_absence" in r["notes"]


def test_data_sources_endpoint(client):
    codes = {s["code"] for s in client.get("/api/v1/meta/data-sources").json()}
    assert "test_fixture_pumps" in codes
