"""Meta router stub (replaced by hotels-agent)."""

from fastapi import APIRouter, HTTPException

from ..schemas import AmenityOut, CityOut

router = APIRouter(tags=["meta"])


@router.get("/amenities", response_model=list[AmenityOut])
async def list_amenities() -> list[AmenityOut]:
    raise HTTPException(status_code=501, detail="Not implemented")


@router.get("/cities", response_model=list[CityOut])
async def list_cities() -> list[CityOut]:
    raise HTTPException(status_code=501, detail="Not implemented")
