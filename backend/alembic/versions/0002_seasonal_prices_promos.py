"""Seasonal prices, promo codes and booking price snapshots.

Revision ID: 0002_seasonal_prices_promos
Revises: 0001_initial
Create Date: 2026-12-26

"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import context, op

revision: str = "0002_seasonal_prices_promos"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _is_postgres() -> bool:
    return context.get_context().dialect.name == "postgresql"


def _id_column() -> sa.Column:
    if _is_postgres():
        return sa.Column("id", sa.Integer(), sa.Identity(always=False), nullable=False)
    return sa.Column("id", sa.Integer(), nullable=False)


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    ]


def upgrade() -> None:
    is_pg = _is_postgres()
    bind = op.get_bind()

    if is_pg:
        promo_discount_type = postgresql.ENUM(
            "percent", "fixed", name="promo_discount_type", create_type=False
        )
        promo_discount_type.create(bind, checkfirst=True)
    else:
        promo_discount_type = sa.Enum(
            "percent",
            "fixed",
            name="promo_discount_type",
            native_enum=False,
            create_constraint=True,
            validate_strings=True,
        )

    op.create_table(
        "seasonal_prices",
        _id_column(),
        sa.Column("room_type_id", sa.Integer(), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("price_per_night", sa.Numeric(10, 2), nullable=False),
        sa.Column("label", sa.String(length=120), nullable=True),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_seasonal_prices"),
        sa.ForeignKeyConstraint(
            ["room_type_id"],
            ["room_types.id"],
            name="fk_seasonal_prices_room_type_id_room_types",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint("start_date < end_date", name="ck_seasonal_prices_dates"),
        sa.CheckConstraint(
            "price_per_night >= 0 AND price_per_night <= 1000000",
            name="ck_seasonal_prices_price_per_night",
        ),
    )

    op.create_table(
        "promo_codes",
        _id_column(),
        sa.Column("hotel_id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("discount_type", promo_discount_type, nullable=False),
        sa.Column("discount_value", sa.Numeric(10, 2), nullable=False),
        sa.Column("valid_from", sa.Date(), nullable=False),
        sa.Column("valid_until", sa.Date(), nullable=False),
        sa.Column("max_uses", sa.Integer(), nullable=True),
        sa.Column("used_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_promo_codes"),
        sa.UniqueConstraint("code", name="uq_promo_codes_code"),
        sa.ForeignKeyConstraint(
            ["hotel_id"],
            ["hotels.id"],
            name="fk_promo_codes_hotel_id_hotels",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "discount_value > 0", name="ck_promo_codes_discount_value_positive"
        ),
        sa.CheckConstraint(
            "discount_type <> 'percent' OR discount_value <= 100",
            name="ck_promo_codes_percent_range",
        ),
        sa.CheckConstraint(
            "discount_type <> 'fixed' OR discount_value <= 1000000",
            name="ck_promo_codes_fixed_max",
        ),
        sa.CheckConstraint("valid_from <= valid_until", name="ck_promo_codes_valid_range"),
        sa.CheckConstraint(
            "max_uses IS NULL OR max_uses >= 1", name="ck_promo_codes_max_uses"
        ),
        sa.CheckConstraint("used_count >= 0", name="ck_promo_codes_used_count"),
    )

    op.create_index(
        "ix_seasonal_prices_room_dates",
        "seasonal_prices",
        ["room_type_id", "start_date", "end_date"],
    )
    op.create_index("ix_promo_codes_hotel_id", "promo_codes", ["hotel_id"])

    if is_pg:
        daily_prices_type = postgresql.JSONB(astext_type=sa.Text())
    else:
        daily_prices_type = sa.JSON()

    with op.batch_alter_table("bookings", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("base_subtotal", sa.Numeric(12, 2), nullable=True)
        )
        batch_op.add_column(sa.Column("subtotal", sa.Numeric(12, 2), nullable=True))
        batch_op.add_column(
            sa.Column(
                "discount_amount",
                sa.Numeric(12, 2),
                nullable=False,
                server_default=sa.text("0"),
            )
        )
        batch_op.add_column(sa.Column("promo_code_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("promo_code", sa.String(length=32), nullable=True))
        batch_op.add_column(sa.Column("daily_prices", daily_prices_type, nullable=True))
        batch_op.create_foreign_key(
            "fk_bookings_promo_code_id_promo_codes",
            "promo_codes",
            ["promo_code_id"],
            ["id"],
            ondelete="SET NULL",
        )

    op.execute(
        "UPDATE bookings "
        "SET base_subtotal = total_price, "
        "subtotal = total_price, "
        "discount_amount = 0, "
        "promo_code_id = NULL, "
        "promo_code = NULL, "
        "daily_prices = NULL"
    )

    with op.batch_alter_table("bookings", schema=None) as batch_op:
        batch_op.alter_column(
            "base_subtotal",
            existing_type=sa.Numeric(12, 2),
            nullable=False,
            server_default=sa.text("0"),
        )
        batch_op.alter_column(
            "subtotal",
            existing_type=sa.Numeric(12, 2),
            nullable=False,
            server_default=sa.text("0"),
        )
        batch_op.create_check_constraint(
            "ck_bookings_base_subtotal", "base_subtotal >= 0"
        )
        batch_op.create_check_constraint("ck_bookings_subtotal", "subtotal >= 0")
        batch_op.create_check_constraint(
            "ck_bookings_discount_amount",
            "discount_amount >= 0 AND discount_amount <= subtotal",
        )
        batch_op.create_check_constraint(
            "ck_bookings_discount_range", "discount_amount <= subtotal"
        )


def downgrade() -> None:
    is_pg = _is_postgres()

    with op.batch_alter_table("bookings", schema=None) as batch_op:
        batch_op.drop_constraint("ck_bookings_discount_range", type_="check")
        batch_op.drop_constraint("ck_bookings_discount_amount", type_="check")
        batch_op.drop_constraint("ck_bookings_subtotal", type_="check")
        batch_op.drop_constraint("ck_bookings_base_subtotal", type_="check")
        batch_op.drop_constraint(
            "fk_bookings_promo_code_id_promo_codes", type_="foreignkey"
        )
        batch_op.drop_column("daily_prices")
        batch_op.drop_column("promo_code")
        batch_op.drop_column("promo_code_id")
        batch_op.drop_column("discount_amount")
        batch_op.drop_column("subtotal")
        batch_op.drop_column("base_subtotal")

    op.drop_index("ix_promo_codes_hotel_id", table_name="promo_codes")
    op.drop_index("ix_seasonal_prices_room_dates", table_name="seasonal_prices")
    op.drop_table("promo_codes")
    op.drop_table("seasonal_prices")

    if is_pg:
        op.execute("DROP TYPE IF EXISTS promo_discount_type")
