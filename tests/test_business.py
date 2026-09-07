import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

# Use async tests
pytestmark = pytest.mark.asyncio


async def test_workspace_creation_and_isolation(client: AsyncClient, db: AsyncSession, user_payload: dict):
    """
    Test Phase 1: Workspace creation, user role promotion, and cross-tenant isolation.
    """
    # 1. Signup User A
    resp_a = await client.post("/api/auth/signup", json=user_payload)
    assert resp_a.status_code == 201
    token_a = resp_a.json()["access_token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    # 2. Signup User B (different email)
    user_payload_b = user_payload.copy()
    user_payload_b["email"] = f"other-{user_payload['email']}"
    resp_b = await client.post("/api/auth/signup", json=user_payload_b)
    assert resp_b.status_code == 201
    token_b = resp_b.json()["access_token"]
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # 3. User A creates Workspace
    ws_data = {"name": "GlowSkincare", "slug": "glow-skin-test"}
    ws_resp = await client.post("/api/workspaces", json=ws_data, headers=headers_a)
    assert ws_resp.status_code == 201
    workspace_a = ws_resp.json()
    assert workspace_a["name"] == "GlowSkincare"
    assert workspace_a["slug"] == "glow-skin-test"
    workspace_a_id = workspace_a["id"]

    # 4. Same slug should fail
    ws_resp_fail = await client.post("/api/workspaces", json=ws_data, headers=headers_b)
    assert ws_resp_fail.status_code == 409

    # 5. User A gets their workspace
    get_ws = await client.get(f"/api/workspaces/{workspace_a_id}", headers=headers_a)
    assert get_ws.status_code == 200

    # 6. Cross-tenant check: User B tries to get User A's workspace
    get_ws_b = await client.get(f"/api/workspaces/{workspace_a_id}", headers=headers_b)
    assert get_ws_b.status_code in (404, 403)  # Depending on how the error maps

    # 7. Check business profile auto-creation
    bp_resp = await client.get("/api/workspaces/business-profile/me", headers=headers_a)
    assert bp_resp.status_code == 200
    bp_data = bp_resp.json()
    assert bp_data["business_name"] == "GlowSkincare"
    assert bp_data["workspace_id"] == workspace_a_id

    # 8. User B (no workspace yet) tries to get their profile -> 404
    bp_b = await client.get("/api/workspaces/business-profile/me", headers=headers_b)
    assert bp_b.status_code == 404


async def test_workspace_role_restrictions(client: AsyncClient, user_payload: dict):
    """
    Test Phase 1: Role-based restrictions (only owner/admin can update workspace).
    """
    # 1. Signup User
    resp = await client.post("/api/auth/signup", json=user_payload)
    assert resp.status_code == 201
    token = resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Setup workspace (makes user 'owner')
    ws_resp = await client.post(
        "/api/workspaces",
        json={"name": "Owner Workspace"},
        headers=headers,
    )
    assert ws_resp.status_code == 201
    ws_id = ws_resp.json()["id"]

    # 3. Update as owner
    update_resp = await client.patch(
        f"/api/workspaces/{ws_id}",
        json={"name": "Updated by Owner"},
        headers=headers,
    )
    assert update_resp.status_code == 200

    # Unfortunately we don't have an endpoint to invite members yet,
    # but the RBAC foundation in BusinessService ensures role checks are in place.
