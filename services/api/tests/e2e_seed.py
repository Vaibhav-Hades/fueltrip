"""Rebuild the e2e/test database and load TEST-ONLY fixtures (used by Playwright global setup)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

URL = os.environ.get("FUELTRIP_TEST_DATABASE_URL", "postgresql+psycopg://fueltrip:fueltrip@localhost:55432/fueltrip_test")
os.environ["FUELTRIP_DATABASE_URL"] = URL
os.environ["FUELTRIP_APP_ENV"] = "test"
os.environ["FUELTRIP_ALLOW_TEST_FIXTURES"] = "true"

API_DIR = Path(__file__).resolve().parents[1]


def main() -> None:
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine, text

    with create_engine(URL).begin() as c:
        c.execute(text("DROP SCHEMA IF EXISTS public CASCADE; CREATE SCHEMA public;"))
    cfg = Config(str(API_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(API_DIR / "alembic"))
    command.upgrade(cfg, "head")
    from fueltrip_api.db.session import session_factory
    from fueltrip_pipelines.fixtures import load_fixtures

    with session_factory()() as db:
        out = load_fixtures(db)
        db.commit()
    print("seeded", out["pumps"]["inserted"], "fixture pumps", file=sys.stderr)


if __name__ == "__main__":
    main()
