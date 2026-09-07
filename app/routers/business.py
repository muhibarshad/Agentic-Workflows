"""
Phase 1 — Workspace + Business Profile API endpoints.

Router pattern wahi hai jo auth.py mein hai:
  - Router instance with prefix + tags
  - Har endpoint DbSession + CurrentUser inject karta hai
  - Service ko instantiate karke business logic delegate karta hai

STATUS: CREATE (new file, Phase 1).
"""

from uuid import UUID

from fastapi import APIRouter, status

from app.dependencies import CurrentUser, CurrentWorkspace, DbSession
from app.schemas.business import (
    BusinessProfileCreateRequest,
    BusinessProfileResponse,
    BusinessProfileUpdateRequest,
    WorkspaceCreateRequest,
    WorkspaceResponse,
    WorkspaceUpdateRequest,
)
from app.services.business_service import BusinessService

router = APIRouter(prefix="/api/workspaces", tags=["Workspaces & Business"])


# =====================================================
# Workspace Endpoints
# =====================================================


@router.post(
    "",
    response_model=WorkspaceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new workspace",
)
async def create_workspace(
    data: WorkspaceCreateRequest,
    current_user: CurrentUser,
    db: DbSession,
) -> WorkspaceResponse:
    """
    Naya workspace banata hai aur current user ko workspace owner bana deta hai.
    Ek default (empty) Business Profile bhi automatically create hota hai.
    """
    service = BusinessService(db)
    return await service.create_workspace(data, current_user)


@router.get(
    "/{workspace_id}",
    response_model=WorkspaceResponse,
    summary="Get workspace details",
)
async def get_workspace(
    workspace_id: UUID,
    current_user: CurrentUser,
    db: DbSession,
) -> WorkspaceResponse:
    """
    Workspace ki detail — sirf agar user us workspace ka member hai.
    """
    service = BusinessService(db)
    return await service.get_workspace(workspace_id, current_user)


@router.patch(
    "/{workspace_id}",
    response_model=WorkspaceResponse,
    summary="Update workspace",
)
async def update_workspace(
    workspace_id: UUID,
    data: WorkspaceUpdateRequest,
    current_user: CurrentUser,
    db: DbSession,
) -> WorkspaceResponse:
    """
    Workspace update — sirf owner ya admin update kar sakta hai.
    """
    service = BusinessService(db)
    return await service.update_workspace(workspace_id, data, current_user)


# =====================================================
# Business Profile Endpoints
# =====================================================


@router.post(
    "/business-profile",
    response_model=BusinessProfileResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create business profile for current workspace",
)
async def create_business_profile(
    data: BusinessProfileCreateRequest,
    current_user: CurrentUser,
    db: DbSession,
) -> BusinessProfileResponse:
    """
    Current workspace ke liye business profile banata hai.
    Per workspace sirf ek profile allowed hai — workspace creation
    ke waqt ek default profile automatically banti hai, yeh endpoint
    sirf manual override ke liye hai.
    """
    service = BusinessService(db)
    return await service.create_business_profile(data, current_user)


@router.get(
    "/business-profile/me",
    response_model=BusinessProfileResponse,
    summary="Get business profile for current workspace",
)
async def get_business_profile(
    current_user: CurrentUser,
    db: DbSession,
) -> BusinessProfileResponse:
    """
    Current user ke workspace ka business profile return karta hai.
    """
    service = BusinessService(db)
    return await service.get_business_profile(current_user)


@router.patch(
    "/business-profile",
    response_model=BusinessProfileResponse,
    summary="Update business profile for current workspace",
)
async def update_business_profile(
    data: BusinessProfileUpdateRequest,
    current_user: CurrentUser,
    db: DbSession,
) -> BusinessProfileResponse:
    """
    Business profile update — sirf owner/admin.
    """
    service = BusinessService(db)
    return await service.update_business_profile(data, current_user)
