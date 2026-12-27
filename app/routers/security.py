"""Workspace security APIs (Phase 1/11): members/invites, API keys."""

from uuid import UUID

from fastapi import APIRouter, status
from sqlalchemy import select

from app.core.exceptions import NotFoundError, PermissionDeniedError, ValidationError
from app.dependencies import AdminCtx, DbSession, OwnerCtx, WorkspaceCtx
from app.models import User
from app.repositories.user_repository import UserRepository
from app.schemas.security import (
    ApiKeyCreate,
    ApiKeyCreated,
    ApiKeyResponse,
    MemberInvite,
    MemberResponse,
    MemberRoleUpdate,
)
from app.services.audit_service import AuditService
from app.services.security_service import ApiKeyService

router = APIRouter(prefix="/api/workspace", tags=["Workspace Security"])


# ── Members ──────────────────────────────────────────────────────────


@router.get("/members", response_model=list[MemberResponse])
async def list_members(ctx: WorkspaceCtx, db: DbSession):
    rows = await db.execute(select(User).where(User.workspace_id == ctx.workspace_id))
    return list(rows.scalars().all())


@router.post(
    "/members",
    response_model=MemberResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add an existing user to this workspace",
)
async def invite_member(data: MemberInvite, ctx: AdminCtx, db: DbSession):
    user = await UserRepository(db).get_by_email(data.email)
    if user is None:
        raise NotFoundError("No user with that email — they must sign up first")
    if user.workspace_id is not None and user.workspace_id != ctx.workspace_id:
        raise ValidationError("User already belongs to another workspace")
    if data.role == "admin" and ctx.role != "owner":
        raise PermissionDeniedError("Only the owner can add admins")
    user.workspace_id = ctx.workspace_id
    user.role = data.role
    await AuditService(db, ctx.workspace_id).record(
        "member.added",
        actor_type="user",
        actor_id=str(ctx.user.id),
        resource_type="user",
        resource_id=str(user.id),
        payload={"role": data.role},
        commit=False,
    )
    await db.commit()
    await db.refresh(user)
    return user


async def _member(db, ctx, user_id: UUID) -> User:
    user = await UserRepository(db).get_by_id(user_id)
    if user is None or user.workspace_id != ctx.workspace_id:
        raise NotFoundError("Member not found")
    return user


@router.patch("/members/{user_id}", response_model=MemberResponse)
async def change_role(
    user_id: UUID, data: MemberRoleUpdate, ctx: OwnerCtx, db: DbSession
):
    user = await _member(db, ctx, user_id)
    if user.id == ctx.user.id and data.role != "owner":
        raise ValidationError(
            "Owner cannot demote themselves — transfer ownership first"
        )
    if data.role == "owner":
        ctx.user.role = "admin"  # ownership transfer
    user.role = data.role
    await AuditService(db, ctx.workspace_id).record(
        "member.role_changed",
        actor_type="user",
        actor_id=str(ctx.user.id),
        resource_type="user",
        resource_id=str(user.id),
        payload={"role": data.role},
        commit=False,
    )
    await db.commit()
    await db.refresh(user)
    return user


@router.delete("/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_member(user_id: UUID, ctx: AdminCtx, db: DbSession):
    user = await _member(db, ctx, user_id)
    if user.role == "owner":
        raise PermissionDeniedError("The owner cannot be removed")
    if user.role == "admin" and ctx.role != "owner":
        raise PermissionDeniedError("Only the owner can remove admins")
    user.workspace_id = None
    user.role = "member"
    await AuditService(db, ctx.workspace_id).record(
        "member.removed",
        actor_type="user",
        actor_id=str(ctx.user.id),
        resource_type="user",
        resource_id=str(user_id),
        commit=False,
    )
    await db.commit()


# ── API keys ─────────────────────────────────────────────────────────


@router.get("/api-keys", response_model=list[ApiKeyResponse])
async def list_keys(ctx: AdminCtx, db: DbSession):
    return await ApiKeyService(db, ctx.workspace_id).list()


@router.post(
    "/api-keys", response_model=ApiKeyCreated, status_code=status.HTTP_201_CREATED
)
async def create_key(data: ApiKeyCreate, ctx: AdminCtx, db: DbSession):
    key, raw = await ApiKeyService(db, ctx.workspace_id).create(
        data.name, data.scopes, ctx.user.id, data.expires_in_days
    )
    return ApiKeyCreated(**ApiKeyResponse.model_validate(key).model_dump(), key=raw)


@router.post("/api-keys/{key_id}/rotate", response_model=ApiKeyCreated)
async def rotate_key(key_id: UUID, ctx: AdminCtx, db: DbSession):
    key, raw = await ApiKeyService(db, ctx.workspace_id).rotate(key_id, ctx.user.id)
    return ApiKeyCreated(**ApiKeyResponse.model_validate(key).model_dump(), key=raw)


@router.delete("/api-keys/{key_id}", response_model=ApiKeyResponse)
async def revoke_key(key_id: UUID, ctx: AdminCtx, db: DbSession):
    return await ApiKeyService(db, ctx.workspace_id).revoke(key_id, ctx.user.id)
