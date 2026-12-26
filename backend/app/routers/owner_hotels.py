"""Owner hotels/rooms/blocks router stub (replaced by hotels-agent)."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException

from ..deps import require_owner
from ..schemas import (
    HotelCreateRequest,
    HotelDetail,
    HotelUpdateRequest,
    OwnerHotelSummary,
    RoomBlockCreateRequest,
    RoomBlockOut,
    RoomTypeCreateRequest,
    RoomTypeOut,
    RoomTypeUpdateRequest,
)

router = APIRouter(prefix="/owner", tags=["owner"], dependencies=[Depends(require_owner)])


@router.get("/hotels", response_model=list[OwnerHotelSummary])
async def list_owner_hotels() -> list[OwnerHotelSummary]:
    raise HTTPException(status_code=501, detail="Not implemented")


@router.post("/hotels", response_model=HotelDetail, status_code=201)
async def create_owner_hotel(payload: HotelCreateRequest) -> HotelDetail:
    raise HTTPException(status_code=501, detail="Not implemented")


@router.get("/hotels/{hotel_id}", response_model=HotelDetail)
async def get_owner_hotel(hotel_id: int) -> HotelDetail:
    raise HTTPException(status_code=501, detail="Not implemented")


@router.patch("/hotels/{hotel_id}", response_model=HotelDetail)
async def update_owner_hotel(hotel_id: int, payload: HotelUpdateRequest) -> HotelDetail:
    raise HTTPException(status_code=501, detail="Not implemented")


@router.delete("/hotels/{hotel_id}", status_code=204)
async def delete_owner_hotel(hotel_id: int) -> None:
    raise HTTPException(status_code=501, detail="Not implemented")


@router.post("/hotels/{hotel_id}/rooms", response_model=RoomTypeOut, status_code=201)
async def create_room_type(hotel_id: int, payload: RoomTypeCreateRequest) -> RoomTypeOut:
    raise HTTPException(status_code=501, detail="Not implemented")


@router.patch("/rooms/{room_type_id}", response_model=RoomTypeOut)
async def update_room_type(room_type_id: int, payload: RoomTypeUpdateRequest) -> RoomTypeOut:
    raise HTTPException(status_code=501, detail="Not implemented")


@router.delete("/rooms/{room_type_id}", status_code=204)
async def delete_room_type(room_type_id: int) -> None:
    raise HTTPException(status_code=501, detail="Not implemented")


@router.post("/rooms/{room_type_id}/blocks", response_model=RoomBlockOut, status_code=201)
async def create_room_block(room_type_id: int, payload: RoomBlockCreateRequest) -> RoomBlockOut:
    raise HTTPException(status_code=501, detail="Not implemented")


@router.get("/rooms/{room_type_id}/blocks", response_model=list[RoomBlockOut])
async def list_room_blocks(
    room_type_id: int,
    from_date: date | None = None,
    to_date: date | None = None,
) -> list[RoomBlockOut]:
    raise HTTPException(status_code=501, detail="Not implemented")


@router.delete("/blocks/{block_id}", status_code=204)
async def delete_room_block(block_id: int) -> None:
    raise HTTPException(status_code=501, detail="Not implemented")
