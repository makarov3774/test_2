"""Initial StayHub schema.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-26

"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import context, op

revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _is_postgres() -> bool:
    return context.get_context().dialect.name == "postgresql"


def _id_column() -> sa.Column:
    if _is_postgres():
        return sa.Column("id", sa.Integer(), sa.Identity(always=False), nullable=False)
    return sa.Column("id", sa.Integer(), nullable=False)


def _timestamps(with_updated: bool = True) -> list[sa.Column]:
    columns = [
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        )
    ]
    if with_updated:
        columns.append(
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            )
        )
    return columns


def upgrade() -> None:
    is_pg = _is_postgres()
    bind = op.get_bind()

    if is_pg:
        user_role_type = postgresql.ENUM("guest", "owner", name="user_role", create_type=False)
        booking_status_type = postgresql.ENUM(
            "confirmed", "cancelled", name="booking_status", create_type=False
        )
        user_role_type.create(bind, checkfirst=True)
        booking_status_type.create(bind, checkfirst=True)
    else:
        user_role_type = sa.Enum(
            "guest",
            "owner",
            name="user_role",
            native_enum=False,
            create_constraint=True,
            validate_strings=True,
        )
        booking_status_type = sa.Enum(
            "confirmed",
            "cancelled",
            name="booking_status",
            native_enum=False,
            create_constraint=True,
            validate_strings=True,
        )

    op.create_table(
        "users",
        _id_column(),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=200), nullable=False),
        sa.Column("phone", sa.String(length=32), nullable=True),
        sa.Column("role", user_role_type, nullable=False, server_default=sa.text("'guest'")),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )

    op.create_table(
        "amenities",
        _id_column(),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("icon", sa.String(length=50), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_amenities"),
        sa.UniqueConstraint("code", name="uq_amenities_code"),
    )

    op.create_table(
        "hotels",
        _id_column(),
        sa.Column("owner_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("city", sa.String(length=120), nullable=False),
        sa.Column(
            "country", sa.String(length=100), nullable=False, server_default=sa.text("'Россия'")
        ),
        sa.Column("address", sa.String(length=255), nullable=False),
        sa.Column("stars", sa.SmallInteger(), nullable=False),
        sa.Column(
            "rating", sa.Numeric(3, 1), nullable=False, server_default=sa.text("0.0")
        ),
        sa.Column("reviews_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column(
            "description", sa.Text(), nullable=False, server_default=sa.text("''")
        ),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_hotels"),
        sa.ForeignKeyConstraint(
            ["owner_id"],
            ["users.id"],
            name="fk_hotels_owner_id_users",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("stars BETWEEN 1 AND 5", name="ck_hotels_stars"),
        sa.CheckConstraint("rating >= 0 AND rating <= 10", name="ck_hotels_rating"),
        sa.CheckConstraint("reviews_count >= 0", name="ck_hotels_reviews_count"),
    )

    op.create_table(
        "hotel_photos",
        _id_column(),
        sa.Column("hotel_id", sa.Integer(), nullable=False),
        sa.Column("url", sa.String(length=500), nullable=False),
        sa.Column("alt", sa.String(length=200), nullable=False, server_default=sa.text("''")),
        sa.Column("position", sa.Integer(), nullable=False, server_default=sa.text("0")),
        *_timestamps(with_updated=False),
        sa.PrimaryKeyConstraint("id", name="pk_hotel_photos"),
        sa.ForeignKeyConstraint(
            ["hotel_id"],
            ["hotels.id"],
            name="fk_hotel_photos_hotel_id_hotels",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint("position >= 0", name="ck_hotel_photos_position"),
    )

    op.create_table(
        "hotel_amenities",
        sa.Column("hotel_id", sa.Integer(), nullable=False),
        sa.Column("amenity_id", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("hotel_id", "amenity_id", name="pk_hotel_amenities"),
        sa.ForeignKeyConstraint(
            ["hotel_id"],
            ["hotels.id"],
            name="fk_hotel_amenities_hotel_id_hotels",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["amenity_id"],
            ["amenities.id"],
            name="fk_hotel_amenities_amenity_id_amenities",
            ondelete="CASCADE",
        ),
    )

    op.create_table(
        "room_types",
        _id_column(),
        sa.Column("hotel_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column(
            "description", sa.Text(), nullable=False, server_default=sa.text("''")
        ),
        sa.Column("capacity", sa.SmallInteger(), nullable=False),
        sa.Column("beds", sa.String(length=120), nullable=False),
        sa.Column("size_m2", sa.Numeric(6, 1), nullable=False),
        sa.Column("price_per_night", sa.Numeric(10, 2), nullable=False),
        sa.Column("total_units", sa.Integer(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_room_types"),
        sa.ForeignKeyConstraint(
            ["hotel_id"],
            ["hotels.id"],
            name="fk_room_types_hotel_id_hotels",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint("capacity BETWEEN 1 AND 20", name="ck_room_types_capacity"),
        sa.CheckConstraint(
            "size_m2 > 0 AND size_m2 <= 1000", name="ck_room_types_size_m2"
        ),
        sa.CheckConstraint(
            "price_per_night >= 0 AND price_per_night <= 1000000",
            name="ck_room_types_price_per_night",
        ),
        sa.CheckConstraint(
            "total_units BETWEEN 1 AND 1000", name="ck_room_types_total_units"
        ),
    )

    op.create_table(
        "room_type_amenities",
        sa.Column("room_type_id", sa.Integer(), nullable=False),
        sa.Column("amenity_id", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint(
            "room_type_id", "amenity_id", name="pk_room_type_amenities"
        ),
        sa.ForeignKeyConstraint(
            ["room_type_id"],
            ["room_types.id"],
            name="fk_room_type_amenities_room_type_id_room_types",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["amenity_id"],
            ["amenities.id"],
            name="fk_room_type_amenities_amenity_id_amenities",
            ondelete="CASCADE",
        ),
    )

    booking_constraints: list[sa.Constraint] = [
        sa.CheckConstraint("check_in < check_out", name="ck_bookings_dates"),
        sa.CheckConstraint("nights >= 1", name="ck_bookings_nights_positive"),
        sa.CheckConstraint("guests >= 1", name="ck_bookings_guests"),
        sa.CheckConstraint("rooms_count >= 1", name="ck_bookings_rooms_count"),
        sa.CheckConstraint("price_per_night >= 0", name="ck_bookings_price_per_night"),
        sa.CheckConstraint("total_price >= 0", name="ck_bookings_total_price"),
        sa.CheckConstraint(
            "(status = 'cancelled' AND cancelled_at IS NOT NULL) OR "
            "(status = 'confirmed' AND cancelled_at IS NULL)",
            name="ck_bookings_cancel",
        ),
    ]
    if is_pg:
        booking_constraints.append(
            sa.CheckConstraint(
                "nights = check_out - check_in", name="ck_bookings_nights"
            )
        )

    op.create_table(
        "bookings",
        _id_column(),
        sa.Column("code", sa.String(length=20), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("hotel_id", sa.Integer(), nullable=False),
        sa.Column("room_type_id", sa.Integer(), nullable=False),
        sa.Column("check_in", sa.Date(), nullable=False),
        sa.Column("check_out", sa.Date(), nullable=False),
        sa.Column("nights", sa.Integer(), nullable=False),
        sa.Column("guests", sa.Integer(), nullable=False),
        sa.Column("rooms_count", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("price_per_night", sa.Numeric(10, 2), nullable=False),
        sa.Column("total_price", sa.Numeric(12, 2), nullable=False),
        sa.Column(
            "status",
            booking_status_type,
            nullable=False,
            server_default=sa.text("'confirmed'"),
        ),
        *_timestamps(),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_bookings"),
        sa.UniqueConstraint("code", name="uq_bookings_code"),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_bookings_user_id_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["hotel_id"],
            ["hotels.id"],
            name="fk_bookings_hotel_id_hotels",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["room_type_id"],
            ["room_types.id"],
            name="fk_bookings_room_type_id_room_types",
            ondelete="RESTRICT",
        ),
        *booking_constraints,
    )

    op.create_table(
        "reviews",
        _id_column(),
        sa.Column("booking_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("hotel_id", sa.Integer(), nullable=False),
        sa.Column("rating", sa.SmallInteger(), nullable=False),
        sa.Column("comment", sa.Text(), nullable=False),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_reviews"),
        sa.UniqueConstraint("booking_id", name="uq_reviews_booking_id"),
        sa.ForeignKeyConstraint(
            ["booking_id"],
            ["bookings.id"],
            name="fk_reviews_booking_id_bookings",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_reviews_user_id_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["hotel_id"],
            ["hotels.id"],
            name="fk_reviews_hotel_id_hotels",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint("rating BETWEEN 1 AND 10", name="ck_reviews_rating"),
        sa.CheckConstraint(
            "length(trim(comment)) > 0 AND length(comment) <= 2000",
            name="ck_reviews_comment",
        ),
    )

    op.create_table(
        "favorites",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("hotel_id", sa.Integer(), nullable=False),
        *_timestamps(with_updated=False),
        sa.PrimaryKeyConstraint("user_id", "hotel_id", name="pk_favorites"),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_favorites_user_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["hotel_id"],
            ["hotels.id"],
            name="fk_favorites_hotel_id_hotels",
            ondelete="CASCADE",
        ),
    )

    op.create_table(
        "room_blocks",
        _id_column(),
        sa.Column("room_type_id", sa.Integer(), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("note", sa.String(length=255), nullable=True),
        *_timestamps(with_updated=False),
        sa.PrimaryKeyConstraint("id", name="pk_room_blocks"),
        sa.ForeignKeyConstraint(
            ["room_type_id"],
            ["room_types.id"],
            name="fk_room_blocks_room_type_id_room_types",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint("start_date < end_date", name="ck_room_blocks_dates"),
        sa.CheckConstraint("quantity >= 1", name="ck_room_blocks_quantity"),
    )

    # Indexes
    op.create_index("ix_hotels_owner_id", "hotels", ["owner_id"])
    op.create_index("ix_hotels_city_lower", "hotels", [sa.text("lower(city)")])
    op.create_index("ix_hotels_rating", "hotels", [sa.text("rating DESC")])
    op.create_index(
        "ix_hotels_city_rating",
        "hotels",
        [sa.text("lower(city)"), sa.text("rating DESC")],
    )

    op.create_index("ix_hotel_photos_hotel_position", "hotel_photos", ["hotel_id", "position", "id"])
    op.create_index("ix_hotel_amenities_amenity_id", "hotel_amenities", ["amenity_id"])
    op.create_index("ix_room_types_hotel_id", "room_types", ["hotel_id"])
    op.create_index("ix_room_types_hotel_price", "room_types", ["hotel_id", "price_per_night"])
    op.create_index("ix_room_type_amenities_amenity_id", "room_type_amenities", ["amenity_id"])

    op.create_index(
        "ix_bookings_user_created",
        "bookings",
        ["user_id", sa.text("created_at DESC"), sa.text("id DESC")],
    )
    op.create_index(
        "ix_bookings_hotel_created",
        "bookings",
        ["hotel_id", sa.text("created_at DESC"), sa.text("id DESC")],
    )
    op.create_index(
        "ix_bookings_room_dates_confirmed",
        "bookings",
        ["room_type_id", "check_in", "check_out"],
        postgresql_where=sa.text("status = 'confirmed'"),
        sqlite_where=sa.text("status = 'confirmed'"),
    )
    op.create_index("ix_bookings_hotel_status", "bookings", ["hotel_id", "status"])
    op.create_index("ix_bookings_created_at", "bookings", ["created_at"])

    op.create_index(
        "ix_reviews_hotel_created",
        "reviews",
        ["hotel_id", sa.text("created_at DESC"), sa.text("id DESC")],
    )
    op.create_index("ix_reviews_user_id", "reviews", ["user_id"])

    op.create_index(
        "ix_favorites_user_created",
        "favorites",
        ["user_id", sa.text("created_at DESC"), sa.text("hotel_id ASC")],
    )
    op.create_index("ix_favorites_hotel_id", "favorites", ["hotel_id"])

    op.create_index(
        "ix_room_blocks_room_dates",
        "room_blocks",
        ["room_type_id", "start_date", "end_date"],
    )


def downgrade() -> None:
    is_pg = _is_postgres()

    op.drop_index("ix_room_blocks_room_dates", table_name="room_blocks")
    op.drop_index("ix_favorites_hotel_id", table_name="favorites")
    op.drop_index("ix_favorites_user_created", table_name="favorites")
    op.drop_index("ix_reviews_user_id", table_name="reviews")
    op.drop_index("ix_reviews_hotel_created", table_name="reviews")
    op.drop_index("ix_bookings_created_at", table_name="bookings")
    op.drop_index("ix_bookings_hotel_status", table_name="bookings")
    op.drop_index("ix_bookings_room_dates_confirmed", table_name="bookings")
    op.drop_index("ix_bookings_hotel_created", table_name="bookings")
    op.drop_index("ix_bookings_user_created", table_name="bookings")
    op.drop_index("ix_room_type_amenities_amenity_id", table_name="room_type_amenities")
    op.drop_index("ix_room_types_hotel_price", table_name="room_types")
    op.drop_index("ix_room_types_hotel_id", table_name="room_types")
    op.drop_index("ix_hotel_amenities_amenity_id", table_name="hotel_amenities")
    op.drop_index("ix_hotel_photos_hotel_position", table_name="hotel_photos")
    op.drop_index("ix_hotels_city_rating", table_name="hotels")
    op.drop_index("ix_hotels_rating", table_name="hotels")
    op.drop_index("ix_hotels_city_lower", table_name="hotels")
    op.drop_index("ix_hotels_owner_id", table_name="hotels")

    op.drop_table("room_blocks")
    op.drop_table("favorites")
    op.drop_table("reviews")
    op.drop_table("bookings")
    op.drop_table("room_type_amenities")
    op.drop_table("room_types")
    op.drop_table("hotel_amenities")
    op.drop_table("hotel_photos")
    op.drop_table("hotels")
    op.drop_table("amenities")
    op.drop_table("users")

    if is_pg:
        op.execute("DROP TYPE IF EXISTS booking_status")
        op.execute("DROP TYPE IF EXISTS user_role")
