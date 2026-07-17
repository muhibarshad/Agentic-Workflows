from fastapi import APIRouter, status

from app.dependencies import CurrentUser, DbSession
from app.schemas.auth import (
    TokenResponse,
    UserLoginRequest,
    UserResponse,
    UserSignupRequest,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post(
    "/signup",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user",
)
async def signup(data: UserSignupRequest, db: DbSession) -> TokenResponse:
    service = AuthService(db)
    return await service.signup(data)


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Login and receive access token",
)
async def login(data: UserLoginRequest, db: DbSession) -> TokenResponse:
    service = AuthService(db)
    return await service.login(data)


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get current logged-in user profile",
)
async def get_me(current_user: CurrentUser, db: DbSession) -> UserResponse:
    """
    Yeh endpoint protected hai — CurrentUser dependency automatically
    token verify karegi. Agar token invalid ho to yahan tak pahunchna
    hi nahi hoga, AuthError already raise ho chuki hogi.
    """
    service = AuthService(db)
    return await service.get_current_user_profile(current_user)
