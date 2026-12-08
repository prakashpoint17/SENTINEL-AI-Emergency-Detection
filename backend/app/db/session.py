"""Engine, session factory and schema bootstrap."""

from __future__ import annotations

import logging
from collections.abc import Iterator

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, event, inspect
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import BASE_DIR, get_settings
from app.db.models import Base

log = logging.getLogger(__name__)

_settings = get_settings()
_is_sqlite = _settings.database_url.startswith("sqlite")

engine = create_engine(
    _settings.database_url,
    future=True,
    pool_pre_ping=True,
    connect_args={"check_same_thread": False} if _is_sqlite else {},
)

if _is_sqlite:

    @event.listens_for(engine, "connect")
    def _sqlite_pragmas(dbapi_connection, _connection_record) -> None:  # pragma: no cover
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, class_=Session)


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Bring the database to the latest schema revision.

    Tests disable migrations and use `create_all` for a clean per-test database.
    A development database created before Alembic existed is stamped at the
    baseline revision first, then upgraded, so no data is lost.
    """
    if not _settings.migrations_enabled:
        Base.metadata.create_all(bind=engine)
        return

    config = Config(str(BASE_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BASE_DIR / "backend" / "migrations"))
    config.set_main_option("sqlalchemy.url", _settings.database_url)

    tables = set(inspect(engine).get_table_names())
    if "alembic_version" not in tables and "users" in tables:
        log.info("stamping pre-Alembic database at baseline revision")
        command.stamp(config, "0001_initial")
    command.upgrade(config, "head")
