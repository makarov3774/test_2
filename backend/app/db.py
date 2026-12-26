"""Async SQLAlchemy engine, session factory and declarative Base."""

from __future__ import annotations

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from .config import get_settings


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""


def _engine_kwargs(database_url: str) -> dict[str, object]:
    if database_url.startswith("sqlite"):
        return {"connect_args": {"check_same_thread": False}}
    return {"pool_pre_ping": True}


settings = get_settings()

engine: AsyncEngine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,
    future=True,
    **_engine_kwargs(settings.DATABASE_URL),
)

SessionLocal: async_sessionmaker[AsyncSession] = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)
AsyncSessionLocal = SessionLocal
async_session_maker = SessionLocal


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding an AsyncSession.

    Commit/rollback is intentionally left to services/routers; the session is
    closed (and any uncommitted transaction rolled back) on exit.
    """
    async with SessionLocal() as session:
        yield session


async def init_db_for_tests(target_engine: AsyncEngine | None = None) -> None:
    """Create all tables using ORM metadata (intended for tests only)."""
    # Import models lazily so their tables are registered on Base.metadata.
    from . import models  # noqa: F401

    db_engine = target_engine or engine
    async with db_engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)


async def drop_db_for_tests(target_engine: AsyncEngine | None = None) -> None:
    """Drop all tables using ORM metadata (intended for tests only)."""
    from . import models  # noqa: F401

    db_engine = target_engine or engine
    async with db_engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
