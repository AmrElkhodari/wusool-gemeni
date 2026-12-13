"""
SQLAlchemy engine and session factory.

The connection string is read exclusively from DATABASE_URL in .env.
"""
from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from backend.app.core.config import settings


def _build_engine() -> Engine | None:
    if not settings.database_url:
        return None
    connect_args = (
        {"check_same_thread": False}
        if settings.database_url.startswith("sqlite")
        else {}
    )
    return create_engine(
        settings.database_url,
        pool_pre_ping=not settings.database_url.startswith("sqlite"),
        connect_args=connect_args,
    )


engine: Engine | None = _build_engine()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_session() -> Session:
    if engine is None:
        raise RuntimeError("DATABASE_URL is not configured in the environment or .env file.")
    return SessionLocal()
