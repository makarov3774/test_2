"""Authentication, user profile and favorites business logic."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..models import Favorite, Hotel, Review, User, utcnow
from ..schemas import (
    HotelSummary,
    ProfileUpdateRequest,
    RegisterRequest,
    TokenResponse,
    UserOut,
    UserRole,
)
from ..security import create_access_token, hash_password, verify_password

EMAIL_ALREADY_REGISTERED = "Пользователь с таким email уже зарегистрирован"
INVALID_CREDENTIALS = "Неверный email или пароль"
HOTEL_NOT_FOUND = "Отель не найден"


def normalize_email(email: str) -> str:
    """Normalize an email address the same way for registration and login."""
    return email.strip().lower()


def normalize_phone(phone: str | None) -> str | None:
    """Trim a phone number, treating blank strings as NULL."""
    if phone is None:
        return None
    cleaned = phone.strip()
    return cleaned or None


def build_token_response(user: User) -> TokenResponse:
    """Build the auth response with a fresh access token and public user data."""
    token = create_access_token(user.id, role=user.role)
    return TokenResponse(
        access_token=token,
        token_type="bearer",
        user=UserOut.model_validate(user),
    )


async def register_user(session: AsyncSession, payload: RegisterRequest) -> User:
    """Create a new user with a normalized email and hashed password."""
    email = normalize_email(str(payload.email))
    existing_id = await session.scalar(select(User.id).where(User.email == email))
    if existing_id is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=EMAIL_ALREADY_REGISTERED,
        )

    role = payload.role.value if isinstance(payload.role, UserRole) else str(payload.role)
    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        phone=normalize_phone(payload.phone),
        role=role,
    )
    session.add(user)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=EMAIL_ALREADY_REGISTERED,
        ) from exc

    await session.refresh(user)
    return user


async def authenticate_user(session: AsyncSession, email: str, password: str) -> User:
    """Return the user for valid credentials or raise the same 401 for any failure."""
    normalized = normalize_email(email)
    user = await session.scalar(select(User).where(User.email == normalized))
    if user is None or not verify_password(password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=INVALID_CREDENTIALS,
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


async def update_profile(
    session: AsyncSession,
    user: User,
    payload: ProfileUpdateRequest,
) -> User:
    """Partially update only full_name and phone on the current user."""
    fields = payload.model_fields_set
    changed = False

    if "full_name" in fields:
        full_name = payload.full_name
        if full_name is None or not full_name.strip():
            raise HTTPException(
                status_code=422,
                detail="Поле full_name не может быть пустым",
            )
        cleaned_name = full_name.strip()
        if user.full_name != cleaned_name:
            user.full_name = cleaned_name
            changed = True

    if "phone" in fields:
        cleaned_phone = normalize_phone(payload.phone)
        if user.phone != cleaned_phone:
            user.phone = cleaned_phone
            changed = True

    if changed:
        user.updated_at = utcnow()
        try:
            await session.commit()
        except IntegrityError as exc:
            await session.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Не удалось обновить профиль",
            ) from exc
        await session.refresh(user)

    return user


def build_hotel_summary_for_favorites(
    hotel: Hotel,
    *,
    is_favorite: bool = True,
) -> HotelSummary:
    """Build a HotelSummary (no dates) from an eagerly loaded Hotel."""
    reviews: list[Review] = hotel.reviews
    if reviews:
        average = sum(Decimal(review.rating) for review in reviews) / Decimal(len(reviews))
        rating = float(average.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
    else:
        rating = 0.0

    active_prices = [
        Decimal(room_type.price_per_night)
        for room_type in hotel.room_types
        if room_type.deleted_at is None
    ]
    if active_prices:
        min_price = float(
            min(active_prices).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        )
    else:
        min_price = 0.0

    photos = sorted(hotel.photos, key=lambda photo: (photo.position, photo.id))
    primary_photo = photos[0].url if photos else None

    amenity_codes = sorted(amenity.code for amenity in hotel.amenities)

    return HotelSummary(
        id=hotel.id,
        name=hotel.name,
        city=hotel.city,
        country=hotel.country,
        address=hotel.address,
        stars=hotel.stars,
        rating=rating,
        reviews_count=len(reviews),
        min_price=min_price,
        primary_photo=primary_photo,
        amenity_codes=amenity_codes,
        is_favorite=is_favorite,
        available=True,
    )


async def list_favorites(session: AsyncSession, user_id: int) -> list[HotelSummary]:
    """List the user's favorite hotels, newest favorites first."""
    result = await session.execute(
        select(Hotel)
        .join(Favorite, Favorite.hotel_id == Hotel.id)
        .where(Favorite.user_id == user_id)
        .order_by(Favorite.created_at.desc(), Hotel.id.asc())
        .options(
            selectinload(Hotel.photos),
            selectinload(Hotel.amenities),
            selectinload(Hotel.room_types),
            selectinload(Hotel.reviews),
        )
    )
    hotels = result.scalars().unique().all()
    return [build_hotel_summary_for_favorites(hotel, is_favorite=True) for hotel in hotels]


async def list_favorite_ids(session: AsyncSession, user_id: int) -> list[int]:
    """List favorite hotel ids for the user sorted ascending."""
    result = await session.execute(
        select(Favorite.hotel_id)
        .join(Hotel, Hotel.id == Favorite.hotel_id)
        .where(Favorite.user_id == user_id)
        .order_by(Favorite.hotel_id.asc())
    )
    return list(result.scalars().all())


async def add_favorite(
    session: AsyncSession,
    user_id: int,
    hotel_id: int,
) -> bool:
    """Idempotently add a hotel to favorites; return True if newly inserted."""
    hotel_exists = await session.scalar(select(Hotel.id).where(Hotel.id == hotel_id))
    if hotel_exists is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=HOTEL_NOT_FOUND,
        )

    existing = await session.get(
        Favorite, {"user_id": user_id, "hotel_id": hotel_id}
    )
    if existing is not None:
        return False

    session.add(Favorite(user_id=user_id, hotel_id=hotel_id))
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        # A concurrent request may have inserted the same favorite (PK conflict).
        still_exists = await session.scalar(select(Hotel.id).where(Hotel.id == hotel_id))
        if still_exists is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=HOTEL_NOT_FOUND,
            )
        return False
    return True


async def remove_favorite(
    session: AsyncSession,
    user_id: int,
    hotel_id: int,
) -> None:
    """Idempotently remove a hotel from favorites."""
    hotel_exists = await session.scalar(select(Hotel.id).where(Hotel.id == hotel_id))
    if hotel_exists is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=HOTEL_NOT_FOUND,
        )

    favorite = await session.get(
        Favorite, {"user_id": user_id, "hotel_id": hotel_id}
    )
    if favorite is None:
        return

    await session.delete(favorite)
    await session.commit()


__all__ = [
    "add_favorite",
    "authenticate_user",
    "build_hotel_summary_for_favorites",
    "build_token_response",
    "list_favorite_ids",
    "list_favorites",
    "normalize_email",
    "normalize_phone",
    "register_user",
    "remove_favorite",
    "update_profile",
]
