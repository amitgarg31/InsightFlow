from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.deps import get_current_user
from packages.core.database import get_db
from packages.identity.schemas import RefreshTokenRequest, TokenResponse, UserLogin, UserRead, UserRegister
from packages.identity.service import authenticate, issue_tokens, refresh_access_token, register_user

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserRead)
async def register(payload: UserRegister, db: AsyncSession = Depends(get_db)) -> UserRead:
    user = await register_user(db, payload)
    return UserRead.model_validate(user)


@router.post("/login", response_model=TokenResponse)
async def login(payload: UserLogin, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    user = await authenticate(db, payload.email, payload.password)
    access, refresh = issue_tokens(user)
    return TokenResponse(access_token=access, refresh_token=refresh)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(payload: RefreshTokenRequest, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    access = await refresh_access_token(db, payload.refresh_token)
    return TokenResponse(access_token=access, refresh_token=payload.refresh_token)


@router.get("/me", response_model=UserRead)
async def me(user=Depends(get_current_user)) -> UserRead:
    return UserRead.model_validate(user)
