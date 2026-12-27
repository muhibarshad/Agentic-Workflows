"""
Security services (Phase 11): workspace API keys (hashed, scoped, rotatable),
rotating refresh tokens with reuse detection, and login brute-force limits.
"""

from __future__ import annotations

import secrets
import time
from collections import defaultdict, deque
from datetime import timedelta
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.exceptions import (
    AuthError,
    NotFoundError,
    RateLimitError,
    ValidationError,
)
from app.models import ApiKey, RefreshToken
from app.models._base import ensure_aware, utcnow
from app.repositories.domain import ApiKeyRepository
from app.services.audit_service import AuditService
from app.utils.hashing import sha256_hex

VALID_SCOPES = {"tools:read", "tools:write", "tools:execute", "a2a"}


# ── API keys ─────────────────────────────────────────────────────────


class ApiKeyService:
    def __init__(self, db: AsyncSession, workspace_id: UUID):
        self.db = db
        self.workspace_id = workspace_id
        self.repo = ApiKeyRepository(db, workspace_id)

    async def create(
        self,
        name: str,
        scopes: list[str],
        created_by: UUID,
        expires_in_days: int | None = None,
    ) -> tuple[ApiKey, str]:
        bad = set(scopes) - VALID_SCOPES
        if bad:
            raise ValidationError(f"Unknown scopes: {', '.join(sorted(bad))}")
        prefix = secrets.token_hex(4)
        raw = f"aos_{prefix}_{secrets.token_urlsafe(32)}"
        key = await self.repo.create(
            commit=False,
            name=name,
            prefix=prefix,
            key_hash=sha256_hex(raw),
            scopes=scopes,
            created_by=created_by,
            expires_at=(
                utcnow() + timedelta(days=expires_in_days) if expires_in_days else None
            ),
        )
        await AuditService(self.db, self.workspace_id).record(
            "api_key.created",
            actor_type="user",
            actor_id=str(created_by),
            resource_type="api_key",
            resource_id=str(key.id),
            payload={"name": name, "scopes": scopes},
            commit=False,
        )
        await self.db.commit()
        await self.db.refresh(key)
        return key, raw

    async def get(self, key_id: UUID) -> ApiKey:
        key = await self.repo.get(key_id)
        if key is None:
            raise NotFoundError("API key not found")
        return key

    async def revoke(self, key_id: UUID, user_id: UUID) -> ApiKey:
        key = await self.get(key_id)
        key.revoked = True
        await AuditService(self.db, self.workspace_id).record(
            "api_key.revoked",
            actor_type="user",
            actor_id=str(user_id),
            resource_type="api_key",
            resource_id=str(key.id),
            commit=False,
        )
        await self.db.commit()
        return key

    async def rotate(self, key_id: UUID, user_id: UUID) -> tuple[ApiKey, str]:
        old = await self.revoke(key_id, user_id)
        remaining = None
        if old.expires_at:
            remaining = max(1, (ensure_aware(old.expires_at) - utcnow()).days)
        return await self.create(old.name, old.scopes, user_id, remaining)

    async def list(self):
        return await self.repo.list(limit=200)


async def authenticate_api_key(db: AsyncSession, raw: str) -> ApiKey:
    """Workspace-agnostic lookup (the key itself identifies the tenant)."""
    if not raw or not raw.startswith("aos_"):
        raise AuthError("Invalid API key")
    key = (
        await db.execute(select(ApiKey).where(ApiKey.key_hash == sha256_hex(raw)))
    ).scalar_one_or_none()
    if key is None or key.revoked:
        raise AuthError("Invalid or revoked API key")
    if key.expires_at and ensure_aware(key.expires_at) < utcnow():
        raise AuthError("API key expired")
    key.last_used_at = utcnow()
    await db.commit()
    return key


# ── Refresh tokens ───────────────────────────────────────────────────


class RefreshTokenService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def issue(self, user_id: UUID, family_id: UUID | None = None) -> str:
        raw = secrets.token_urlsafe(48)
        token = RefreshToken(
            user_id=user_id,
            token_hash=sha256_hex(raw),
            family_id=family_id or uuid4(),
            expires_at=utcnow() + timedelta(days=settings.refresh_token_expire_days),
        )
        self.db.add(token)
        await self.db.commit()
        await self.db.refresh(token)
        return raw

    async def _find(self, raw: str) -> RefreshToken | None:
        return (
            await self.db.execute(
                select(RefreshToken).where(RefreshToken.token_hash == sha256_hex(raw))
            )
        ).scalar_one_or_none()

    async def revoke_family(self, family_id: UUID) -> None:
        rows = (
            await self.db.execute(
                select(RefreshToken).where(RefreshToken.family_id == family_id)
            )
        ).scalars()
        for r in rows:
            r.revoked = True
        await self.db.commit()

    async def rotate(self, raw: str) -> tuple[UUID, str]:
        token = await self._find(raw)
        if token is None:
            raise AuthError("Invalid refresh token")
        if token.revoked:
            # Reuse of a rotated token => likely theft: kill the whole family.
            await self.revoke_family(token.family_id)
            raise AuthError("Refresh token reuse detected — session revoked")
        if ensure_aware(token.expires_at) < utcnow():
            raise AuthError("Refresh token expired")
        token.revoked = True
        new_raw = await self.issue(token.user_id, token.family_id)
        new = await self._find(new_raw)
        token.replaced_by = new.id
        await self.db.commit()
        return token.user_id, new_raw

    async def revoke(self, raw: str) -> None:
        token = await self._find(raw)
        if token is not None:
            await self.revoke_family(token.family_id)


# ── Login brute-force protection ─────────────────────────────────────


class LoginThrottle:
    """Sliding window per IP and per email (in-memory; use Redis when scaled out)."""

    WINDOW = 60.0

    def __init__(self):
        self.hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, *keys: str, limit: int | None = None) -> None:
        limit = limit or settings.login_rate_limit_per_minute
        now = time.monotonic()
        for key in keys:
            q = self.hits[key]
            while q and now - q[0] > self.WINDOW:
                q.popleft()
            if len(q) >= limit:
                raise RateLimitError("Too many login attempts — try again in a minute")
        for key in keys:
            self.hits[key].append(now)

    def reset(self) -> None:
        self.hits.clear()


login_throttle = LoginThrottle()
