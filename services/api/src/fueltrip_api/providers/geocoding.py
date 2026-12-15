"""Geocoding provider adapters (Photon-compatible primary, Nominatim fallback, fixture for tests)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import httpx

from fueltrip_api.core.config import Settings
from fueltrip_api.core.errors import ProviderUnavailable

INDIA_BBOX = (68.0, 6.0, 97.5, 37.2)  # lon_min, lat_min, lon_max, lat_max


@dataclass
class Place:
    name: str
    label: str
    lat: float
    lon: float
    kind: str | None
    state: str | None
    district: str | None
    country_code: str | None
    provider: str


class GeocodingProvider(Protocol):
    name: str

    def search(self, q: str, bias: tuple[float, float] | None, limit: int, lang: str) -> list[Place]: ...

    def reverse(self, lat: float, lon: float, lang: str) -> Place | None: ...


def in_india(lat: float, lon: float) -> bool:
    return INDIA_BBOX[1] <= lat <= INDIA_BBOX[3] and INDIA_BBOX[0] <= lon <= INDIA_BBOX[2]


def _label(*parts: str | None) -> str:
    out: list[str] = []
    for p in parts:
        if p and p not in out:
            out.append(p)
    return ", ".join(out)


class PhotonProvider:
    name = "photon"

    def __init__(self, settings: Settings, client: httpx.Client | None = None) -> None:
        self.base = settings.photon_url.rstrip("/")
        self.client = client or httpx.Client(timeout=settings.provider_timeout_s,
                                             headers={"User-Agent": settings.provider_user_agent})

    def _place(self, f: dict) -> Place:
        p = f.get("properties", {})
        lon, lat = f["geometry"]["coordinates"][:2]
        name = p.get("name") or p.get("street") or p.get("city") or ""
        return Place(
            name=name,
            label=_label(name, p.get("district") or p.get("city") or p.get("county"), p.get("state")),
            lat=float(lat), lon=float(lon),
            kind=p.get("osm_value") or p.get("type"),
            state=p.get("state"), district=p.get("district") or p.get("county") or p.get("city"),
            country_code=(p.get("countrycode") or "").upper() or None, provider=self.name,
        )

    def search(self, q: str, bias: tuple[float, float] | None, limit: int, lang: str) -> list[Place]:
        params: dict[str, str | int | float] = {
            "q": q, "limit": limit * 2, "bbox": ",".join(str(x) for x in INDIA_BBOX),
            # Photon supports a few languages; others fall back to the default names.
            "lang": lang if lang in ("en", "de", "fr") else "default",
        }
        if bias:
            params["lat"], params["lon"] = bias
        try:
            r = self.client.get(f"{self.base}/api/", params=params)
            r.raise_for_status()
        except httpx.HTTPError as exc:
            raise ProviderUnavailable(self.name) from exc
        places = [self._place(f) for f in r.json().get("features", [])]
        return [p for p in places if p.country_code in (None, "IN") and in_india(p.lat, p.lon) and p.name][:limit]

    def reverse(self, lat: float, lon: float, lang: str) -> Place | None:
        try:
            r = self.client.get(f"{self.base}/reverse", params={"lat": lat, "lon": lon, "limit": 1})
            r.raise_for_status()
        except httpx.HTTPError as exc:
            raise ProviderUnavailable(self.name) from exc
        feats = r.json().get("features", [])
        return self._place(feats[0]) if feats else None


class NominatimProvider:
    """Fallback. Public Nominatim forbids autocomplete-style use; keep it for occasional lookups only."""

    name = "nominatim"

    def __init__(self, settings: Settings, client: httpx.Client | None = None) -> None:
        self.base = settings.nominatim_url.rstrip("/")
        self.client = client or httpx.Client(timeout=settings.provider_timeout_s,
                                             headers={"User-Agent": settings.provider_user_agent})

    def _place(self, x: dict) -> Place:
        a = x.get("address", {})
        name = x.get("name") or x.get("display_name", "").split(",")[0]
        return Place(name=name, label=_label(name, a.get("state_district") or a.get("city"), a.get("state")),
                     lat=float(x["lat"]), lon=float(x["lon"]), kind=x.get("type"), state=a.get("state"),
                     district=a.get("state_district") or a.get("county"),
                     country_code=(a.get("country_code") or "").upper() or None, provider=self.name)

    def search(self, q: str, bias: tuple[float, float] | None, limit: int, lang: str) -> list[Place]:
        try:
            r = self.client.get(f"{self.base}/search", params={"q": q, "format": "jsonv2", "addressdetails": 1,
                                                               "countrycodes": "in", "limit": limit,
                                                               "accept-language": lang})
            r.raise_for_status()
        except httpx.HTTPError as exc:
            raise ProviderUnavailable(self.name) from exc
        return [self._place(x) for x in r.json()]

    def reverse(self, lat: float, lon: float, lang: str) -> Place | None:
        try:
            r = self.client.get(f"{self.base}/reverse", params={"lat": lat, "lon": lon, "format": "jsonv2",
                                                                "zoom": 14, "accept-language": lang})
            r.raise_for_status()
        except httpx.HTTPError as exc:
            raise ProviderUnavailable(self.name) from exc
        data = r.json()
        return self._place(data) if "lat" in data else None


class FallbackGeocoder:
    """Tries providers in order; raises ProviderUnavailable only if all fail."""

    def __init__(self, providers: list[GeocodingProvider]) -> None:
        self.providers = providers
        self.name = "+".join(p.name for p in providers)

    def search(self, q: str, bias: tuple[float, float] | None, limit: int, lang: str) -> list[Place]:
        last: Exception | None = None
        for p in self.providers:
            try:
                return p.search(q, bias, limit, lang)
            except ProviderUnavailable as exc:
                last = exc
        raise last or ProviderUnavailable(self.name)

    def reverse(self, lat: float, lon: float, lang: str) -> Place | None:
        last: Exception | None = None
        for p in self.providers:
            try:
                return p.reverse(lat, lon, lang)
            except ProviderUnavailable as exc:
                last = exc
        raise last or ProviderUnavailable(self.name)


class FixtureGeocoder:
    """TEST ONLY: serves places from tests/fixtures/places.json."""

    name = "fixture"

    def __init__(self, fixture_dir: Path) -> None:
        path = fixture_dir / "places.json"
        self.places = json.loads(path.read_text(encoding="utf-8"))["places"] if path.exists() else []

    def search(self, q: str, bias: tuple[float, float] | None, limit: int, lang: str) -> list[Place]:
        ql = q.lower()
        if ql.startswith("unavailable"):
            raise ProviderUnavailable(self.name)
        return [Place(**p, provider=self.name) for p in self.places if ql in p["name"].lower()][:limit]

    def reverse(self, lat: float, lon: float, lang: str) -> Place | None:
        if not self.places:
            return None
        best = min(self.places, key=lambda p: (p["lat"] - lat) ** 2 + (p["lon"] - lon) ** 2)
        return Place(**best, provider=self.name)


def build_geocoder(settings: Settings) -> GeocodingProvider:
    if settings.geocoding_provider == "fixture":
        if not settings.allow_test_fixtures:
            raise RuntimeError("Fixture geocoding requires FUELTRIP_ALLOW_TEST_FIXTURES=true")
        return FixtureGeocoder(Path(__file__).resolve().parents[3] / "tests" / "fixtures")
    primary: GeocodingProvider = (PhotonProvider(settings) if settings.geocoding_provider == "photon"
                                  else NominatimProvider(settings))
    if settings.geocoding_provider == "photon":
        return FallbackGeocoder([primary, NominatimProvider(settings)])
    return primary
