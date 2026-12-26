"""Meta router: amenities directory and cities with hotels."""

from fastapi import APIRouter

from ..deps import DbSession
from ..schemas import AmenityOut, CityOut
from ..services import hotel_service

router = APIRouter(tags=["meta"])


@router.get("/amenities", response_model=list[AmenityOut])
async def list_amenities(session: DbSession) -> list[AmenityOut]:
    return await hotel_service.list_amenities(session)


@router.get("/cities", response_model=list[CityOut])
async def list_cities(session: DbSession) -> list[CityOut]:
    return await hotel_service.list_cities(session)


@router.get("/meta/amenities", response_model=list[AmenityOut])
async def list_meta_amenities(session: DbSession) -> list[AmenityOut]:
    return await hotel_service.list_amenities(session)


@router.get("/meta/cities", response_model=list[CityOut])
async def list_meta_cities(session: DbSession) -> list[CityOut]:
    return await hotel_service.list_cities(session)
