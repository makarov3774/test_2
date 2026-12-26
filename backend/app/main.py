"""FastAPI application entrypoint."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .routers import (
    auth,
    bookings,
    favorites,
    hotels,
    meta,
    owner_dashboard,
    owner_hotels,
    pricing,
    reviews,
    users,
)


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    application = FastAPI(
        title="StayHub API",
        version="1.0.0",
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
        redoc_url="/api/redoc",
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Accept", "Origin"],
    )

    @application.get("/api/health", tags=["health"])
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    api_prefix = "/api/v1"
    application.include_router(auth.router, prefix=api_prefix)
    application.include_router(users.router, prefix=api_prefix)
    application.include_router(meta.router, prefix=api_prefix)
    application.include_router(hotels.router, prefix=api_prefix)
    application.include_router(pricing.router, prefix=api_prefix)
    application.include_router(favorites.router, prefix=api_prefix)
    application.include_router(bookings.router, prefix=api_prefix)
    application.include_router(reviews.router, prefix=api_prefix)
    application.include_router(owner_hotels.router, prefix=api_prefix)
    application.include_router(owner_dashboard.router, prefix=api_prefix)

    return application


app = create_app()
