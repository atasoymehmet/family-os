"""add sync events, suggestions, and gamification tables

Revision ID: 0007_sync_gamify
Revises: 0006_parent_sessions
Create Date: 2026-02-16
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0007_sync_gamify"
down_revision = "0006_parent_sessions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "sync_events",
        sa.Column("id", sa.UUID(as_uuid=False), primary_key=True),
        sa.Column("family_id", sa.UUID(as_uuid=False), sa.ForeignKey("families.id"), nullable=False),
        sa.Column("direction", sa.String(length=32), nullable=False),
        sa.Column("event_type", sa.String(length=128), nullable=False),
        sa.Column("payload_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_sync_events_family_id", "sync_events", ["family_id"])

    op.create_table(
        "kids_item_completions",
        sa.Column("id", sa.UUID(as_uuid=False), primary_key=True),
        sa.Column("family_id", sa.UUID(as_uuid=False), sa.ForeignKey("families.id"), nullable=False),
        sa.Column("member_id", sa.UUID(as_uuid=False), sa.ForeignKey("members.id"), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("item_key", sa.String(length=64), nullable=False),
        sa.Column("item_title", sa.Text(), nullable=False),
        sa.Column("points", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("member_id", "date", "item_key", name="uq_kids_completion_item_day"),
    )
    op.create_index("ix_kids_item_completions_member", "kids_item_completions", ["member_id"])

    op.create_table(
        "kids_streaks",
        sa.Column("member_id", sa.UUID(as_uuid=False), sa.ForeignKey("members.id"), primary_key=True),
        sa.Column("current_streak", sa.Integer(), nullable=False),
        sa.Column("best_streak", sa.Integer(), nullable=False),
        sa.Column("last_completed_date", sa.Date(), nullable=True),
        sa.Column("total_points", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )

    op.create_table(
        "kids_badges",
        sa.Column("id", sa.UUID(as_uuid=False), primary_key=True),
        sa.Column("member_id", sa.UUID(as_uuid=False), sa.ForeignKey("members.id"), nullable=False),
        sa.Column("badge_key", sa.String(length=64), nullable=False),
        sa.Column("awarded_at", sa.DateTime(), nullable=False),
        sa.Column("meta_json", sa.JSON(), nullable=False),
        sa.UniqueConstraint("member_id", "badge_key", name="uq_kids_badge_member_key"),
    )

    op.create_table(
        "parent_rewards",
        sa.Column("id", sa.UUID(as_uuid=False), primary_key=True),
        sa.Column("family_id", sa.UUID(as_uuid=False), sa.ForeignKey("families.id"), nullable=False),
        sa.Column("member_id", sa.UUID(as_uuid=False), sa.ForeignKey("members.id"), nullable=False),
        sa.Column("reward_key", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("redeemed_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_parent_rewards_family", "parent_rewards", ["family_id"])


def downgrade() -> None:
    op.drop_index("ix_parent_rewards_family", table_name="parent_rewards")
    op.drop_table("parent_rewards")
    op.drop_table("kids_badges")
    op.drop_table("kids_streaks")
    op.drop_index("ix_kids_item_completions_member", table_name="kids_item_completions")
    op.drop_table("kids_item_completions")
    op.drop_index("ix_sync_events_family_id", table_name="sync_events")
    op.drop_table("sync_events")
