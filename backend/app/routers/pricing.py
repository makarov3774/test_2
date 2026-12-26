"""Pricing router: public price quote and owner seasonal price/promo CRUD."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Query

from ..deps import DbSession, OwnerUser
from ..schemas import (
    PriceQuoteOut,
    PromoCodeCreateRequest,
    PromoCodeOut,
    PromoCodeUpdateRequest,
    SeasonalPriceCreateRequest,
    SeasonalPriceOut,
    SeasonalPriceUpdateRequest,
)
from ..services import owner_pricing_service

router = APIRouter(tags=["pricing"])


# ---------------------------------------------------------------------------
# Public price quote
# ---------------------------------------------------------------------------


@router.get("/rooms/{room_type_id}/price-quote", response_model=PriceQuoteOut)
async def get_price_quote(
    room_type_id: int,
    session: DbSession,
    check_in: date = Query(...),
    check_out: date = Query(...),
    rooms_count: int = Query(default=1, ge=1),
    promo_code: str | None = Query(default=None, max_length=32),
) -> PriceQuoteOut:
    return await owner_pricing_service.get_price_quote(
        session,
        room_type_id,
        check_in,
        check_out,
        rooms_count,
        promo_code,
    )


# ---------------------------------------------------------------------------
# Owner seasonal prices
# ---------------------------------------------------------------------------


@router.get(
    "/owner/rooms/{room_type_id}/seasonal-prices",
    response_model=list[SeasonalPriceOut],
)
async def list_seasonal_prices(
    room_type_id: int,
    owner: OwnerUser,
    session: DbSession,
) -> list[SeasonalPriceOut]:
    return await owner_pricing_service.list_seasonal_prices(
        session, owner.id, room_type_id
    )


@router.post(
    "/owner/rooms/{room_type_id}/seasonal-prices",
    response_model=SeasonalPriceOut,
    status_code=201,
)
async def create_seasonal_price(
    room_type_id: int,
    payload: SeasonalPriceCreateRequest,
    owner: OwnerUser,
    session: DbSession,
) -> SeasonalPriceOut:
    return await owner_pricing_service.create_seasonal_price(
        session, owner.id, room_type_id, payload
    )


@router.patch(
    "/owner/seasonal-prices/{seasonal_price_id}",
    response_model=SeasonalPriceOut,
)
async def update_seasonal_price(
    seasonal_price_id: int,
    payload: SeasonalPriceUpdateRequest,
    owner: OwnerUser,
    session: DbSession,
) -> SeasonalPriceOut:
    return await owner_pricing_service.update_seasonal_price(
        session, owner.id, seasonal_price_id, payload
    )


@router.delete("/owner/seasonal-prices/{seasonal_price_id}", status_code=204)
async def delete_seasonal_price(
    seasonal_price_id: int,
    owner: OwnerUser,
    session: DbSession,
) -> None:
    await owner_pricing_service.delete_seasonal_price(
        session, owner.id, seasonal_price_id
    )


# ---------------------------------------------------------------------------
# Owner promo codes
# ---------------------------------------------------------------------------


@router.get(
    "/owner/hotels/{hotel_id}/promos",
    response_model=list[PromoCodeOut],
)
async def list_promos(
    hotel_id: int,
    owner: OwnerUser,
    session: DbSession,
) -> list[PromoCodeOut]:
    return await owner_pricing_service.list_promos(session, owner.id, hotel_id)


@router.post(
    "/owner/hotels/{hotel_id}/promos",
    response_model=PromoCodeOut,
    status_code=201,
)
async def create_promo(
    hotel_id: int,
    payload: PromoCodeCreateRequest,
    owner: OwnerUser,
    session: DbSession,
) -> PromoCodeOut:
    return await owner_pricing_service.create_promo(
        session, owner.id, hotel_id, payload
    )


@router.patch(
    "/owner/promos/{promo_id}",
    response_model=PromoCodeOut,
)
async def update_promo(
    promo_id: int,
    payload: PromoCodeUpdateRequest,
    owner: OwnerUser,
    session: DbSession,
) -> PromoCodeOut:
    return await owner_pricing_service.update_promo(
        session, owner.id, promo_id, payload
    )


@router.delete("/owner/promos/{promo_id}", status_code=204)
async def delete_promo(
    promo_id: int,
    owner: OwnerUser,
    session: DbSession,
) -> None:
    await owner_pricing_service.delete_promo(session, owner.id, promo_id)
