"""Auth router stub (replaced by auth-agent)."""

from fastapi import APIRouter, HTTPException

from ..deps import CurrentUser
from ..schemas import LoginRequest, RegisterRequest, TokenResponse, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=TokenResponse, status_code=201)
async def register(payload: RegisterRequest) -> TokenResponse:
    raise HTTPException(status_code=501, detail="Not implemented")


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest) -> TokenResponse:
    raise HTTPException(status_code=501, detail="Not implemented")


@router.get("/me", response_model=UserOut)
async def get_me(current_user: CurrentUser) -> UserOut:
    raise HTTPException(status_code=501, detail="Not implemented")
