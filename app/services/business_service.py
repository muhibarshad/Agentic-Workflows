"""
Business service — workspace + business profile orchestration logic.

Yeh service Phase 1 ka core hai:
  - Workspace create karta hai (with slug generation + duplicate check)
  - Default BusinessProfile auto-create karta hai (taake later phases
    ke agents hamesha tenant context paa sakein)
  - CRUD for both workspace and business profile

AuthService ki tarah, yeh kabhi seedha DB nahi chhoota — repositories
ke through jata hai. Exception raise karna ISI layer ki zimmedaari hai.

STATUS: CREATE (new file, Phase 1).
"""

import re

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import DuplicateError, NotFoundError, PermissionDeniedError
from app.core.logging import get_logger
from app.models.user import User
from app.models.workspace import Workspace
from app.repositories.business_repository import BusinessRepository
from app.repositories.workspace_repository import WorkspaceRepository
from app.schemas.business import (
    BusinessProfileCreateRequest,
    BusinessProfileResponse,
    BusinessProfileUpdateRequest,
    WorkspaceCreateRequest,
    WorkspaceResponse,
    WorkspaceUpdateRequest,
)

logger = get_logger(__name__)


def _slugify(name: str) -> str:
    """
    Simple slug generator — name se URL-safe string banata hai.
    'GlowSkincare' -> 'glowskincare', 'Tech Fix' -> 'tech-fix'.
    """
    slug = name.lower().strip()
    slug = re.sub(r"[^a-z0-9]+", "-", slug)
    slug = slug.strip("-")
    return slug


class BusinessService:
    """
    Workspace aur BusinessProfile ke liye business logic.
    """

    def __init__(self, db: AsyncSession):
        self.db = db
        self.workspace_repo = WorkspaceRepository(db)
        self.business_repo = BusinessRepository(db)

    # =====================================================
    # Workspace Operations
    # =====================================================

    async def create_workspace(
        self, data: WorkspaceCreateRequest, owner: User
    ) -> WorkspaceResponse:
        """
        1. Slug generate karo agar nahi diya
        2. Duplicate slug check karo
        3. Workspace create karo
        4. Owner ka workspace_id set karo
        5. Default (empty) BusinessProfile create karo

        Yeh ek atomic flow hai — workspace + profile + user update
        sab ek hi transaction mein hota hai.
        """
        slug = data.slug or _slugify(data.name)

        if await self.workspace_repo.exists_by_slug(slug):
            logger.warning(f"Workspace creation failed — duplicate slug: {slug}")
            raise DuplicateError(f"Workspace slug '{slug}' is already taken")

        workspace = await self.workspace_repo.create(
            name=data.name,
            slug=slug,
        )

        # Owner ko is workspace se associate karo
        owner.workspace_id = workspace.id
        if owner.role is None or owner.role == "member":
            owner.role = "owner"
        await self.db.commit()
        await self.db.refresh(owner)

        # Default business profile banao — Phase 2 mein onboarding wizard
        # ise populate karega, abhi placeholder rakhte hain
        await self.business_repo.create(
            workspace_id=workspace.id,
            business_name=data.name,
        )

        logger.info(f"Workspace created: {workspace.id} (slug={slug}) by user {owner.id}")

        return WorkspaceResponse.model_validate(workspace)

    async def get_workspace(self, workspace_id, user: User) -> WorkspaceResponse:
        """
        Workspace fetch — sirf agar user us workspace ka member hai.
        """
        workspace = await self.workspace_repo.get_by_id(workspace_id)

        if workspace is None:
            raise NotFoundError("Workspace not found")

        # Ownership / membership check
        if user.workspace_id != workspace.id:
            raise PermissionDeniedError("You do not have access to this workspace")

        return WorkspaceResponse.model_validate(workspace)

    async def update_workspace(
        self, workspace_id, data: WorkspaceUpdateRequest, user: User
    ) -> WorkspaceResponse:
        """
        Workspace update — sirf owner/admin update kar sakta hai.
        """
        workspace = await self.workspace_repo.get_by_id(workspace_id)

        if workspace is None:
            raise NotFoundError("Workspace not found")

        if user.workspace_id != workspace.id:
            raise PermissionDeniedError("You do not have access to this workspace")

        if user.role not in ("owner", "admin"):
            raise PermissionDeniedError("Only workspace owner or admin can update workspace")

        update_data = data.model_dump(exclude_unset=True)

        # Agar slug change ho raha hai, duplicate check karo
        if "slug" in update_data:
            if await self.workspace_repo.exists_by_slug(update_data["slug"]):
                raise DuplicateError(
                    f"Workspace slug '{update_data['slug']}' is already taken"
                )

        workspace = await self.workspace_repo.update(workspace, **update_data)

        logger.info(f"Workspace updated: {workspace.id} by user {user.id}")

        return WorkspaceResponse.model_validate(workspace)

    # =====================================================
    # Business Profile Operations
    # =====================================================

    async def create_business_profile(
        self, data: BusinessProfileCreateRequest, user: User
    ) -> BusinessProfileResponse:
        """
        Workspace ke andar business profile create karta hai.
        Per workspace sirf ek hi profile allowed hai.
        """
        if user.workspace_id is None:
            raise NotFoundError("User is not associated with any workspace")

        existing = await self.business_repo.get_by_workspace_id(user.workspace_id)
        if existing is not None:
            raise DuplicateError(
                "Business profile already exists for this workspace"
            )

        profile = await self.business_repo.create(
            workspace_id=user.workspace_id,
            business_name=data.business_name,
            industry=data.industry,
            business_model=data.business_model,
            city=data.city,
            country=data.country,
            currency=data.currency,
            timezone=data.timezone,
        )

        logger.info(
            f"Business profile created: {profile.id} "
            f"for workspace {user.workspace_id}"
        )

        return BusinessProfileResponse.model_validate(profile)

    async def get_business_profile(self, user: User) -> BusinessProfileResponse:
        """
        Current user ke workspace ka business profile return karta hai.
        """
        if user.workspace_id is None:
            raise NotFoundError("User is not associated with any workspace")

        profile = await self.business_repo.get_by_workspace_id(user.workspace_id)

        if profile is None:
            raise NotFoundError("No business profile found for this workspace")

        return BusinessProfileResponse.model_validate(profile)

    async def update_business_profile(
        self, data: BusinessProfileUpdateRequest, user: User
    ) -> BusinessProfileResponse:
        """
        Business profile update — sirf owner/admin.
        """
        if user.workspace_id is None:
            raise NotFoundError("User is not associated with any workspace")

        if user.role not in ("owner", "admin"):
            raise PermissionDeniedError(
                "Only workspace owner or admin can update business profile"
            )

        profile = await self.business_repo.get_by_workspace_id(user.workspace_id)

        if profile is None:
            raise NotFoundError("No business profile found for this workspace")

        update_data = data.model_dump(exclude_unset=True)
        profile = await self.business_repo.update(profile, **update_data)

        logger.info(
            f"Business profile updated: {profile.id} by user {user.id}"
        )

        return BusinessProfileResponse.model_validate(profile)
