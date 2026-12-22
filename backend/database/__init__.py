"""
SQLite persistence for IGNIS 360 AI.

Provides a SQLAlchemy engine, session factory, and a minimal schema that
future IGNIS, WILDTRACE, fusion, and agent modules can extend.
"""

from __future__ import annotations

import logging
from importlib import import_module
from datetime import datetime, timezone
from typing import Generator

from sqlalchemy import Column, DateTime, Integer, String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.config import settings

logger = logging.getLogger("ignis360.database")


class Base(DeclarativeBase):
    """Declarative base for all IGNIS 360 AI tables."""


class SchemaMeta(Base):
    """Tracks schema version so later phases can migrate safely."""

    __tablename__ = "schema_meta"

    id = Column(Integer, primary_key=True)
    version = Column(String(32), nullable=False)
    applied_at = Column(DateTime(timezone=True), nullable=False)
    notes = Column(Text, nullable=True)


class SystemEvent(Base):
    """Lightweight operational log for health checks and future agents."""

    __tablename__ = "system_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    source = Column(String(64), nullable=False)
    event_type = Column(String(64), nullable=False)
    message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False)


class DatasetRecord(Base):
    """Placeholder catalog for datasets added in later phases."""

    __tablename__ = "datasets"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    kind = Column(String(64), nullable=False)  # wildfire | wildlife | audio | other
    status = Column(String(32), nullable=False, default="empty")
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False)


class ModelRecord(Base):
    """Placeholder catalog for trained models added in later phases."""

    __tablename__ = "models"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    module = Column(String(64), nullable=False)  # ignis | wildtrace | fusion
    status = Column(String(32), nullable=False, default="not_trained")
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False)


def _sqlite_connect_args(url: str) -> dict:
    """Return SQLite-specific engine arguments.

    Args:
        url: SQLAlchemy database URL.

    Returns:
        Keyword arguments for create_engine.
    """
    if url.startswith("sqlite"):
        return {"check_same_thread": False}
    return {}


engine = create_engine(
    settings.database_url,
    connect_args=_sqlite_connect_args(settings.database_url),
    future=True,
)

SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, future=True)


def get_db() -> Generator[Session, None, None]:
    """Yield a database session for FastAPI dependency injection.

    Yields:
        An open SQLAlchemy session that is closed after the request.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create tables and seed a schema version row if the database is empty.

    This keeps the foundation ready for IGNIS, WILDTRACE, fusion, and agent
    modules without installing or training any models.
    """
    settings.ensure_directories()
    settings.database_path.parent.mkdir(parents=True, exist_ok=True)

    # Import model modules before create_all so their tables are registered.
    import_module("backend.ignis.models")
    import_module("backend.wildtrace.models")
    import_module("backend.discovery.models")
    import_module("backend.agents.models")
    import_module("backend.ml.models")
    import_module("backend.data_pipeline.models")

    Base.metadata.create_all(bind=engine)
    logger.info("Database tables ensured at %s", settings.database_path)

    with SessionLocal() as session:
        existing = session.query(SchemaMeta).first()
        if existing is None:
            now = datetime.now(timezone.utc)
            session.add(
                SchemaMeta(
                    id=1,
                    version="0.1.0-foundation",
                    applied_at=now,
                    notes="Minimal foundation schema for future IGNIS 360 AI modules.",
                )
            )
            session.add(
                SystemEvent(
                    source="database",
                    event_type="init",
                    message="IGNIS 360 AI database initialized.",
                    created_at=now,
                )
            )
            session.commit()
            logger.info("Seeded schema_meta version 0.1.0-foundation")
