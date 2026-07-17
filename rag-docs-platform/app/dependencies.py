from typing import Annotated

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AuthError
from app.database import get_db
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.core.security import decode_access_token

# =====================================================
# OAuth2 Scheme
# =====================================================
# Yeh FastAPI ko batata hai ke token kahan se milega
# (Authorization: Bearer <token> header se) aur Swagger docs
# mein automatically "Authorize" button bhi bana deta hai.
#
# tokenUrl sirf documentation/Swagger ke liye hai — batata hai
# ke login endpoint kahan hai. Actual verification neeche hoti hai.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="api/auth/login")


# =====================================================
# Database Session Dependency
# =====================================================
# get_db() already database.py mein defined hai. Yahan sirf
# re-export kar rahe hain taake router files sirf
# "from app.dependencies import ..." se sab kuch import kar sakein,
# unhe database.py alag se yaad na rakhna pare.

DbSession = Annotated[AsyncSession, Depends(get_db)]


# =====================================================
# Current User Dependency
# =====================================================


async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    db: DbSession,
) -> User:
    """
    Har protected route mein yeh dependency inject hogi.

    Flow:
    1. oauth2_scheme request header se raw token nikalta hai
    2. decode_access_token() token verify karke uska user_id deta hai
       (agar token invalid/expired hai to yahin AuthError raise ho jayega)
    3. Us user_id se DB mein actual user dhoondha jata hai
    4. User inactive ho to bhi access deny

    Router mein use hoga aise:
        @router.get("/me")
        async def get_me(current_user: CurrentUser):
            return current_user
    """
    user_id = decode_access_token(token)

    user_repo = UserRepository(db)
    user = await user_repo.get_by_id(user_id)

    if user is None:
        raise AuthError("User not found")

    if not user.is_active:
        raise AuthError("User account is inactive")

    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
