"""add dinner planning schema

Revision ID: 0008_add_dinner_planning
Revises: 0007_sync_gamify
Create Date: 2026-02-17
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0008_add_dinner_planning"
down_revision = "0007_sync_gamify"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "member_diet_profiles",
        sa.Column("id", sa.UUID(as_uuid=False), primary_key=True),
        sa.Column("family_id", sa.UUID(as_uuid=False), sa.ForeignKey("families.id"), nullable=False),
        sa.Column("member_id", sa.UUID(as_uuid=False), sa.ForeignKey("members.id"), nullable=False),
        sa.Column("diet_type", sa.String(length=32), nullable=False, server_default="NONE"),
        sa.Column("allergens_json", sa.JSON(), nullable=False),
        sa.Column("restrictions_json", sa.JSON(), nullable=False),
        sa.Column("macro_targets_json", sa.JSON(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("member_id", name="uq_member_diet_profile_member"),
    )
    op.create_index("ix_member_diet_profiles_family_id", "member_diet_profiles", ["family_id"])

    op.create_table(
        "dinner_plans",
        sa.Column("id", sa.UUID(as_uuid=False), primary_key=True),
        sa.Column("family_id", sa.UUID(as_uuid=False), sa.ForeignKey("families.id"), nullable=False),
        sa.Column("plan_date", sa.Date(), nullable=False),
        sa.Column("attempt_no", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("chosen_meal_name", sa.Text(), nullable=True),
        sa.Column("ai_reasoning_summary", sa.Text(), nullable=True),
        sa.Column("response_deadline_at", sa.DateTime(), nullable=False),
        sa.Column("cutoff_at", sa.DateTime(), nullable=False),
        sa.Column("decision_reason", sa.String(length=64), nullable=True),
        sa.Column("finalized_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("family_id", "plan_date", "attempt_no", name="uq_dinner_plan_family_date_attempt"),
    )
    op.create_index("ix_dinner_plans_family_date", "dinner_plans", ["family_id", "plan_date"])

    op.create_table(
        "dinner_plan_candidates",
        sa.Column("id", sa.UUID(as_uuid=False), primary_key=True),
        sa.Column("dinner_plan_id", sa.UUID(as_uuid=False), sa.ForeignKey("dinner_plans.id"), nullable=False),
        sa.Column("meal_name", sa.Text(), nullable=False),
        sa.Column("ingredients_json", sa.JSON(), nullable=False),
        sa.Column("nutrition_meta_json", sa.JSON(), nullable=False),
        sa.Column("similarity_score", sa.Float(), nullable=False),
        sa.Column("is_selected", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_dinner_plan_candidates_plan_id", "dinner_plan_candidates", ["dinner_plan_id"])

    op.create_table(
        "dinner_approval_votes",
        sa.Column("id", sa.UUID(as_uuid=False), primary_key=True),
        sa.Column("dinner_plan_id", sa.UUID(as_uuid=False), sa.ForeignKey("dinner_plans.id"), nullable=False),
        sa.Column("family_id", sa.UUID(as_uuid=False), sa.ForeignKey("families.id"), nullable=False),
        sa.Column("member_id", sa.UUID(as_uuid=False), sa.ForeignKey("members.id"), nullable=False),
        sa.Column("vote", sa.String(length=16), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("voted_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("dinner_plan_id", "member_id", name="uq_dinner_approval_vote_plan_member"),
    )
    op.create_index("ix_dinner_approval_votes_plan_id", "dinner_approval_votes", ["dinner_plan_id"])

    op.create_table(
        "dinner_history",
        sa.Column("id", sa.UUID(as_uuid=False), primary_key=True),
        sa.Column("family_id", sa.UUID(as_uuid=False), sa.ForeignKey("families.id"), nullable=False),
        sa.Column("source_plan_id", sa.UUID(as_uuid=False), sa.ForeignKey("dinner_plans.id"), nullable=True),
        sa.Column("served_date", sa.Date(), nullable=False),
        sa.Column("meal_name", sa.Text(), nullable=False),
        sa.Column("ingredients_json", sa.JSON(), nullable=False),
        sa.Column("diet_fit_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_dinner_history_family_served_date", "dinner_history", ["family_id", "served_date"])

    op.create_table(
        "shopping_lists",
        sa.Column("id", sa.UUID(as_uuid=False), primary_key=True),
        sa.Column("family_id", sa.UUID(as_uuid=False), sa.ForeignKey("families.id"), nullable=False),
        sa.Column("dinner_plan_id", sa.UUID(as_uuid=False), sa.ForeignKey("dinner_plans.id"), nullable=False),
        sa.Column("items_json", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("sent_to_telegram_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("dinner_plan_id", name="uq_shopping_list_plan"),
    )
    op.create_index("ix_shopping_lists_family_id", "shopping_lists", ["family_id"])


def downgrade() -> None:
    op.drop_index("ix_shopping_lists_family_id", table_name="shopping_lists")
    op.drop_table("shopping_lists")
    op.drop_index("ix_dinner_history_family_served_date", table_name="dinner_history")
    op.drop_table("dinner_history")
    op.drop_index("ix_dinner_approval_votes_plan_id", table_name="dinner_approval_votes")
    op.drop_table("dinner_approval_votes")
    op.drop_index("ix_dinner_plan_candidates_plan_id", table_name="dinner_plan_candidates")
    op.drop_table("dinner_plan_candidates")
    op.drop_index("ix_dinner_plans_family_date", table_name="dinner_plans")
    op.drop_table("dinner_plans")
    op.drop_index("ix_member_diet_profiles_family_id", table_name="member_diet_profiles")
    op.drop_table("member_diet_profiles")
