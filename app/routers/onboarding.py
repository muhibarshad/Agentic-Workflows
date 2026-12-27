"""6-step onboarding wizard APIs + blueprint generation (Phase 2)."""

from fastapi import APIRouter

from app.dependencies import AdminCtx, DbSession, WorkspaceCtx
from app.schemas.onboarding import (
    Blueprint,
    CustomersStep,
    GoalsStep,
    IdentityStep,
    IntegrationsStep,
    OnboardingStatus,
    PoliciesStep,
    ProductsStep,
)
from app.services.onboarding_service import OnboardingService

router = APIRouter(prefix="/api/onboarding", tags=["Onboarding"])


def _svc(db, ctx):
    return OnboardingService(db, ctx.workspace_id, actor_id=str(ctx.user.id))


@router.get("/status", response_model=OnboardingStatus)
async def status(ctx: WorkspaceCtx, db: DbSession):
    return await _svc(db, ctx).status()


@router.put(
    "/identity", response_model=OnboardingStatus, summary="Step 1 — Business identity"
)
async def step_identity(data: IdentityStep, ctx: AdminCtx, db: DbSession):
    return await _svc(db, ctx).save_step("identity", data)


@router.put(
    "/products", response_model=OnboardingStatus, summary="Step 2 — Products/services"
)
async def step_products(data: ProductsStep, ctx: AdminCtx, db: DbSession):
    return await _svc(db, ctx).save_step("products", data)


@router.put("/customers", response_model=OnboardingStatus, summary="Step 3 — Customers")
async def step_customers(data: CustomersStep, ctx: AdminCtx, db: DbSession):
    return await _svc(db, ctx).save_step("customers", data)


@router.put("/policies", response_model=OnboardingStatus, summary="Step 4 — Policies")
async def step_policies(data: PoliciesStep, ctx: AdminCtx, db: DbSession):
    return await _svc(db, ctx).save_step("policies", data)


@router.put(
    "/integrations", response_model=OnboardingStatus, summary="Step 5 — Integrations"
)
async def step_integrations(data: IntegrationsStep, ctx: AdminCtx, db: DbSession):
    return await _svc(db, ctx).save_step("integrations", data)


@router.put("/goals", response_model=OnboardingStatus, summary="Step 6 — Goals")
async def step_goals(data: GoalsStep, ctx: AdminCtx, db: DbSession):
    return await _svc(db, ctx).save_step("goals", data)


@router.post(
    "/blueprint", response_model=Blueprint, summary="Generate the operating blueprint"
)
async def generate_blueprint(ctx: AdminCtx, db: DbSession):
    return await _svc(db, ctx).generate_blueprint()


@router.get("/blueprint", response_model=Blueprint)
async def get_blueprint(ctx: WorkspaceCtx, db: DbSession):
    return await _svc(db, ctx).get_blueprint()
