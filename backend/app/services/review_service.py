"""Review business logic: leave a review for a completed booking."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Booking, Hotel, Review, User
from ..schemas import ReviewCreateRequest, ReviewOut, ReviewUserOut

_MIN_COMMENT_LENGTH = 3


def build_review_out(review: Review, user: User | None = None) -> ReviewOut:
    """Serialize a Review into ReviewOut without lazy loading."""
    author = user
    if author is None:
        author = review.user
    return ReviewOut(
        id=review.id,
        hotel_id=review.hotel_id,
        user=ReviewUserOut(id=author.id, full_name=author.full_name),
        rating=review.rating,
        comment=review.comment,
        created_at=review.created_at,
    )


async def _recalculate_hotel_rating(session: AsyncSession, hotel_id: int) -> None:
    hotel_result = await session.execute(
        select(Hotel).where(Hotel.id == hotel_id).with_for_update()
    )
    hotel = hotel_result.scalar_one_or_none()
    if hotel is None:  # pragma: no cover - defensive
        return

    stats = await session.execute(
        select(func.count(Review.id), func.avg(Review.rating)).where(
            Review.hotel_id == hotel_id
        )
    )
    reviews_count, average = stats.one()
    hotel.reviews_count = int(reviews_count or 0)
    if average is None:
        hotel.rating = Decimal("0.0")
    else:
        hotel.rating = Decimal(str(average)).quantize(
            Decimal("0.1"), rounding=ROUND_HALF_UP
        )


async def create_review(
    session: AsyncSession,
    current_user: User,
    payload: ReviewCreateRequest,
) -> ReviewOut:
    """Create a review for the current user's completed confirmed booking."""
    comment = payload.comment.strip()
    if len(comment) < _MIN_COMMENT_LENGTH:
        raise HTTPException(
            status_code=422,
            detail="Комментарий должен содержать минимум 3 символа",
        )

    booking_result = await session.execute(
        select(Booking)
        .where(Booking.id == payload.booking_id, Booking.user_id == current_user.id)
        .with_for_update()
    )
    booking = booking_result.scalar_one_or_none()
    if booking is None:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Бронирование не найдено",
        )

    if booking.status != "confirmed":
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Отзыв можно оставить только после подтверждённого проживания",
        )

    if booking.check_out > datetime.now(UTC).date():
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Отзыв можно оставить после окончания проживания",
        )

    existing_id = await session.scalar(
        select(Review.id).where(Review.booking_id == booking.id)
    )
    if existing_id is not None:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Вы уже оставили отзыв",
        )

    review = Review(
        booking_id=booking.id,
        hotel_id=booking.hotel_id,
        user_id=current_user.id,
        rating=payload.rating,
        comment=comment,
    )
    session.add(review)
    try:
        await session.flush()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Вы уже оставили отзыв",
        ) from None

    output = build_review_out(review, current_user)
    await _recalculate_hotel_rating(session, booking.hotel_id)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Вы уже оставили отзыв",
        ) from None
    return output
