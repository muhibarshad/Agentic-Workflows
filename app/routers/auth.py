from fastapi import APIRouter, Request, status

from app.dependencies import CurrentUser, DbSession
from app.schemas.security import RefreshRequest
from app.services.security_service import RefreshTokenService, login_throttle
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
async def login(
    data: UserLoginRequest, request: Request, db: DbSession
) -> TokenResponse:
    # Brute-force protection: per-IP AND per-email sliding window.
    client_ip = request.client.host if request.client else "unknown"
    login_throttle.check(f"ip:{client_ip}", f"email:{data.email.lower()}")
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


@router.post("/refresh", response_model=TokenResponse, summary="Rotate refresh token")
async def refresh(data: RefreshRequest, db: DbSession) -> TokenResponse:
    return await AuthService(db).refresh(data.refresh_token)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Revoke a refresh-token family",
)
async def logout(data: RefreshRequest, db: DbSession) -> None:
    await RefreshTokenService(db).revoke(data.refresh_token)
