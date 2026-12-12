from uuid import UUID
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, ConfigDict, field_validator

# =====================================================
# Request Schemas (client se aane wala data)
# =====================================================


class UserSignupRequest(BaseModel):
    """
    Signup endpoint ka request body.
    """

    full_name: str = Field(..., min_length=2, max_length=255)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def password_strength(cls, value: str) -> str:
        """
        Basic password policy — production mein aur strict bhi kar sakte ho
        (uppercase, digit, special char check).
        """
        if not any(char.isdigit() for char in value):
            raise ValueError("Password must contain at least one digit")
        return value


class UserLoginRequest(BaseModel):
    """
    Login endpoint ka request body.
    """

    email: EmailStr
    password: str


# =====================================================
# Response Schemas (client ko wapas jaane wala data)
# =====================================================


class UserResponse(BaseModel):
    """
    User data jo API se return hota hai.
    Note: password_hash yahan bilkul nahi hai — yeh sabse zaroori
    security practice hai schema layer ki.
    """

    id: UUID
    full_name: str
    email: EmailStr
    is_active: bool
    workspace_id: UUID | None = None
    role: str | None = None
    created_at: datetime

    # from_attributes=True ka matlab: yeh schema seedha SQLAlchemy
    # model object (User) se bhi values utha sakta hai, dict banane
    # ki zaroorat nahi. Isay "ORM mode" bhi kehte hain (Pydantic v1 mein).
    model_config = ConfigDict(from_attributes=True)


class TokenResponse(BaseModel):
    """
    Login/Signup successful hone par yeh return hoga.
    """

    access_token: str
    token_type: str = "bearer"
    refresh_token: str | None = None
    user: UserResponse


class TokenPayload(BaseModel):
    """
    JWT decode karne ke baad iska structure. security.py mein
    decode_access_token() abhi UUID directly return karta hai,
    lekin agar future mein payload mein aur claims add karne
    hon (roles, permissions) to yeh schema use hoga.
    """

    sub: str
    exp: datetime
