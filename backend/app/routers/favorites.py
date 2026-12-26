"""Favorites router: add/remove/list favorite hotels."""

from __future__ import annotations

from fastapi import APIRouter, Response, status

from ..deps import CurrentUser, DbSession
from ..schemas import FavoriteState, HotelSummary
from ..services import auth_service

router = APIRouter(tags=["favorites"])


@router.post(
    "/hotels/{hotel_id}/favorite",
    response_model=FavoriteState,
    status_code=status.HTTP_201_CREATED,
)
async def add_favorite(
    hotel_id: int,
    current_user: CurrentUser,
    session: DbSession,
    response: Response,
) -> FavoriteState:
    created = await auth_service.add_favorite(session, current_user.id, hotel_id)
    response.status_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
    return FavoriteState(hotel_id=hotel_id, is_favorite=True)


@router.delete(
    "/hotels/{hotel_id}/favorite",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_favorite(
    hotel_id: int,
    current_user: CurrentUser,
    session: DbSession,
) -> None:
    await auth_service.remove_favorite(session, current_user.id, hotel_id)


@router.get("/favorites", response_model=list[HotelSummary])
async def list_favorites(
    current_user: CurrentUser,
    session: DbSession,
) -> list[HotelSummary]:
    return await auth_service.list_favorites(session, current_user.id)


@router.get("/favorites/ids", response_model=list[int])
async def list_favorite_ids(
    current_user: CurrentUser,
    session: DbSession,
) -> list[int]:
    return await auth_service.list_favorite_ids(session, current_user.id)
