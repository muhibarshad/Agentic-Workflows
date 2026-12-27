from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AuthError, DuplicateError
from app.core.logging import get_logger
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.auth import (
    TokenResponse,
    UserLoginRequest,
    UserResponse,
    UserSignupRequest,
)

logger = get_logger(__name__)


class AuthService:
    """
    Auth se related saari business logic yahan hai:
    signup validation, login verification, token creation.

    Router isay call karta hai, yeh repository ko call karta hai.
    """

    def __init__(self, db: AsyncSession):
        self.db = db
        self.user_repo = UserRepository(db)

    async def signup(self, data: UserSignupRequest) -> TokenResponse:
        """
        1. Check karo email pehle se registered to nahi
        2. Password hash karo
        3. User create karo
        4. Turant login bhi kar do (token generate karke),
           taake user ko signup ke baad dobara login na karna pare
        """
        existing_user = await self.user_repo.get_by_email(data.email)

        if existing_user is not None:
            logger.warning(f"Signup attempt with existing email: {data.email}")
            raise DuplicateError("Email is already registered")

        password_hash = hash_password(data.password)

        user = await self.user_repo.create(
            full_name=data.full_name,
            email=data.email,
            password_hash=password_hash,
        )

        logger.info(f"New user registered: {user.id}")

        # Phase 1: workspace context bhi token mein embed karo
        access_token = create_access_token(
            user.id,
            workspace_id=user.workspace_id,
            role=user.role,
        )

        from app.services.security_service import RefreshTokenService

        return TokenResponse(
            access_token=access_token,
            refresh_token=await RefreshTokenService(self.db).issue(user.id),
            user=UserResponse.model_validate(user),
        )

    async def login(self, data: UserLoginRequest) -> TokenResponse:
        """
        1. Email se user dhoondo
        2. Password verify karo
        3. Token generate karo

        Note: 'user nahi mila' aur 'password galat hai' dono ke liye
        SAME error message deta hoon ("Invalid email or password").
        Yeh security best practice hai — agar alag messages do
        ("email exists but wrong password" vs "no such email"),
        to attacker pata laga sakta hai ke kaunsi emails registered
        hain (user enumeration attack).
        """
        user = await self.user_repo.get_by_email(data.email)

        if user is None:
            logger.warning(f"Login attempt with unknown email: {data.email}")
            raise AuthError("Invalid email or password")

        if not verify_password(data.password, user.password_hash):
            logger.warning(f"Failed login attempt for user: {user.id}")
            raise AuthError("Invalid email or password")

        if not user.is_active:
            raise AuthError("Account is inactive")

        # Phase 1: workspace context bhi token mein embed karo
        access_token = create_access_token(
            user.id,
            workspace_id=user.workspace_id,
            role=user.role,
        )

        logger.info(f"User logged in: {user.id}")
        from app.services.security_service import RefreshTokenService

        return TokenResponse(
            access_token=access_token,
            refresh_token=await RefreshTokenService(self.db).issue(user.id),
            user=UserResponse.model_validate(user),
        )

    async def refresh(self, raw_refresh_token: str) -> TokenResponse:
        """Rotate the refresh token and mint a fresh access token (with the
        user's CURRENT workspace/role claims)."""
        from app.services.security_service import RefreshTokenService

        user_id, new_refresh = await RefreshTokenService(self.db).rotate(
            raw_refresh_token
        )
        user = await self.user_repo.get_by_id(user_id)
        if user is None or not user.is_active:
            raise AuthError("User not found or inactive")
        return TokenResponse(
            access_token=create_access_token(
                user.id, workspace_id=user.workspace_id, role=user.role
            ),
            refresh_token=new_refresh,
            user=UserResponse.model_validate(user),
        )

    async def get_current_user_profile(self, user: User) -> UserResponse:
        """
        /me endpoint ke liye — current_user dependency se aaya
        hua User object seedha schema mein convert karke return karo.
        """
        return UserResponse.model_validate(user)
