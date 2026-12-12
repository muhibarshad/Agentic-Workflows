from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials  # ← yeh
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AuthError, NotFoundError, PermissionDeniedError
from app.database import get_db
from app.models.user import User
from app.models.workspace import Workspace
from app.repositories.user_repository import UserRepository
from app.repositories.workspace_repository import WorkspaceRepository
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


# =====================================================
# Phase 1: Workspace Dependencies
# =====================================================


async def get_current_workspace(
    current_user: CurrentUser,
    db: DbSession,
) -> Workspace:
    """
    Current user ke workspace ko resolve karta hai.
    Agar user ne abhi workspace create nahi kiya to 404.
    Yeh dependency un endpoints mein use hogi jo workspace-scoped
    data access karte hain (business profile, products, campaigns, etc).
    """
    if current_user.workspace_id is None:
        raise NotFoundError("No workspace found — please create a workspace first")

    workspace_repo = WorkspaceRepository(db)
    workspace = await workspace_repo.get_by_id(current_user.workspace_id)

    if workspace is None:
        raise NotFoundError("Workspace not found")

    return workspace


CurrentWorkspace = Annotated[Workspace, Depends(get_current_workspace)]


def require_permission(*allowed_roles: str):
    """
    Factory function jo ek dependency return karta hai — sirf
    specified roles wale users ko access milta hai.

    Usage:
        @router.delete("/workspace", dependencies=[Depends(require_permission("owner"))])
        async def delete_workspace(...): ...

        @router.put("/settings", dependencies=[Depends(require_permission("owner", "admin"))])
        async def update_settings(...): ...
    """

    async def _check_permission(current_user: CurrentUser) -> User:
        if current_user.role not in allowed_roles:
            raise PermissionDeniedError(
                f"This action requires one of: {', '.join(allowed_roles)}"
            )
        return current_user

    return Depends(_check_permission)


# =====================================================
# AetherOS: workspace context + RBAC helpers
# =====================================================

ROLE_RANK = {"member": 1, "admin": 2, "owner": 3}


class WorkspaceContext:
    """Everything a workspace-scoped endpoint needs: who, which tenant, what role."""

    def __init__(self, user: User, workspace: Workspace):
        self.user = user
        self.workspace = workspace

    @property
    def workspace_id(self):
        return self.workspace.id

    @property
    def role(self) -> str:
        return self.user.role or "member"

    def has_role(self, *roles: str) -> bool:
        return self.role in roles

    def require(self, *roles: str) -> None:
        if not self.has_role(*roles):
            raise PermissionDeniedError(
                f"This action requires one of: {', '.join(roles)}"
            )


async def get_workspace_context(
    request: Request, current_user: CurrentUser, workspace: CurrentWorkspace
) -> WorkspaceContext:
    # Defense in depth: an explicit X-Workspace-ID must match the caller's workspace.
    requested = request.headers.get("x-workspace-id")
    if requested and requested != str(workspace.id):
        raise PermissionDeniedError("Cross-tenant access denied")
    return WorkspaceContext(current_user, workspace)


WorkspaceCtx = Annotated[WorkspaceContext, Depends(get_workspace_context)]


def require_roles(*roles: str):
    """Dependency returning the WorkspaceContext after a role check."""

    async def _dep(ctx: WorkspaceCtx) -> WorkspaceContext:
        ctx.require(*roles)
        return ctx

    return Depends(_dep)


AdminCtx = Annotated[WorkspaceContext, require_roles("owner", "admin")]
OwnerCtx = Annotated[WorkspaceContext, require_roles("owner")]
