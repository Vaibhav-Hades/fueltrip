"""Environment-based configuration. Every external dependency is chosen here, never hard-coded."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

AppEnv = Literal["development", "test", "production"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="FUELTRIP_", env_file=".env", extra="ignore")

    app_env: AppEnv = "development"
    database_url: str = "postgresql+psycopg://fueltrip:fueltrip@localhost:55432/fueltrip_dev"

    # Comma-separated. https://localhost and capacitor://localhost are the Capacitor WebView origins.
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000,http://localhost,https://localhost,capacitor://localhost"

    # Providers (adapters). Public demo servers are for development only.
    # One provider, or a comma-separated fallback chain in priority order, e.g. "valhalla,osrm".
    routing_provider: str = "valhalla"
    valhalla_url: str = "http://localhost:8002"
    osrm_url: str = "https://router.project-osrm.org"
    geocoding_provider: Literal["photon", "nominatim", "fixture"] = "photon"
    photon_url: str = "https://photon.komoot.io"
    nominatim_url: str = "https://nominatim.openstreetmap.org"
    provider_user_agent: str = "FuelTrip-dev/0.1 (development; contact via repository)"
    provider_timeout_s: float = 15.0
    # Public Valhalla (FOSSGIS) allows about 1 request per second per user and is for light use only.
    valhalla_min_interval_s: float = 0.0

    # Behaviour
    rate_limit_per_minute: int = 120
    route_cache_ttl_s: int = 1800
    route_cache_max: int = 2000
    pump_corridor_default_m: int = 1000
    pump_corridor_min_m: int = 1000
    pump_corridor_max_m: int = 3000
    price_staleness_days: int = 2
    price_alert_threshold_inr: str = "5.00"
    timezone: str = "Asia/Kolkata"

    # Test fixtures may only ever be served outside production.
    allow_test_fixtures: bool = Field(default=False)

    @field_validator("database_url")
    @classmethod
    def _driver(cls, v: str) -> str:
        """Hosted Postgres (Neon, Render...) hands out postgres:// or postgresql:// URLs; use the psycopg 3 driver."""
        for prefix in ("postgres://", "postgresql://"):
            if v.startswith(prefix):
                return "postgresql+psycopg://" + v[len(prefix):]
        return v

    @field_validator("routing_provider")
    @classmethod
    def _routing(cls, v: str) -> str:
        names = [n.strip() for n in v.split(",") if n.strip()]
        if not names or any(n not in ("valhalla", "osrm", "fixture") for n in names):
            raise ValueError("routing_provider: valhalla, osrm or fixture (comma-separated = fallback chain)")
        return ",".join(names)

    @field_validator("allow_test_fixtures")
    @classmethod
    def _no_fixtures_in_production(cls, v: bool, info):  # type: ignore[no-untyped-def]
        if v and info.data.get("app_env") == "production":
            raise ValueError("Test fixtures can never be enabled in production")
        return v

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
