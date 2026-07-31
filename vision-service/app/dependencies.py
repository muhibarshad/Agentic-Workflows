from typing import Annotated

from fastapi import Depends, Header

from app.core.security import verify_api_key
from app.services.vision_service import VisionService


async def require_api_key(
    x_api_key: Annotated[str | None, Header(alias="X-API-Key")] = None,
) -> None:
    """
    Vision-service ka auth guard — har protected route isay depend karta hai.
    `X-API-Key` header ko configured shared-secret se verify karta hai
    (verify_api_key AuthError raise karta hai agar galat/missing ho).

    Main app ke `get_current_user` dependency jaisa role — bas yahan JWT
    ki jagah internal shared-secret hai (yeh microservice-to-microservice
    call ke liye hai, end-user login ke liye nahi).
    """
    verify_api_key(x_api_key)


def get_vision_service() -> VisionService:
    """
    VisionService provider — stateless hai (koi DB/connection nahi rakhta,
    providers apne singletons khud manage karte hain), isliye har request pe
    ek naya banana sasta hai aur testing mein override karna aasan.
    """
    return VisionService()


# ── DI aliases (main app ke DbSession/CurrentUser style) ─────────────────
ApiKey = Annotated[None, Depends(require_api_key)]
VisionServiceDep = Annotated[VisionService, Depends(get_vision_service)]
