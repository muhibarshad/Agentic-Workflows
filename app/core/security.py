from datetime import datetime, timedelta, timezone
from uuid import UUID

from jose import JWTError, jwt
from pwdlib import PasswordHash

from app.config import settings
from app.core.exceptions import AuthError

# =====================================================
# Password Hashing
# =====================================================

password_hasher = PasswordHash.recommended()


def hash_password(plain_password: str) -> str:
    """
    Plain text password ko hash karta hai, jo DB mein store hoga.
    Kabhi bhi plain password DB mein save nahi karna.
    """
    return password_hasher.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Login ke waqt user ka diya hua password DB ke hash se match karta hai.
    """
    return password_hasher.verify(plain_password, hashed_password)


# =====================================================
# JWT Tokens
# =====================================================


def create_access_token(
    user_id: UUID,
    workspace_id: UUID | None = None,
    role: str | None = None,
) -> str:
    """
    Login successful hone par yeh token banega jo user
    har request ke saath Authorization header mein bhejega.

    Phase 1 evolution: workspace_id aur role bhi token mein embed
    hote hain taake har request mein tenant context available ho
    bina extra DB query ke. Agar user ne abhi workspace create nahi
    kiya to yeh fields None hongi — backward compatible hai.
    """
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.access_token_expire_minutes
    )

    payload = {
        "sub": str(user_id),  # 'sub' = subject, JWT ka standard claim
        "exp": expire,  # expiry time
        "iat": datetime.now(timezone.utc),  # issued at
    }

    # Phase 1: workspace context embed karo — sirf agar available ho
    if workspace_id is not None:
        payload["workspace_id"] = str(workspace_id)
    if role is not None:
        payload["role"] = role

    return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)


def decode_access_token(token: str) -> UUID:
    """
    Incoming request ke token ko verify karke usme se user_id nikalta hai.
    Agar token invalid/expired hai to AuthError raise hoga.

    Note: yeh function abhi bhi sirf UUID return karta hai (backward
    compatible). Workspace context User model se load hota hai — JWT
    claims sirf optimization/cache ke liye hain, authoritative source
    hamesha DB hai.
    """
    try:
        payload = jwt.decode(
            token, settings.secret_key, algorithms=[settings.algorithm]
        )
        user_id: str | None = payload.get("sub")

        if user_id is None:
            raise AuthError("Invalid token payload")

        return UUID(user_id)

    except JWTError:
        raise AuthError("Invalid or expired token")
