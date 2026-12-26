"""Pydantic v2 request/response schemas (mirrors docs/API_CONTRACT.md)."""

from __future__ import annotations

import re
from datetime import UTC, date, datetime
from enum import Enum, IntEnum
from decimal import Decimal, InvalidOperation
from typing import Annotated, Generic, Literal, TypeVar

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    PlainSerializer,
    ValidationInfo,
    field_validator,
    model_validator,
)


def _serialize_utc_datetime(value: datetime) -> str:
    """Serialize datetime as ISO-8601 UTC with trailing Z and second precision."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    else:
        value = value.astimezone(UTC)
    return value.replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")


UTCDateTime = Annotated[
    datetime,
    PlainSerializer(_serialize_utc_datetime, return_type=str, when_used="json"),
]


class ORMModel(BaseModel):
    """Base response model able to read ORM attributes."""

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class UserRole(str, Enum):
    guest = "guest"
    owner = "owner"


Role = UserRole


class BookingStatus(str, Enum):
    confirmed = "confirmed"
    cancelled = "cancelled"


class PromoDiscountType(str, Enum):
    percent = "percent"
    fixed = "fixed"


class HotelSort(str, Enum):
    popular = "popular"
    price_asc = "price_asc"
    price_desc = "price_desc"
    rating_desc = "rating_desc"


class StatsPeriod(IntEnum):
    days_30 = 30
    days_90 = 90
    days_365 = 365


# ---------------------------------------------------------------------------
# Common / auth / users
# ---------------------------------------------------------------------------


class UserOut(ORMModel):
    id: int
    email: str
    full_name: str
    phone: str | None
    role: UserRole
    created_at: UTCDateTime


class RegisterRequest(BaseModel):
    email: EmailStr = Field(max_length=255)
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=200)
    phone: str | None = Field(default=None, max_length=32, pattern=r"^\+?[0-9\s\-()]{7,32}$")
    role: UserRole = UserRole.guest

    @field_validator("email", mode="before")
    @classmethod
    def _normalize_email(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("full_name", mode="before")
    @classmethod
    def _trim_full_name(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("phone", mode="before")
    @classmethod
    def _normalize_phone(cls, value: object) -> object:
        if value is None:
            return None
        if isinstance(value, str):
            cleaned = value.strip()
            return cleaned or None
        return value


class LoginRequest(BaseModel):
    email: EmailStr = Field(max_length=255)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email", mode="before")
    @classmethod
    def _normalize_email(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower()
        return value


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    user: UserOut


class ProfileUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    phone: str | None = Field(default=None, max_length=32, pattern=r"^\+?[0-9\s\-()]{7,32}$")

    @field_validator("full_name", mode="before")
    @classmethod
    def _trim_full_name(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("phone", mode="before")
    @classmethod
    def _normalize_phone(cls, value: object) -> object:
        if value is None:
            return None
        if isinstance(value, str):
            cleaned = value.strip()
            return cleaned or None
        return value


class MessageOut(BaseModel):
    detail: str


# ---------------------------------------------------------------------------
# Meta / amenities / cities
# ---------------------------------------------------------------------------


class AmenityOut(ORMModel):
    id: int
    code: str
    name: str
    icon: str


class CityOut(BaseModel):
    name: str
    country: str
    hotels_count: int


# ---------------------------------------------------------------------------
# Hotels / rooms / photos
# ---------------------------------------------------------------------------


class PhotoOut(ORMModel):
    id: int
    url: str
    alt: str
    position: int


class PhotoInput(BaseModel):
    url: str = Field(min_length=1, max_length=500)
    alt: str = Field(default="", max_length=200)
    position: int | None = Field(default=None, ge=0)

    @field_validator("url")
    @classmethod
    def _validate_url(cls, value: str) -> str:
        if not (value.startswith("http://") or value.startswith("https://")):
            raise ValueError("URL должен начинаться с http:// или https://")
        return value


def _assign_default_photo_positions(photos: list[PhotoInput] | None) -> None:
    if photos is None:
        return
    for index, photo in enumerate(photos):
        if photo.position is None:
            photo.position = index


class RoomTypeOut(BaseModel):
    id: int
    hotel_id: int
    name: str
    description: str
    capacity: int
    beds: str
    size_m2: float
    price_per_night: float
    total_units: int
    amenities: list[str]
    available_units: int
    total_price: float | None
    base_total_price: float | None = None
    average_price_per_night: float | None = None
    has_seasonal_prices: bool = False


class RoomTypeCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=2000)
    capacity: int = Field(ge=1, le=20)
    beds: str = Field(min_length=1, max_length=120)
    size_m2: float = Field(gt=0, le=1000)
    price_per_night: float = Field(ge=0, le=1_000_000)
    total_units: int = Field(ge=1, le=1000)
    amenities: list[str] = Field(default_factory=list)

    @field_validator("name", "beds", mode="before")
    @classmethod
    def _trim_text(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("amenities")
    @classmethod
    def _dedupe_amenities(cls, value: list[str]) -> list[str]:
        result: list[str] = []
        for code in value:
            stripped = code.strip()
            if stripped and stripped not in result:
                result.append(stripped)
        return result


class RoomTypeUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    capacity: int | None = Field(default=None, ge=1, le=20)
    beds: str | None = Field(default=None, min_length=1, max_length=120)
    size_m2: float | None = Field(default=None, gt=0, le=1000)
    price_per_night: float | None = Field(default=None, ge=0, le=1_000_000)
    total_units: int | None = Field(default=None, ge=1, le=1000)
    amenities: list[str] | None = None

    @field_validator("name", "beds", mode="before")
    @classmethod
    def _trim_text(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("amenities")
    @classmethod
    def _dedupe_amenities(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        result: list[str] = []
        for code in value:
            stripped = code.strip()
            if stripped and stripped not in result:
                result.append(stripped)
        return result


class RoomBlockOut(ORMModel):
    id: int
    room_type_id: int
    start_date: date
    end_date: date
    quantity: int
    note: str | None
    created_at: UTCDateTime


class RoomBlockCreateRequest(BaseModel):
    start_date: date
    end_date: date
    quantity: int = Field(ge=1)
    note: str | None = Field(default=None, max_length=255)

    @field_validator("note", mode="before")
    @classmethod
    def _normalize_note(cls, value: object) -> object:
        if value is None:
            return None
        if isinstance(value, str):
            cleaned = value.strip()
            return cleaned or None
        return value

    @model_validator(mode="after")
    def _validate_dates(self) -> "RoomBlockCreateRequest":
        if self.start_date >= self.end_date:
            raise ValueError("Дата начала должна быть раньше даты окончания")
        return self


class HotelSummary(ORMModel):
    id: int
    name: str
    city: str
    country: str
    address: str
    stars: int
    rating: float
    reviews_count: int
    min_price: float
    primary_photo: str | None
    amenity_codes: list[str]
    is_favorite: bool
    available: bool


class HotelDetail(HotelSummary):
    description: str
    photos: list[PhotoOut]
    amenities: list[AmenityOut]
    room_types: list[RoomTypeOut]


class HotelCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    city: str = Field(min_length=1, max_length=120)
    country: str = Field(default="Россия", min_length=1, max_length=100)
    address: str = Field(min_length=1, max_length=255)
    stars: int = Field(ge=1, le=5)
    description: str = Field(default="", max_length=5000)
    amenity_codes: list[str] = Field(default_factory=list)
    photos: list[PhotoInput] = Field(default_factory=list, max_length=20)

    @field_validator("name", "city", "country", "address", mode="before")
    @classmethod
    def _trim_text(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("amenity_codes")
    @classmethod
    def _dedupe_amenity_codes(cls, value: list[str]) -> list[str]:
        result: list[str] = []
        for code in value:
            stripped = code.strip()
            if stripped and stripped not in result:
                result.append(stripped)
        return result

    @model_validator(mode="after")
    def _default_positions(self) -> "HotelCreateRequest":
        _assign_default_photo_positions(self.photos)
        return self


class HotelUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    city: str | None = Field(default=None, min_length=1, max_length=120)
    country: str | None = Field(default=None, min_length=1, max_length=100)
    address: str | None = Field(default=None, min_length=1, max_length=255)
    stars: int | None = Field(default=None, ge=1, le=5)
    description: str | None = Field(default=None, max_length=5000)
    amenity_codes: list[str] | None = None
    photos: list[PhotoInput] | None = Field(default=None, max_length=20)

    @field_validator("name", "city", "country", "address", mode="before")
    @classmethod
    def _trim_text(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("amenity_codes")
    @classmethod
    def _dedupe_amenity_codes(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        result: list[str] = []
        for code in value:
            stripped = code.strip()
            if stripped and stripped not in result:
                result.append(stripped)
        return result

    @model_validator(mode="after")
    def _default_positions(self) -> "HotelUpdateRequest":
        _assign_default_photo_positions(self.photos)
        return self


# ---------------------------------------------------------------------------
# Seasonal prices / promo codes / pricing
# ---------------------------------------------------------------------------


SEASONAL_LABEL_MAX_LENGTH = 120


class SeasonalPriceOut(ORMModel):
    id: int
    room_type_id: int
    start_date: date
    end_date: date
    price_per_night: float
    label: str | None
    created_at: UTCDateTime
    updated_at: UTCDateTime


class SeasonalPriceCreateRequest(BaseModel):
    start_date: date
    end_date: date
    price_per_night: float = Field(ge=0, le=1_000_000)
    label: str | None = Field(default=None, max_length=SEASONAL_LABEL_MAX_LENGTH)

    @field_validator("label", mode="before")
    @classmethod
    def _normalize_label(cls, value: object) -> object:
        if value is None:
            return None
        if isinstance(value, str):
            cleaned = value.strip()
            return cleaned or None
        return value

    @model_validator(mode="after")
    def _validate_dates(self) -> "SeasonalPriceCreateRequest":
        if self.start_date >= self.end_date:
            raise ValueError("Дата начала должна быть раньше даты окончания")
        return self


class SeasonalPriceUpdateRequest(BaseModel):
    start_date: date | None = None
    end_date: date | None = None
    price_per_night: float | None = Field(default=None, ge=0, le=1_000_000)
    label: str | None = Field(default=None, max_length=SEASONAL_LABEL_MAX_LENGTH)

    @field_validator("label", mode="before")
    @classmethod
    def _normalize_label(cls, value: object) -> object:
        if value is None:
            return None
        if isinstance(value, str):
            cleaned = value.strip()
            return cleaned or None
        return value

    @model_validator(mode="after")
    def _validate_dates(self) -> "SeasonalPriceUpdateRequest":
        if (
            self.start_date is not None
            and self.end_date is not None
            and self.start_date >= self.end_date
        ):
            raise ValueError("Дата начала должна быть раньше даты окончания")
        return self


class PromoCodeOut(ORMModel):
    id: int
    hotel_id: int
    code: str
    discount_type: PromoDiscountType
    discount_value: float
    valid_from: date
    valid_until: date
    max_uses: int | None
    used_count: int
    is_active: bool
    created_at: UTCDateTime
    updated_at: UTCDateTime


PROMO_CODE_PATTERN = r"^[A-Z0-9_-]{3,32}$"
PROMO_CODE_ERROR = (
    "Код должен содержать 3–32 символа: латиница A-Z, цифры, дефис или подчёркивание"
)


def _normalize_and_validate_promo_code(value: object) -> object:
    if isinstance(value, str):
        cleaned = value.strip().upper()
        if not re.fullmatch(r"[A-Z0-9_-]{3,32}", cleaned):
            raise ValueError(PROMO_CODE_ERROR)
        return cleaned
    return value


PERCENT_DISCOUNT_ERROR = "Скидка в процентах должна быть больше 0 и не превышать 100"
FIXED_DISCOUNT_ERROR = (
    "Фиксированная скидка должна быть больше 0 и не превышать 1 000 000"
)


def _validate_discount_value_early(value: object, info: ValidationInfo) -> object:
    if value is None:
        return value
    discount_type = info.data.get("discount_type")
    try:
        numeric = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return value
    if discount_type == PromoDiscountType.percent:
        if numeric <= 0 or numeric > 100:
            raise ValueError(PERCENT_DISCOUNT_ERROR)
    elif discount_type == PromoDiscountType.fixed:
        if numeric <= 0 or numeric > 1_000_000:
            raise ValueError(FIXED_DISCOUNT_ERROR)
    return value


class PromoCodeCreateRequest(BaseModel):
    code: str = Field(min_length=3, max_length=32, pattern=PROMO_CODE_PATTERN)
    discount_type: PromoDiscountType
    discount_value: float = Field(gt=0, le=1_000_000)
    valid_from: date
    valid_until: date
    max_uses: int | None = Field(default=None, ge=1)
    is_active: bool = True

    @field_validator("code", mode="before")
    @classmethod
    def _normalize_code(cls, value: object) -> object:
        return _normalize_and_validate_promo_code(value)

    @field_validator("discount_value", mode="before")
    @classmethod
    def _check_discount_value(cls, value: object, info: ValidationInfo) -> object:
        return _validate_discount_value_early(value, info)

    @model_validator(mode="after")
    def _validate_ranges(self) -> "PromoCodeCreateRequest":
        if self.valid_from > self.valid_until:
            raise ValueError("Дата начала действия не может быть позже даты окончания")
        if self.discount_type == PromoDiscountType.percent and self.discount_value > 100:
            raise ValueError("Скидка в процентах должна быть больше 0 и не превышать 100")
        if self.discount_type == PromoDiscountType.fixed and self.discount_value > 1_000_000:
            raise ValueError("Фиксированная скидка должна быть больше 0 и не превышать 1 000 000")
        return self


class PromoCodeUpdateRequest(BaseModel):
    code: str | None = Field(default=None, min_length=3, max_length=32, pattern=PROMO_CODE_PATTERN)
    discount_type: PromoDiscountType | None = None
    discount_value: float | None = Field(default=None, gt=0, le=1_000_000)
    valid_from: date | None = None
    valid_until: date | None = None
    max_uses: int | None = Field(default=None, ge=1)
    is_active: bool | None = None

    @field_validator("code", mode="before")
    @classmethod
    def _normalize_code(cls, value: object) -> object:
        if value is None:
            return None
        return _normalize_and_validate_promo_code(value)

    @field_validator("discount_value", mode="before")
    @classmethod
    def _check_discount_value(cls, value: object, info: ValidationInfo) -> object:
        return _validate_discount_value_early(value, info)

    @model_validator(mode="after")
    def _validate_ranges(self) -> "PromoCodeUpdateRequest":
        if (
            self.valid_from is not None
            and self.valid_until is not None
            and self.valid_from > self.valid_until
        ):
            raise ValueError("Дата начала действия не может быть позже даты окончания")
        if self.discount_type is not None and self.discount_value is not None:
            if (
                self.discount_type == PromoDiscountType.percent
                and self.discount_value > 100
            ):
                raise ValueError(
                    "Скидка в процентах должна быть больше 0 и не превышать 100"
                )
            if (
                self.discount_type == PromoDiscountType.fixed
                and self.discount_value > 1_000_000
            ):
                raise ValueError(
                    "Фиксированная скидка должна быть больше 0 и не превышать 1 000 000"
                )
        return self


class DailyPriceOut(BaseModel):
    date: date
    base_price: float
    price_per_night: float
    seasonal_price_id: int | None
    seasonal_label: str | None


class PromoApplicationOut(BaseModel):
    code: str
    discount_type: PromoDiscountType
    discount_value: float
    discount_amount: float


class PriceQuoteOut(BaseModel):
    room_type_id: int
    check_in: date
    check_out: date
    nights: int
    rooms_count: int
    base_price_per_night: float
    daily_prices: list[DailyPriceOut]
    base_subtotal: float
    subtotal: float
    seasonal_adjustment: float
    promo: PromoApplicationOut | None
    discount_amount: float
    total_price: float


# ---------------------------------------------------------------------------
# Reviews
# ---------------------------------------------------------------------------


class ReviewUserOut(ORMModel):
    id: int
    full_name: str


class ReviewCreateRequest(BaseModel):
    booking_id: int = Field(gt=0)
    rating: int = Field(ge=1, le=10)
    comment: str = Field(min_length=1, max_length=2000)

    @field_validator("comment", mode="before")
    @classmethod
    def _trim_comment(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value


class ReviewOut(ORMModel):
    id: int
    hotel_id: int
    user: ReviewUserOut
    rating: int
    comment: str
    created_at: UTCDateTime


# ---------------------------------------------------------------------------
# Bookings
# ---------------------------------------------------------------------------


class FavoriteState(BaseModel):
    hotel_id: int
    is_favorite: bool = True


class BookingCreateRequest(BaseModel):
    room_type_id: int = Field(gt=0)
    check_in: date
    check_out: date
    guests: int = Field(ge=1)
    rooms_count: int = Field(default=1, ge=1)
    promo_code: str | None = Field(default=None, max_length=32)

    @field_validator("promo_code", mode="before")
    @classmethod
    def _normalize_promo_code(cls, value: object) -> object:
        if value is None:
            return None
        if isinstance(value, str):
            cleaned = value.strip().upper()
            return cleaned or None
        return value

    @model_validator(mode="after")
    def _validate_dates(self) -> "BookingCreateRequest":
        if self.check_in >= self.check_out:
            raise ValueError("Дата заезда должна быть раньше даты выезда")
        return self


class BookingHotelInfo(ORMModel):
    id: int
    name: str
    city: str
    address: str
    primary_photo: str | None


class BookingRoomTypeInfo(ORMModel):
    id: int
    name: str
    capacity: int
    beds: str


class BookingOut(ORMModel):
    id: int
    code: str
    status: BookingStatus
    hotel: BookingHotelInfo
    room_type: BookingRoomTypeInfo
    check_in: date
    check_out: date
    nights: int
    guests: int
    rooms_count: int
    price_per_night: float
    total_price: float
    created_at: UTCDateTime
    cancelled_at: UTCDateTime | None
    review_id: int | None
    can_review: bool
    base_subtotal: float = 0.0
    subtotal: float = 0.0
    discount_amount: float = 0.0
    promo_code: str | None = None
    daily_prices: list[DailyPriceOut] = Field(default_factory=list)

    @field_validator("daily_prices", mode="before")
    @classmethod
    def _normalize_daily_prices(cls, value: object) -> object:
        if value is None:
            return []
        return value


class OwnerGuestInfo(ORMModel):
    id: int
    full_name: str
    email: str
    phone: str | None


class OwnerBookingOut(BookingOut):
    hotel_id: int
    room_type_id: int
    guest: OwnerGuestInfo


class OwnerBookingUpdateRequest(BaseModel):
    status: Literal["cancelled"]


# ---------------------------------------------------------------------------
# Owner dashboard / hotel summaries
# ---------------------------------------------------------------------------


class OwnerHotelSummary(BaseModel):
    id: int
    name: str
    city: str
    country: str
    address: str
    stars: int
    rating: float
    reviews_count: int
    min_price: float
    primary_photo: str | None
    room_types_count: int
    total_units: int
    active_bookings_count: int
    created_at: UTCDateTime


class RevenueByDay(BaseModel):
    date: date
    revenue: float


class BookingsByStatus(BaseModel):
    status: BookingStatus
    count: int


class OccupancyByHotel(BaseModel):
    hotel_id: int
    hotel_name: str
    occupancy_rate: float
    revenue: float
    bookings_count: int


class TopRoom(BaseModel):
    room_id: int
    room_name: str
    hotel_name: str
    bookings_count: int
    revenue: float


class OwnerStatsResponse(BaseModel):
    period_days: int
    from_date: date
    to_date: date
    total_revenue: float
    revenue_this_month: float
    bookings_count: int
    active_bookings_count: int
    cancelled_bookings_count: int
    occupancy_rate: float
    average_rating: float
    hotels_count: int
    rooms_count: int
    revenue_by_day: list[RevenueByDay]
    bookings_by_status: list[BookingsByStatus]
    occupancy_by_hotel: list[OccupancyByHotel]
    top_rooms: list[TopRoom]
    gross_revenue: float = 0.0
    discounts_total: float = 0.0
    bookings_with_promo_count: int = 0


# ---------------------------------------------------------------------------
# Pagination envelopes
# ---------------------------------------------------------------------------

T = TypeVar("T")


class Paginated(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
    pages: int


class HotelSearchResponse(Paginated[HotelSummary]):
    pass



class ReviewPage(Paginated[ReviewOut]):
    pass


class OwnerBookingPage(Paginated[OwnerBookingOut]):
    pass


# ---------------------------------------------------------------------------
# Aliases matching docs/API_CONTRACT.md naming for convenience
# ---------------------------------------------------------------------------

AuthResponse = TokenResponse
User = UserOut
UserUpdateRequest = ProfileUpdateRequest
Amenity = AmenityOut
City = CityOut
Photo = PhotoOut
Review = ReviewOut
ReviewUser = ReviewUserOut
Booking = BookingOut
OwnerBooking = OwnerBookingOut
OwnerHotelCreateRequest = HotelCreateRequest
OwnerHotelUpdateRequest = HotelUpdateRequest
OwnerStats = OwnerStatsResponse
SeasonalPrice = SeasonalPriceOut
PromoCode = PromoCodeOut
DailyPrice = DailyPriceOut
PromoApplication = PromoApplicationOut
PriceQuote = PriceQuoteOut
