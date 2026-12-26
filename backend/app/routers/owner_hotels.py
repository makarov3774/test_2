"""Owner hotels, room types and room blocks router."""

from datetime import date

from fastapi import APIRouter

from ..deps import DbSession, OwnerUser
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
from ..services import owner_hotel_service

router = APIRouter(prefix="/owner", tags=["owner"])


@router.get("/hotels", response_model=list[OwnerHotelSummary])
async def list_owner_hotels(
    owner: OwnerUser, session: DbSession
) -> list[OwnerHotelSummary]:
    return await owner_hotel_service.list_owner_hotels(session, owner.id)


@router.post("/hotels", response_model=HotelDetail, status_code=201)
async def create_owner_hotel(
    payload: HotelCreateRequest, owner: OwnerUser, session: DbSession
) -> HotelDetail:
    return await owner_hotel_service.create_owner_hotel(
        session, owner.id, payload
    )


@router.get("/hotels/{hotel_id}", response_model=HotelDetail)
async def get_owner_hotel(
    hotel_id: int, owner: OwnerUser, session: DbSession
) -> HotelDetail:
    return await owner_hotel_service.get_owner_hotel(session, owner.id, hotel_id)


@router.patch("/hotels/{hotel_id}", response_model=HotelDetail)
async def update_owner_hotel(
    hotel_id: int,
    payload: HotelUpdateRequest,
    owner: OwnerUser,
    session: DbSession,
) -> HotelDetail:
    return await owner_hotel_service.update_owner_hotel(
        session, owner.id, hotel_id, payload
    )


@router.delete("/hotels/{hotel_id}", status_code=204)
async def delete_owner_hotel(
    hotel_id: int, owner: OwnerUser, session: DbSession
) -> None:
    await owner_hotel_service.delete_owner_hotel(session, owner.id, hotel_id)


@router.post("/hotels/{hotel_id}/rooms", response_model=RoomTypeOut, status_code=201)
async def create_room_type(
    hotel_id: int,
    payload: RoomTypeCreateRequest,
    owner: OwnerUser,
    session: DbSession,
) -> RoomTypeOut:
    return await owner_hotel_service.create_room_type(
        session, owner.id, hotel_id, payload
    )


@router.patch("/rooms/{room_type_id}", response_model=RoomTypeOut)
async def update_room_type(
    room_type_id: int,
    payload: RoomTypeUpdateRequest,
    owner: OwnerUser,
    session: DbSession,
) -> RoomTypeOut:
    return await owner_hotel_service.update_room_type(
        session, owner.id, room_type_id, payload
    )


@router.delete("/rooms/{room_type_id}", status_code=204)
async def delete_room_type(
    room_type_id: int, owner: OwnerUser, session: DbSession
) -> None:
    await owner_hotel_service.delete_room_type(session, owner.id, room_type_id)


@router.post(
    "/rooms/{room_type_id}/blocks", response_model=RoomBlockOut, status_code=201
)
async def create_room_block(
    room_type_id: int,
    payload: RoomBlockCreateRequest,
    owner: OwnerUser,
    session: DbSession,
) -> RoomBlockOut:
    return await owner_hotel_service.create_room_block(
        session, owner.id, room_type_id, payload
    )


@router.get("/rooms/{room_type_id}/blocks", response_model=list[RoomBlockOut])
async def list_room_blocks(
    room_type_id: int,
    owner: OwnerUser,
    session: DbSession,
    from_date: date | None = None,
    to_date: date | None = None,
) -> list[RoomBlockOut]:
    return await owner_hotel_service.list_room_blocks(
        session,
        owner.id,
        room_type_id,
        from_date=from_date,
        to_date=to_date,
    )


@router.delete("/blocks/{block_id}", status_code=204)
async def delete_room_block(
    block_id: int, owner: OwnerUser, session: DbSession
) -> None:
    await owner_hotel_service.delete_room_block(session, owner.id, block_id)
