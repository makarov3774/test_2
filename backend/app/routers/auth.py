"""Authentication router: registration, login and current user."""

from __future__ import annotations

from fastapi import APIRouter

from ..deps import CurrentUser, DbSession
from ..schemas import LoginRequest, RegisterRequest, TokenResponse, UserOut
from ..services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=TokenResponse, status_code=201)
async def register(payload: RegisterRequest, session: DbSession) -> TokenResponse:
    user = await auth_service.register_user(session, payload)
    return auth_service.build_token_response(user)


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, session: DbSession) -> TokenResponse:
    user = await auth_service.authenticate_user(session, str(payload.email), payload.password)
    return auth_service.build_token_response(user)


@router.get("/me", response_model=UserOut)
async def get_me(current_user: CurrentUser) -> UserOut:
    return UserOut.model_validate(current_user)
