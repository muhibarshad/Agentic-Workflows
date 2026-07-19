from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials  # ← yeh
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AuthError
from app.database import get_db
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.core.security import decode_access_token

# ← yeh
security = HTTPBearer()

DbSession = Annotated[AsyncSession, Depends(get_db)]


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(security)],  # ← yeh
    db: DbSession,
) -> User:
    token = credentials.credentials  # ← yeh (baaki function same)

    user_id = decode_access_token(token)

    user_repo = UserRepository(db)
    user = await user_repo.get_by_id(user_id)

    if user is None:
        raise AuthError("User not found")

    if not user.is_active:
        raise AuthError("User account is inactive")

    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
