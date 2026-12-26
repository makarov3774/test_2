"""Room availability calculation and category row locking.

Occupancy is calculated for the half-open date range ``[start, end)``: night
``d`` belongs to the range when ``start <= d < end``.  Occupancy is computed
with a sweep line over interval boundary events, so bookings/blocks covering
different nights never add up on the same night.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Booking, RoomBlock, RoomType


async def lock_room_type(session: AsyncSession, room_type_id: int) -> RoomType | None:
    """Fetch an active room category locking its row for the transaction.

    PostgreSQL emits ``SELECT ... FOR UPDATE``; SQLite silently ignores the
    row-level lock clause.  Returns ``None`` when the category does not exist
    or is soft-deleted.
    """
    result = await session.execute(
        select(RoomType)
        .where(RoomType.id == room_type_id, RoomType.deleted_at.is_(None))
        .with_for_update()
    )
    return result.scalar_one_or_none()


async def peak_occupied(
    session: AsyncSession,
    room_type_id: int,
    start: date,
    end: date,
) -> int:
    """Return the maximum number of occupied units on any night in [start, end)."""
    if start >= end:
        return 0

    deltas: dict[date, int] = defaultdict(int)

    bookings_result = await session.execute(
        select(Booking.check_in, Booking.check_out, Booking.rooms_count).where(
            Booking.room_type_id == room_type_id,
            Booking.status == "confirmed",
            Booking.check_in < end,
            Booking.check_out > start,
        )
    )
    for check_in, check_out, rooms_count in bookings_result.all():
        clipped_start = max(check_in, start)
        clipped_end = min(check_out, end)
        if clipped_start < clipped_end:
            deltas[clipped_start] += int(rooms_count)
            deltas[clipped_end] -= int(rooms_count)

    blocks_result = await session.execute(
        select(
            RoomBlock.start_date,
            RoomBlock.end_date,
            RoomBlock.quantity,
        ).where(
            RoomBlock.room_type_id == room_type_id,
            RoomBlock.start_date < end,
            RoomBlock.end_date > start,
        )
    )
    for block_start, block_end, quantity in blocks_result.all():
        clipped_start = max(block_start, start)
        clipped_end = min(block_end, end)
        if clipped_start < clipped_end:
            deltas[clipped_start] += int(quantity)
            deltas[clipped_end] -= int(quantity)

    occupied = 0
    peak = 0
    for point in sorted(deltas):
        occupied += deltas[point]
        if occupied > peak:
            peak = occupied
    return peak


async def available_units(
    session: AsyncSession,
    room_type_id: int,
    start: date,
    end: date,
) -> int:
    """Free units available for every night of [start, end)."""
    total_units = await session.scalar(
        select(RoomType.total_units).where(
            RoomType.id == room_type_id,
            RoomType.deleted_at.is_(None),
        )
    )
    if total_units is None:
        return 0
    if start >= end:
        return int(total_units)
    peak = await peak_occupied(session, room_type_id, start, end)
    return max(0, int(total_units) - peak)
