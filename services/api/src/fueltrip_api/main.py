"""FastAPI application factory."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from fueltrip_api import __version__
from fueltrip_api.api.v1.routes import router as v1
from fueltrip_api.core.config import get_settings
from fueltrip_api.core.errors import install_error_handlers
from fueltrip_api.core.logging import configure_logging
from fueltrip_api.core.ratelimit import RateLimitMiddleware


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging()
    app = FastAPI(
        title="FuelTrip API",
        version=__version__,
        description=(
            "Fuel trip planning for India. No accounts and no trip history. Distances come from a road "
            "network; pump distances from the route are straight-line; prices are never invented."
        ),
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
    )
    app.add_middleware(RateLimitMiddleware, per_minute=settings.rate_limit_per_minute)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
        allow_credentials=False,
        max_age=600,
    )
    install_error_handlers(app)
    app.include_router(v1)
    return app


app = create_app()
