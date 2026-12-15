from __future__ import annotations

from functools import lru_cache

from fueltrip_api.core.config import Settings, get_settings
from fueltrip_api.providers.geocoding import GeocodingProvider, build_geocoder
from fueltrip_api.providers.routing import RoutingProvider, build_routing_provider
from fueltrip_api.services.route_store import RouteStore


@lru_cache
def get_routing() -> RoutingProvider:
    return build_routing_provider(get_settings())


@lru_cache
def get_geocoder() -> GeocodingProvider:
    return build_geocoder(get_settings())


@lru_cache
def get_route_store() -> RouteStore:
    s: Settings = get_settings()
    return RouteStore(s.route_cache_ttl_s, s.route_cache_max)
