"""Routing provider adapters. Distances always come from a road network, never a straight line."""

from __future__ import annotations

import json
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, Protocol

import httpx

from fueltrip_api.core.config import Settings
from fueltrip_api.core.errors import AppError, ProviderUnavailable

Category = Literal["motorcycle", "scooter", "car"]

VALHALLA_COSTING: dict[str, str] = {"car": "auto", "motorcycle": "motorcycle", "scooter": "motor_scooter"}


@dataclass(frozen=True)
class LatLon:
    lat: float
    lon: float


@dataclass
class Route:
    distance_m: float
    duration_s: float
    coordinates: list[tuple[float, float]]  # (lon, lat) pairs, GeoJSON order
    start: LatLon
    destination: LatLon
    provider: str
    profile: str
    warnings: list[str] = field(default_factory=list)
    is_test_fixture: bool = False


class RoutingProvider(Protocol):
    name: str

    def route(self, start: LatLon, destination: LatLon, category: Category) -> Route: ...


def decode_polyline(encoded: str, precision: int = 6) -> list[tuple[float, float]]:
    """Decode an encoded polyline into (lon, lat) pairs."""
    coords: list[tuple[float, float]] = []
    index = lat = lon = 0
    factor = 10**precision
    while index < len(encoded):
        for is_lat in (True, False):
            shift = result = 0
            while True:
                b = ord(encoded[index]) - 63
                index += 1
                result |= (b & 0x1F) << shift
                shift += 5
                if b < 0x20:
                    break
            delta = ~(result >> 1) if result & 1 else result >> 1
            if is_lat:
                lat += delta
            else:
                lon += delta
        coords.append((lon / factor, lat / factor))
    return coords


class ValhallaProvider:
    name = "valhalla"

    def __init__(self, settings: Settings, client: httpx.Client | None = None) -> None:
        self.base = settings.valhalla_url.rstrip("/")
        self._min_interval = settings.valhalla_min_interval_s
        self._lock = threading.Lock()
        self._last = 0.0
        self.client = client or httpx.Client(timeout=settings.provider_timeout_s,
                                             headers={"User-Agent": settings.provider_user_agent})

    def route(self, start: LatLon, destination: LatLon, category: Category) -> Route:
        costing = VALHALLA_COSTING[category]
        body = {
            "locations": [{"lat": start.lat, "lon": start.lon}, {"lat": destination.lat, "lon": destination.lon}],
            "costing": costing,
            "units": "kilometers",
            "directions_type": "none",
        }
        if self._min_interval > 0:  # polite spacing for shared public servers
            with self._lock:
                wait = self._last + self._min_interval - time.monotonic()
                if wait > 0:
                    time.sleep(wait)
                self._last = time.monotonic()
        try:
            r = self.client.post(f"{self.base}/route", content=json.dumps(body),
                                 headers={"Content-Type": "application/json"})
        except httpx.HTTPError as exc:
            raise ProviderUnavailable(self.name) from exc
        if r.status_code == 400:
            # Valhalla returns 400 with error_code for "no route" style failures.
            raise AppError("route_not_found", 422, {"provider": self.name})
        if r.status_code >= 500 or r.status_code != 200:
            raise ProviderUnavailable(self.name, {"status": r.status_code})
        trip = r.json().get("trip", {})
        coords: list[tuple[float, float]] = []
        for leg in trip.get("legs", []):
            pts = decode_polyline(leg["shape"], 6)
            coords.extend(pts if not coords else pts[1:])
        summary = trip.get("summary", {})
        if not coords or "length" not in summary:
            raise AppError("route_not_found", 422, {"provider": self.name})
        warnings: list[str] = []
        if costing == "motorcycle":
            warnings.append("motorcycle_profile_beta")
        if category != "car":
            warnings.append("two_wheeler_restrictions_depend_on_map_data")
        return Route(
            distance_m=float(summary["length"]) * 1000.0,
            duration_s=float(summary.get("time", 0)),
            coordinates=coords, start=start, destination=destination,
            provider=self.name, profile=costing, warnings=warnings,
        )


class OsrmProvider:
    """Development fallback only. Car profile for every vehicle: two-wheeler rules are NOT applied."""

    name = "osrm"

    def __init__(self, settings: Settings, client: httpx.Client | None = None) -> None:
        self.base = settings.osrm_url.rstrip("/")
        self.client = client or httpx.Client(timeout=settings.provider_timeout_s,
                                             headers={"User-Agent": settings.provider_user_agent})

    def route(self, start: LatLon, destination: LatLon, category: Category) -> Route:
        url = (f"{self.base}/route/v1/driving/{start.lon},{start.lat};{destination.lon},{destination.lat}"
               "?overview=full&geometries=geojson")
        try:
            r = self.client.get(url)
        except httpx.HTTPError as exc:
            raise ProviderUnavailable(self.name) from exc
        if r.status_code != 200:
            if r.status_code == 400:
                raise AppError("route_not_found", 422, {"provider": self.name})
            raise ProviderUnavailable(self.name, {"status": r.status_code})
        data = r.json()
        if data.get("code") != "Ok" or not data.get("routes"):
            raise AppError("route_not_found", 422, {"provider": self.name})
        rt = data["routes"][0]
        warnings = ["development_routing_provider"]
        if category != "car":
            warnings.append("two_wheeler_restrictions_not_checked")
        return Route(
            distance_m=float(rt["distance"]), duration_s=float(rt["duration"]),
            coordinates=[(c[0], c[1]) for c in rt["geometry"]["coordinates"]],
            start=start, destination=destination, provider=self.name, profile="car", warnings=warnings,
        )


class FixtureRoutingProvider:
    """TEST ONLY. Serves recorded routes from tests/fixtures; refuses anything else."""

    name = "fixture"

    def __init__(self, fixture_dir: Path) -> None:
        self.routes = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(fixture_dir.glob("route_*.json"))]

    def route(self, start: LatLon, destination: LatLon, category: Category) -> Route:
        for fx in self.routes:
            s, d = fx["start"], fx["destination"]
            if abs(s["lat"] - start.lat) < 0.05 and abs(s["lon"] - start.lon) < 0.05 and \
               abs(d["lat"] - destination.lat) < 0.05 and abs(d["lon"] - destination.lon) < 0.05:
                if fx.get("unavailable"):
                    raise ProviderUnavailable(self.name)
                return Route(
                    distance_m=fx["distance_m"], duration_s=fx["duration_s"],
                    coordinates=[tuple(c) for c in fx["coordinates"]],  # type: ignore[misc]
                    start=start, destination=destination, provider=self.name,
                    profile=VALHALLA_COSTING[category], warnings=["test_fixture_route"], is_test_fixture=True,
                )
        raise AppError("route_not_found", 422, {"provider": self.name})


class ChainRoutingProvider:
    """Tries providers in order. Only an unavailable provider falls through; "no route" is a real answer."""

    def __init__(self, providers: list[RoutingProvider]) -> None:
        self.providers = providers
        self.name = ",".join(p.name for p in providers)

    def route(self, start: LatLon, destination: LatLon, category: Category) -> Route:
        last: ProviderUnavailable | None = None
        for p in self.providers:
            try:
                return p.route(start, destination, category)
            except ProviderUnavailable as exc:
                last = exc
        raise last or ProviderUnavailable(self.name)


def _one(name: str, settings: Settings) -> RoutingProvider:
    if name == "valhalla":
        return ValhallaProvider(settings)
    if name == "osrm":
        return OsrmProvider(settings)
    if not settings.allow_test_fixtures:
        raise RuntimeError("Fixture routing requires FUELTRIP_ALLOW_TEST_FIXTURES=true (never in production)")
    return FixtureRoutingProvider(Path(__file__).resolve().parents[3] / "tests" / "fixtures")


def build_routing_provider(settings: Settings) -> RoutingProvider:
    providers = [_one(n, settings) for n in settings.routing_provider.split(",")]
    return providers[0] if len(providers) == 1 else ChainRoutingProvider(providers)
