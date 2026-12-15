from __future__ import annotations

import os

from alembic import context
from sqlalchemy import create_engine

from fueltrip_api.core.config import get_settings
from fueltrip_api.models import Base

target_metadata = Base.metadata


def _include_object(obj, name, type_, reflected, compare_to):  # PostGIS/tiger tables are not ours
    if type_ == "table" and reflected and compare_to is None:
        return False
    return True


def run_migrations_online() -> None:
    url = os.environ.get("FUELTRIP_DATABASE_URL") or get_settings().database_url
    engine = create_engine(url)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata,
                          include_object=_include_object, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    context.configure(url=os.environ.get("FUELTRIP_DATABASE_URL") or get_settings().database_url,
                      target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    run_migrations_online()
