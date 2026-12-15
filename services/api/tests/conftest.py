"""Test configuration.

Unit tests need nothing. API/DB tests need a PostGIS test database:
  FUELTRIP_TEST_DATABASE_URL=postgresql+psycopg://fueltrip:fueltrip@localhost:55432/fueltrip_test
The database is rebuilt with Alembic and seeded with TEST-ONLY fixtures once per session.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

TEST_DB = os.environ.get("FUELTRIP_TEST_DATABASE_URL",
                         "postgresql+psycopg://fueltrip:fueltrip@localhost:55432/fueltrip_test")

# Configure the app for tests BEFORE it is imported anywhere.
os.environ.setdefault("FUELTRIP_APP_ENV", "test")
os.environ["FUELTRIP_DATABASE_URL"] = TEST_DB
os.environ.setdefault("FUELTRIP_ALLOW_TEST_FIXTURES", "true")
os.environ.setdefault("FUELTRIP_ROUTING_PROVIDER", "fixture")
os.environ.setdefault("FUELTRIP_GEOCODING_PROVIDER", "fixture")
os.environ.setdefault("FUELTRIP_RATE_LIMIT_PER_MINUTE", "0")

API_DIR = Path(__file__).resolve().parents[1]


def _db_available() -> bool:
    try:
        import psycopg

        url = TEST_DB.replace("postgresql+psycopg://", "postgresql://")
        with psycopg.connect(url, connect_timeout=3):
            return True
    except Exception:  # noqa: BLE001
        return False


@pytest.fixture(scope="session")
def database() -> str:
    if not _db_available():
        pytest.skip("PostGIS test database not reachable (set FUELTRIP_TEST_DATABASE_URL)")
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine, text

    eng = create_engine(TEST_DB)
    with eng.begin() as c:
        c.execute(text("DROP SCHEMA IF EXISTS public CASCADE; CREATE SCHEMA public;"))
    cfg = Config(str(API_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(API_DIR / "alembic"))
    command.upgrade(cfg, "head")

    from fueltrip_api.db.session import session_factory
    from fueltrip_pipelines.fixtures import load_fixtures

    with session_factory()() as db:
        load_fixtures(db)
        db.commit()
    return TEST_DB


@pytest.fixture()
def client(database: str):
    from fastapi.testclient import TestClient

    from fueltrip_api.main import create_app

    with TestClient(create_app()) as c:
        yield c


@pytest.fixture()
def db(database: str):
    from fueltrip_api.db.session import session_factory

    s = session_factory()()
    try:
        yield s
    finally:
        s.rollback()
        s.close()
