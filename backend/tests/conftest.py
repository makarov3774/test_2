"""Shared pytest fixtures for StayHub backend tests.

Provided fixtures
-----------------
``engine``
    Function-scoped async SQLAlchemy engine backed by a temporary SQLite file
    (or ``TEST_DATABASE_URL`` when explicitly set). Tables are created before
    and dropped after every test. SQLite foreign keys are enabled.
``session_factory``
    ``async_sessionmaker[AsyncSession]`` bound to ``engine``.
``db_session``
    AsyncSession bound to the test database (expire_on_commit=False).
``app``
    FastAPI app from ``app.main.create_app()`` with ``get_db`` overridden to
    use the test session factory.
``client``
    ``httpx.AsyncClient`` with ``ASGITransport(app=app)`` and ``base_url="http://test"``.
``make_user``
    Async factory::

        user = await make_user(email="a@b.ru", password="Password123!",
                               full_name="Имя", phone=None, role="guest")

    Default password: ``Password123!``.
``auth_headers``
    Factory returning headers for a ``User`` (or integer user id)::

        headers = auth_headers(user)
        # also awaitable: headers = await auth_headers(user)

    Produces ``{"Authorization": "Bearer <jwt>"}``.
``make_amenity`` / ``make_hotel`` / ``make_room_type``
    Convenience async factories for basic related entities.

All factories commit their changes to the test database.
"""

from __future__ import annotations

import itertools
import os
from collections.abc import AsyncGenerator, Callable
from decimal import Decimal
from typing import Any

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

import app.models  # noqa: F401  (ensure all tables are registered)
from app.db import Base
from app.deps import get_db
from app.main import create_app
from app.models import Amenity, Hotel, RoomType, User
from app.security import create_access_token, hash_password

DEFAULT_PASSWORD = "Password123!"


class AuthHeaders(dict[str, str]):
    """A plain headers dict that can also be awaited transparently."""

    def __await__(self):  # type: ignore[override]
        async def _resolve() -> "AuthHeaders":
            return self

        return _resolve().__await__()


@pytest_asyncio.fixture
async def engine(tmp_path) -> AsyncGenerator[AsyncEngine, None]:
    test_url = os.getenv("TEST_DATABASE_URL")
    if test_url:
        test_engine = create_async_engine(test_url, future=True)
    else:
        db_file = tmp_path / "stayhub_test.db"
        test_engine = create_async_engine(
            f"sqlite+aiosqlite:///{db_file}",
            future=True,
            connect_args={"timeout": 30},
        )

    if test_engine.dialect.name == "sqlite":

        @event.listens_for(test_engine.sync_engine, "connect")
        def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    async with test_engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    try:
        yield test_engine
    finally:
        async with test_engine.begin() as connection:
            await connection.run_sync(Base.metadata.drop_all)
        await test_engine.dispose()


@pytest.fixture
def session_factory(
    engine: AsyncEngine,
) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )


@pytest_asyncio.fixture
async def db_session(
    session_factory: async_sessionmaker[AsyncSession],
) -> AsyncGenerator[AsyncSession, None]:
    async with session_factory() as session:
        yield session


@pytest.fixture
def app(session_factory: async_sessionmaker[AsyncSession]):
    application = create_app()

    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as session:
            try:
                yield session
            except Exception:
                await session.rollback()
                raise

    application.dependency_overrides[get_db] = _override_get_db
    try:
        yield application
    finally:
        application.dependency_overrides.clear()


@pytest_asyncio.fixture
async def client(app) -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as async_client:
        yield async_client


@pytest.fixture
def make_user(db_session: AsyncSession) -> Callable[..., Any]:
    counter = itertools.count(1)

    async def _make_user(
        email: str | None = None,
        password: str = DEFAULT_PASSWORD,
        full_name: str | None = None,
        phone: str | None = None,
        role: str = "guest",
    ) -> User:
        number = next(counter)
        user = User(
            email=(email or f"user{number}@example.com").strip().lower(),
            password_hash=hash_password(password),
            full_name=full_name or f"Тестовый пользователь {number}",
            phone=phone,
            role=role,
        )
        db_session.add(user)
        await db_session.commit()
        await db_session.refresh(user)
        return user

    return _make_user


@pytest.fixture
def auth_headers() -> Callable[[User | int], AuthHeaders]:
    def _auth_headers(user: User | int) -> AuthHeaders:
        if isinstance(user, int):
            token = create_access_token(user)
        else:
            token = create_access_token(user.id, role=user.role)
        return AuthHeaders({"Authorization": f"Bearer {token}"})

    return _auth_headers


@pytest.fixture
def make_amenity(db_session: AsyncSession) -> Callable[..., Any]:
    async def _make_amenity(
        code: str = "wifi",
        name: str | None = None,
        icon: str = "Wifi",
    ) -> Amenity:
        amenity = Amenity(code=code, name=name or code, icon=icon)
        db_session.add(amenity)
        await db_session.commit()
        await db_session.refresh(amenity)
        return amenity

    return _make_amenity


@pytest.fixture
def make_hotel(
    db_session: AsyncSession,
    make_user: Callable[..., Any],
) -> Callable[..., Any]:
    async def _make_hotel(
        owner: User | None = None,
        name: str = "Тестовый отель",
        city: str = "Москва",
        country: str = "Россия",
        address: str = "ул. Тестовая, 1",
        stars: int = 4,
        description: str = "",
        amenities: list[Amenity] | None = None,
    ) -> Hotel:
        hotel_owner = owner or await make_user(role="owner")
        hotel = Hotel(
            owner_id=hotel_owner.id,
            name=name,
            city=city,
            country=country,
            address=address,
            stars=stars,
            description=description,
            amenities=amenities or [],
        )
        db_session.add(hotel)
        await db_session.commit()
        await db_session.refresh(hotel)
        return hotel

    return _make_hotel


@pytest.fixture
def make_room_type(db_session: AsyncSession) -> Callable[..., Any]:
    async def _make_room_type(
        hotel: Hotel,
        name: str = "Стандарт",
        description: str = "",
        capacity: int = 2,
        beds: str = "1 двуспальная кровать",
        size_m2: Decimal | float = Decimal("20.0"),
        price_per_night: Decimal | float = Decimal("5000.00"),
        total_units: int = 5,
        amenities: list[Amenity] | None = None,
    ) -> RoomType:
        room_type = RoomType(
            hotel_id=hotel.id,
            name=name,
            description=description,
            capacity=capacity,
            beds=beds,
            size_m2=Decimal(str(size_m2)),
            price_per_night=Decimal(str(price_per_night)),
            total_units=total_units,
            amenities=amenities or [],
        )
        db_session.add(room_type)
        await db_session.commit()
        await db_session.refresh(room_type)
        return room_type

    return _make_room_type
