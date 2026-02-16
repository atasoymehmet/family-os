"""add parent sessions table

Revision ID: 0006_parent_sessions
Revises: 0005_family_auth_pins
Create Date: 2026-02-16
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0006_parent_sessions"
down_revision = "0005_family_auth_pins"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "parent_sessions",
        sa.Column("id", sa.UUID(as_uuid=False), primary_key=True),
        sa.Column("family_id", sa.UUID(as_uuid=False), sa.ForeignKey("families.id"), nullable=False),
        sa.Column("token", sa.String(length=128), nullable=False, unique=True),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_parent_sessions_family_id", "parent_sessions", ["family_id"])


def downgrade() -> None:
    op.drop_index("ix_parent_sessions_family_id", table_name="parent_sessions")
    op.drop_table("parent_sessions")
