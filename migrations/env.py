import os

from alembic import context
from sqlalchemy import create_engine, pool
from sqlalchemy.engine import make_url


def run_migrations() -> None:
    configured_url = os.getenv("RISK_PILOT_DATABASE_URL")
    if not configured_url:
        raise RuntimeError("Set RISK_PILOT_DATABASE_URL before running migrations.")

    url = make_url(configured_url)
    if url.drivername not in {"postgresql", "postgresql+psycopg"}:
        raise RuntimeError("Use a postgresql or postgresql+psycopg database URL.")
    url = url.set(drivername="postgresql+psycopg")

    if context.is_offline_mode():
        context.configure(url=url, literal_binds=True)
        with context.begin_transaction():
            context.run_migrations()
        return

    engine = create_engine(url, poolclass=pool.NullPool)
    try:
        with engine.connect() as connection:
            if connection.dialect.server_version_info < (18,):
                raise RuntimeError("Risk Pilot migrations require PostgreSQL 18 or later.")
            context.configure(connection=connection)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


run_migrations()
