"""SQLAlchemy 2 ORM models for StayHub (mirrors docs/DATA_MODEL.md)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Table,
    Text,
    UniqueConstraint,
    func,
    text,
    true,
)
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def utcnow() -> datetime:
    """Current timezone-aware UTC datetime."""
    return datetime.now(UTC)


# Portable Enum: native PostgreSQL enum type, VARCHAR + CHECK on SQLite.
USER_ROLE_ENUM = SAEnum(
    "guest",
    "owner",
    name="user_role",
    native_enum=True,
    create_constraint=True,
    validate_strings=True,
)
BOOKING_STATUS_ENUM = SAEnum(
    "confirmed",
    "cancelled",
    name="booking_status",
    native_enum=True,
    create_constraint=True,
    validate_strings=True,
)
PROMO_DISCOUNT_TYPE_ENUM = SAEnum(
    "percent",
    "fixed",
    name="promo_discount_type",
    native_enum=True,
    create_constraint=True,
    validate_strings=True,
)


hotel_amenities = Table(
    "hotel_amenities",
    Base.metadata,
    Column(
        "hotel_id",
        Integer,
        ForeignKey("hotels.id", name="fk_hotel_amenities_hotel_id_hotels", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "amenity_id",
        Integer,
        ForeignKey(
            "amenities.id", name="fk_hotel_amenities_amenity_id_amenities", ondelete="CASCADE"
        ),
        primary_key=True,
    ),
    Index("ix_hotel_amenities_amenity_id", "amenity_id"),
)

room_type_amenities = Table(
    "room_type_amenities",
    Base.metadata,
    Column(
        "room_type_id",
        Integer,
        ForeignKey(
            "room_types.id", name="fk_room_type_amenities_room_type_id_room_types", ondelete="CASCADE"
        ),
        primary_key=True,
    ),
    Column(
        "amenity_id",
        Integer,
        ForeignKey(
            "amenities.id",
            name="fk_room_type_amenities_amenity_id_amenities",
            ondelete="CASCADE",
        ),
        primary_key=True,
    ),
    Index("ix_room_type_amenities_amenity_id", "amenity_id"),
)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("email", name="uq_users_email"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    role: Mapped[str] = mapped_column(
        USER_ROLE_ENUM,
        nullable=False,
        default="guest",
        server_default="guest",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
        server_default=func.now(),
    )

    hotels: Mapped[list["Hotel"]] = relationship(
        "Hotel",
        back_populates="owner",
        passive_deletes=True,
        lazy="selectin",
    )
    bookings: Mapped[list["Booking"]] = relationship(
        "Booking",
        back_populates="user",
        passive_deletes=True,
        lazy="selectin",
    )
    reviews: Mapped[list["Review"]] = relationship(
        "Review",
        back_populates="user",
        passive_deletes=True,
        lazy="selectin",
    )
    favorites: Mapped[list["Favorite"]] = relationship(
        "Favorite",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="selectin",
    )


class Amenity(Base):
    __tablename__ = "amenities"
    __table_args__ = (UniqueConstraint("code", name="uq_amenities_code"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(50), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    icon: Mapped[str] = mapped_column(String(50), nullable=False)

    hotels: Mapped[list["Hotel"]] = relationship(
        "Hotel",
        secondary=hotel_amenities,
        back_populates="amenities",
        lazy="selectin",
    )
    room_types: Mapped[list["RoomType"]] = relationship(
        "RoomType",
        secondary=room_type_amenities,
        back_populates="amenities",
        lazy="selectin",
    )


class Hotel(Base):
    __tablename__ = "hotels"
    __table_args__ = (
        CheckConstraint("stars BETWEEN 1 AND 5", name="ck_hotels_stars"),
        CheckConstraint("rating >= 0 AND rating <= 10", name="ck_hotels_rating"),
        CheckConstraint("reviews_count >= 0", name="ck_hotels_reviews_count"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", name="fk_hotels_owner_id_users", ondelete="RESTRICT"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    city: Mapped[str] = mapped_column(String(120), nullable=False)
    country: Mapped[str] = mapped_column(
        String(100), nullable=False, default="Россия", server_default="Россия"
    )
    address: Mapped[str] = mapped_column(String(255), nullable=False)
    stars: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    rating: Mapped[Decimal] = mapped_column(
        Numeric(3, 1), nullable=False, default=Decimal("0.0"), server_default=text("0.0")
    )
    reviews_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    description: Mapped[str] = mapped_column(
        Text, nullable=False, default="", server_default=text("''")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
        server_default=func.now(),
    )

    owner: Mapped["User"] = relationship("User", back_populates="hotels", lazy="selectin")
    photos: Mapped[list["HotelPhoto"]] = relationship(
        "HotelPhoto",
        back_populates="hotel",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="HotelPhoto.position, HotelPhoto.id",
        lazy="selectin",
    )
    amenities: Mapped[list["Amenity"]] = relationship(
        "Amenity",
        secondary=hotel_amenities,
        back_populates="hotels",
        lazy="selectin",
    )
    room_types: Mapped[list["RoomType"]] = relationship(
        "RoomType",
        back_populates="hotel",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="RoomType.price_per_night, RoomType.id",
        lazy="selectin",
    )
    bookings: Mapped[list["Booking"]] = relationship(
        "Booking",
        back_populates="hotel",
        passive_deletes=True,
        lazy="selectin",
    )
    reviews: Mapped[list["Review"]] = relationship(
        "Review",
        back_populates="hotel",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="selectin",
    )
    favorites: Mapped[list["Favorite"]] = relationship(
        "Favorite",
        back_populates="hotel",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="selectin",
    )
    promo_codes: Mapped[list["PromoCode"]] = relationship(
        "PromoCode",
        back_populates="hotel",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="selectin",
    )

    @property
    def primary_photo(self) -> str | None:
        """URL of the first photo ordered by (position, id), or None."""
        if not self.photos:
            return None
        first = min(self.photos, key=lambda photo: (photo.position, photo.id))
        return first.url

    @property
    def amenity_codes(self) -> list[str]:
        """Sorted amenity codes for HotelSummary/HotelDetail serialization."""
        return sorted(amenity.code for amenity in self.amenities)


Index("ix_hotels_owner_id", Hotel.owner_id)
Index("ix_hotels_city_lower", func.lower(Hotel.city))
Index("ix_hotels_rating", Hotel.rating.desc())
Index("ix_hotels_city_rating", func.lower(Hotel.city), Hotel.rating.desc())


class HotelPhoto(Base):
    __tablename__ = "hotel_photos"
    __table_args__ = (CheckConstraint("position >= 0", name="ck_hotel_photos_position"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    hotel_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("hotels.id", name="fk_hotel_photos_hotel_id_hotels", ondelete="CASCADE"),
        nullable=False,
    )
    url: Mapped[str] = mapped_column(String(500), nullable=False)
    alt: Mapped[str] = mapped_column(String(200), nullable=False, default="", server_default=text("''"))
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        server_default=func.now(),
    )

    hotel: Mapped["Hotel"] = relationship("Hotel", back_populates="photos", lazy="selectin")


Index(
    "ix_hotel_photos_hotel_position",
    HotelPhoto.hotel_id,
    HotelPhoto.position,
    HotelPhoto.id,
)


class RoomType(Base):
    __tablename__ = "room_types"
    __table_args__ = (
        CheckConstraint("capacity BETWEEN 1 AND 20", name="ck_room_types_capacity"),
        CheckConstraint("size_m2 > 0 AND size_m2 <= 1000", name="ck_room_types_size_m2"),
        CheckConstraint(
            "price_per_night >= 0 AND price_per_night <= 1000000",
            name="ck_room_types_price_per_night",
        ),
        CheckConstraint("total_units BETWEEN 1 AND 1000", name="ck_room_types_total_units"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    hotel_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("hotels.id", name="fk_room_types_hotel_id_hotels", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(
        Text, nullable=False, default="", server_default=text("''")
    )
    capacity: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    beds: Mapped[str] = mapped_column(String(120), nullable=False)
    size_m2: Mapped[Decimal] = mapped_column(Numeric(6, 1), nullable=False)
    price_per_night: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    total_units: Mapped[int] = mapped_column(Integer, nullable=False)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
        server_default=func.now(),
    )

    hotel: Mapped["Hotel"] = relationship("Hotel", back_populates="room_types", lazy="selectin")
    amenities: Mapped[list["Amenity"]] = relationship(
        "Amenity",
        secondary=room_type_amenities,
        back_populates="room_types",
        lazy="selectin",
    )
    bookings: Mapped[list["Booking"]] = relationship(
        "Booking",
        back_populates="room_type",
        passive_deletes=True,
        lazy="selectin",
    )
    blocks: Mapped[list["RoomBlock"]] = relationship(
        "RoomBlock",
        back_populates="room_type",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="selectin",
    )
    seasonal_prices: Mapped[list["SeasonalPrice"]] = relationship(
        "SeasonalPrice",
        back_populates="room_type",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="SeasonalPrice.start_date, SeasonalPrice.id",
        lazy="selectin",
    )


Index("ix_room_types_hotel_id", RoomType.hotel_id)
Index("ix_room_types_hotel_price", RoomType.hotel_id, RoomType.price_per_night)


class Booking(Base):
    __tablename__ = "bookings"
    __table_args__ = (
        UniqueConstraint("code", name="uq_bookings_code"),
        CheckConstraint("check_in < check_out", name="ck_bookings_dates"),
        CheckConstraint("nights >= 1", name="ck_bookings_nights_positive"),
        CheckConstraint("guests >= 1", name="ck_bookings_guests"),
        CheckConstraint("rooms_count >= 1", name="ck_bookings_rooms_count"),
        CheckConstraint("price_per_night >= 0", name="ck_bookings_price_per_night"),
        CheckConstraint("total_price >= 0", name="ck_bookings_total_price"),
        CheckConstraint("base_subtotal >= 0", name="ck_bookings_base_subtotal"),
        CheckConstraint("subtotal >= 0", name="ck_bookings_subtotal"),
        CheckConstraint(
            "discount_amount >= 0 AND discount_amount <= subtotal",
            name="ck_bookings_discount_amount",
        ),
        CheckConstraint("discount_amount <= subtotal", name="ck_bookings_discount_range"),
        CheckConstraint(
            "(status = 'cancelled' AND cancelled_at IS NOT NULL) OR "
            "(status = 'confirmed' AND cancelled_at IS NULL)",
            name="ck_bookings_cancel",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(20), nullable=False)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", name="fk_bookings_user_id_users", ondelete="RESTRICT"),
        nullable=False,
    )
    hotel_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("hotels.id", name="fk_bookings_hotel_id_hotels", ondelete="RESTRICT"),
        nullable=False,
    )
    room_type_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("room_types.id", name="fk_bookings_room_type_id_room_types", ondelete="RESTRICT"),
        nullable=False,
    )
    check_in: Mapped[date] = mapped_column(Date, nullable=False)
    check_out: Mapped[date] = mapped_column(Date, nullable=False)
    nights: Mapped[int] = mapped_column(Integer, nullable=False)
    guests: Mapped[int] = mapped_column(Integer, nullable=False)
    rooms_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default="1"
    )
    price_per_night: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    base_subtotal: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00"), server_default="0"
    )
    subtotal: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00"), server_default="0"
    )
    discount_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00"), server_default="0"
    )
    total_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    promo_code_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey(
            "promo_codes.id",
            name="fk_bookings_promo_code_id_promo_codes",
            ondelete="SET NULL",
        ),
        nullable=True,
    )
    promo_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    daily_prices: Mapped[list[dict] | None] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"), nullable=True
    )
    status: Mapped[str] = mapped_column(
        BOOKING_STATUS_ENUM,
        nullable=False,
        default="confirmed",
        server_default="confirmed",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
        server_default=func.now(),
    )
    cancelled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    user: Mapped["User"] = relationship("User", back_populates="bookings", lazy="selectin")
    hotel: Mapped["Hotel"] = relationship("Hotel", back_populates="bookings", lazy="selectin")
    room_type: Mapped["RoomType"] = relationship(
        "RoomType", back_populates="bookings", lazy="selectin"
    )
    review: Mapped[Optional["Review"]] = relationship(  # noqa: UP045
        "Review",
        back_populates="booking",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="selectin",
    )
    promo_code_ref: Mapped["PromoCode | None"] = relationship(
        "PromoCode",
        back_populates="bookings",
        foreign_keys=[promo_code_id],
    )

    @property
    def review_id(self) -> int | None:
        """Computed from the 0/1 review relation; not stored in bookings."""
        return self.review.id if self.review is not None else None

    @property
    def can_review(self) -> bool:
        """True when the stay is finished, confirmed and not yet reviewed."""
        today_utc = datetime.now(UTC).date()
        return (
            self.status == "confirmed"
            and self.check_out <= today_utc
            and self.review is None
        )

    @property
    def guest(self) -> "User":
        """Alias for the booking user used by OwnerBooking serialization."""
        return self.user


Index(
    "ix_bookings_user_created",
    Booking.user_id,
    Booking.created_at.desc(),
    Booking.id.desc(),
)
Index(
    "ix_bookings_hotel_created",
    Booking.hotel_id,
    Booking.created_at.desc(),
    Booking.id.desc(),
)
Index(
    "ix_bookings_room_dates_confirmed",
    Booking.room_type_id,
    Booking.check_in,
    Booking.check_out,
    postgresql_where=text("status = 'confirmed'"),
    sqlite_where=text("status = 'confirmed'"),
)
Index("ix_bookings_hotel_status", Booking.hotel_id, Booking.status)
Index("ix_bookings_created_at", Booking.created_at)


class Review(Base):
    __tablename__ = "reviews"
    __table_args__ = (
        UniqueConstraint("booking_id", name="uq_reviews_booking_id"),
        CheckConstraint("rating BETWEEN 1 AND 10", name="ck_reviews_rating"),
        CheckConstraint(
            "length(trim(comment)) > 0 AND length(comment) <= 2000",
            name="ck_reviews_comment",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    booking_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("bookings.id", name="fk_reviews_booking_id_bookings", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", name="fk_reviews_user_id_users", ondelete="RESTRICT"),
        nullable=False,
    )
    hotel_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("hotels.id", name="fk_reviews_hotel_id_hotels", ondelete="CASCADE"),
        nullable=False,
    )
    rating: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    comment: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
        server_default=func.now(),
    )

    booking: Mapped["Booking"] = relationship("Booking", back_populates="review", lazy="selectin")
    user: Mapped["User"] = relationship("User", back_populates="reviews", lazy="selectin")
    hotel: Mapped["Hotel"] = relationship("Hotel", back_populates="reviews", lazy="selectin")


Index(
    "ix_reviews_hotel_created",
    Review.hotel_id,
    Review.created_at.desc(),
    Review.id.desc(),
)
Index("ix_reviews_user_id", Review.user_id)


class Favorite(Base):
    __tablename__ = "favorites"

    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", name="fk_favorites_user_id_users", ondelete="CASCADE"),
        primary_key=True,
    )
    hotel_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("hotels.id", name="fk_favorites_hotel_id_hotels", ondelete="CASCADE"),
        primary_key=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        server_default=func.now(),
    )

    user: Mapped["User"] = relationship("User", back_populates="favorites", lazy="selectin")
    hotel: Mapped["Hotel"] = relationship("Hotel", back_populates="favorites", lazy="selectin")


Index(
    "ix_favorites_user_created",
    Favorite.user_id,
    Favorite.created_at.desc(),
    Favorite.hotel_id.asc(),
)
Index("ix_favorites_hotel_id", Favorite.hotel_id)


class RoomBlock(Base):
    __tablename__ = "room_blocks"
    __table_args__ = (
        CheckConstraint("start_date < end_date", name="ck_room_blocks_dates"),
        CheckConstraint("quantity >= 1", name="ck_room_blocks_quantity"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    room_type_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("room_types.id", name="fk_room_blocks_room_type_id_room_types", ondelete="CASCADE"),
        nullable=False,
    )
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    note: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        server_default=func.now(),
    )

    room_type: Mapped["RoomType"] = relationship(
        "RoomType", back_populates="blocks", lazy="selectin"
    )


Index("ix_room_blocks_room_dates", RoomBlock.room_type_id, RoomBlock.start_date, RoomBlock.end_date)


class SeasonalPrice(Base):
    __tablename__ = "seasonal_prices"
    __table_args__ = (
        CheckConstraint("start_date < end_date", name="ck_seasonal_prices_dates"),
        CheckConstraint(
            "price_per_night >= 0 AND price_per_night <= 1000000",
            name="ck_seasonal_prices_price_per_night",
        ),
        Index("ix_seasonal_prices_room_dates", "room_type_id", "start_date", "end_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    room_type_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey(
            "room_types.id",
            name="fk_seasonal_prices_room_type_id_room_types",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    price_per_night: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    label: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
        server_default=func.now(),
    )

    room_type: Mapped["RoomType"] = relationship(
        "RoomType", back_populates="seasonal_prices", lazy="selectin"
    )


class PromoCode(Base):
    __tablename__ = "promo_codes"
    __table_args__ = (
        UniqueConstraint("code", name="uq_promo_codes_code"),
        CheckConstraint("discount_value > 0", name="ck_promo_codes_discount_value_positive"),
        CheckConstraint(
            "discount_type <> 'percent' OR discount_value <= 100",
            name="ck_promo_codes_percent_range",
        ),
        CheckConstraint(
            "discount_type <> 'fixed' OR discount_value <= 1000000",
            name="ck_promo_codes_fixed_max",
        ),
        CheckConstraint("valid_from <= valid_until", name="ck_promo_codes_valid_range"),
        CheckConstraint("max_uses IS NULL OR max_uses >= 1", name="ck_promo_codes_max_uses"),
        CheckConstraint("used_count >= 0", name="ck_promo_codes_used_count"),
        Index("ix_promo_codes_hotel_id", "hotel_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    hotel_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("hotels.id", name="fk_promo_codes_hotel_id_hotels", ondelete="CASCADE"),
        nullable=False,
    )
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    discount_type: Mapped[str] = mapped_column(PROMO_DISCOUNT_TYPE_ENUM, nullable=False)
    discount_value: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    valid_from: Mapped[date] = mapped_column(Date, nullable=False)
    valid_until: Mapped[date] = mapped_column(Date, nullable=False)
    max_uses: Mapped[int | None] = mapped_column(Integer, nullable=True)
    used_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
        server_default=func.now(),
    )

    hotel: Mapped["Hotel"] = relationship("Hotel", back_populates="promo_codes", lazy="selectin")
    bookings: Mapped[list["Booking"]] = relationship(
        "Booking",
        back_populates="promo_code_ref",
        foreign_keys="Booking.promo_code_id",
        passive_deletes=True,
    )
