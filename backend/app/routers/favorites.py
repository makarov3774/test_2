"""Favorites router stub (replaced by auth-agent)."""

from fastapi import APIRouter, HTTPException

from ..deps import CurrentUser
from ..schemas import FavoriteState, HotelSummary

router = APIRouter(tags=["favorites"])


@router.post("/hotels/{hotel_id}/favorite", response_model=FavoriteState, status_code=201)
async def add_favorite(hotel_id: int, current_user: CurrentUser) -> FavoriteState:
    raise HTTPException(status_code=501, detail="Not implemented")


@router.delete("/hotels/{hotel_id}/favorite", status_code=204)
async def remove_favorite(hotel_id: int, current_user: CurrentUser) -> None:
    raise HTTPException(status_code=501, detail="Not implemented")


@router.get("/favorites", response_model=list[HotelSummary])
async def list_favorites(current_user: CurrentUser) -> list[HotelSummary]:
    raise HTTPException(status_code=501, detail="Not implemented")


@router.get("/favorites/ids", response_model=list[int])
async def list_favorite_ids(current_user: CurrentUser) -> list[int]:
    raise HTTPException(status_code=501, detail="Not implemented")
