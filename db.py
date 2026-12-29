"""Persistent database session management (SQLite locally, PostgreSQL via DATABASE_URL)."""

from contextlib import contextmanager
from typing import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from config import DATABASE_URL, IS_SQLITE


class Base(DeclarativeBase):
    """Declarative base class for all RAKTASETU ORM models."""


_engine_kwargs = {"future": True, "pool_pre_ping": True}
if IS_SQLITE:
    _engine_kwargs["connect_args"] = {"check_same_thread": False}
else:
    _engine_kwargs["pool_size"] = 5
    _engine_kwargs["max_overflow"] = 10

engine = create_engine(DATABASE_URL, **_engine_kwargs)


if IS_SQLITE:
    @event.listens_for(Engine, "connect")
    def _enable_sqlite_foreign_keys(dbapi_connection, connection_record):  # noqa: ARG001
        """Ensure SQLite enforces foreign key constraints on every connection."""
        try:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
        except Exception:
            pass


SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
    future=True,
)


def init_db() -> None:
    """Create missing tables and run safe non-destructive column migrations."""
    from database import models  # noqa: F401
    from database.migrations import run_safe_migrations

    Base.metadata.create_all(bind=engine)
    run_safe_migrations(engine)


@contextmanager
def get_db() -> Generator[Session, None, None]:
    """Provide a transactional SQLAlchemy session with automatic commit/rollback."""
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
