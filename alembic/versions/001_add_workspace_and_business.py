"""add workspace and business profile tables

Revision ID: 001_add_workspace_and_business
Revises: 003cb5d248bc
Create Date: 2026-09-04 06:00:00.000000

Phase 1 migration:
  - CREATE 'workspaces' table (tenant boundary)
  - CREATE 'business_profiles' table (1:1 with workspace)
  - ALTER 'users' table — add workspace_id FK + role column

Backward compatible:
  - workspace_id is nullable (existing users keep NULL)
  - role defaults to 'member'
  - No existing data is modified
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID as PG_UUID, JSONB

# revision identifiers, used by Alembic.
revision: str = "001_add_workspace_biz"
down_revision: Union[str, Sequence[str]] = "003cb5d248bc"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""

    # ---- 1. Create workspaces table ----
    op.create_table(
        "workspaces",
        sa.Column("id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("slug", sa.String(length=255), nullable=False),
        sa.Column("plan", sa.String(length=20), nullable=False, server_default="free"),
        sa.Column("settings", JSONB, nullable=False, server_default="{}"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_workspaces_slug"), "workspaces", ["slug"], unique=True
    )

    # ---- 2. Create business_profiles table ----
    op.create_table(
        "business_profiles",
        sa.Column("id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("business_name", sa.String(length=255), nullable=False),
        sa.Column(
            "industry", sa.String(length=30), nullable=False, server_default="other"
        ),
        sa.Column(
            "business_model", sa.String(length=20), nullable=False, server_default="d2c"
        ),
        sa.Column("city", sa.String(length=120), nullable=True),
        sa.Column("country", sa.String(length=120), nullable=True),
        sa.Column(
            "currency", sa.String(length=3), nullable=False, server_default="USD"
        ),
        sa.Column(
            "timezone", sa.String(length=64), nullable=False, server_default="UTC"
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"], ["workspaces.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    # 1:1 relationship enforced via unique constraint on workspace_id
    op.create_index(
        op.f("ix_business_profiles_workspace_id"),
        "business_profiles",
        ["workspace_id"],
        unique=True,
    )

    # ---- 3. Add workspace_id + role to users ----
    op.add_column(
        "users",
        sa.Column(
            "workspace_id",
            PG_UUID(as_uuid=True),
            sa.ForeignKey("workspaces.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column(
        "users",
        sa.Column(
            "role",
            sa.String(length=20),
            nullable=True,
            server_default="member",
        ),
    )
    op.create_index(
        op.f("ix_users_workspace_id"), "users", ["workspace_id"], unique=False
    )


def downgrade() -> None:
    """Downgrade schema."""

    # ---- Reverse: drop user columns ----
    op.drop_index(op.f("ix_users_workspace_id"), table_name="users")
    op.drop_column("users", "role")
    op.drop_column("users", "workspace_id")

    # ---- Reverse: drop business_profiles ----
    op.drop_index(
        op.f("ix_business_profiles_workspace_id"), table_name="business_profiles"
    )
    op.drop_table("business_profiles")

    # ---- Reverse: drop workspaces ----
    op.drop_index(op.f("ix_workspaces_slug"), table_name="workspaces")
    op.drop_table("workspaces")
