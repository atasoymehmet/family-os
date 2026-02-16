"""init family os schema

Revision ID: 0001_init_family_os
Revises:
Create Date: 2026-02-15
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0001_init_family_os"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")

    op.create_table(
        "families",
        sa.Column("id", sa.UUID(as_uuid=False), primary_key=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("timezone", sa.Text(), nullable=False, server_default="Europe/Istanbul"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )

    op.create_table(
        "members",
        sa.Column("id", sa.UUID(as_uuid=False), primary_key=True),
        sa.Column("family_id", sa.UUID(as_uuid=False), sa.ForeignKey("families.id"), nullable=False),
        sa.Column("role", sa.Enum("PARENT_ADMIN", "PARENT", "CHILD", name="member_role"), nullable=False),
        sa.Column("display_name", sa.Text(), nullable=False),
        sa.Column("birth_year", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )

    op.create_table(
        "channels",
        sa.Column("id", sa.UUID(as_uuid=False), primary_key=True),
        sa.Column("family_id", sa.UUID(as_uuid=False), sa.ForeignKey("families.id"), nullable=False),
        sa.Column("type", sa.Enum("FAMILY_GROUP", "PARENT_PRIVATE", name="channel_type"), nullable=False),
        sa.Column("telegram_chat_id", sa.BigInteger(), nullable=False, unique=True),
        sa.Column("member_id", sa.UUID(as_uuid=False), sa.ForeignKey("members.id"), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )

    op.create_table(
        "telegram_identities",
        sa.Column("id", sa.UUID(as_uuid=False), primary_key=True),
        sa.Column("member_id", sa.UUID(as_uuid=False), sa.ForeignKey("members.id"), nullable=True),
        sa.Column("telegram_user_id", sa.BigInteger(), nullable=False, unique=True),
        sa.Column("username", sa.Text(), nullable=True),
        sa.Column("linked_at", sa.DateTime(), nullable=False),
    )

    op.create_table(
        "daily_plans",
        sa.Column("id", sa.UUID(as_uuid=False), primary_key=True),
        sa.Column("family_id", sa.UUID(as_uuid=False), sa.ForeignKey("families.id"), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("status", sa.Enum("DRAFT", "APPROVED", name="daily_plan_status"), nullable=False),
        sa.Column("summary_text", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("approved_at", sa.DateTime(), nullable=True),
        sa.UniqueConstraint("family_id", "date", name="uq_family_date_plan"),
    )

    op.create_table(
        "tasks",
        sa.Column("id", sa.UUID(as_uuid=False), primary_key=True),
        sa.Column("family_id", sa.UUID(as_uuid=False), sa.ForeignKey("families.id"), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("category", sa.Enum("CHORES", "KIDS", "MEAL", "ADMIN", "SCHOOL", name="task_category"), nullable=False),
        sa.Column("assigned_to_member_id", sa.UUID(as_uuid=False), sa.ForeignKey("members.id"), nullable=True),
        sa.Column("status", sa.Enum("TODO", "DONE", "SKIPPED", name="task_status"), nullable=False),
        sa.Column("source", sa.Enum("TEMPLATE", "MANUAL", "ORCHESTRATOR", name="task_source"), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_tasks_family_date", "tasks", ["family_id", "date"])

    op.create_table(
        "nudge_preferences",
        sa.Column("id", sa.UUID(as_uuid=False), primary_key=True),
        sa.Column("member_id", sa.UUID(as_uuid=False), sa.ForeignKey("members.id"), nullable=False),
        sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("style", sa.Enum("ROMANTIC", "WARM", "PLAYFUL", "MINIMAL", name="nudge_style"), nullable=False),
        sa.Column("send_time_local", sa.Time(), nullable=False),
        sa.Column("quiet_hours_start", sa.Time(), nullable=False),
        sa.Column("quiet_hours_end", sa.Time(), nullable=False),
        sa.Column("adult_opt_in", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("adult_level", sa.Enum("FLIRTY", "ROMANTIC", "BOLDER", name="adult_level"), nullable=True),
    )

    op.create_table(
        "calendar_snapshots",
        sa.Column("id", sa.UUID(as_uuid=False), primary_key=True),
        sa.Column("family_id", sa.UUID(as_uuid=False), sa.ForeignKey("families.id"), nullable=False),
        sa.Column("member_id", sa.UUID(as_uuid=False), sa.ForeignKey("members.id"), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("source", sa.Enum("SCREENSHOT", name="snapshot_source"), nullable=False),
        sa.Column("image_storage_key", sa.Text(), nullable=False),
        sa.Column("extracted_busy_intervals_json", sa.JSON(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("status", sa.Enum("EXTRACTED", "CONFIRMED", "REJECTED", name="snapshot_status"), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_calendar_member_date_status", "calendar_snapshots", ["member_id", "date", "status"])

    op.create_table(
        "conversation_states",
        sa.Column("id", sa.UUID(as_uuid=False), primary_key=True),
        sa.Column("family_id", sa.UUID(as_uuid=False), sa.ForeignKey("families.id"), nullable=False),
        sa.Column("channel_id", sa.UUID(as_uuid=False), sa.ForeignKey("channels.id"), nullable=False),
        sa.Column("state_key", sa.String(length=128), nullable=False),
        sa.Column("state_payload", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_conversation_channel", "conversation_states", ["channel_id"])

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.UUID(as_uuid=False), primary_key=True),
        sa.Column("family_id", sa.UUID(as_uuid=False), sa.ForeignKey("families.id"), nullable=False),
        sa.Column("actor_member_id", sa.UUID(as_uuid=False), sa.ForeignKey("members.id"), nullable=True),
        sa.Column("action", sa.String(length=128), nullable=False),
        sa.Column("entity_type", sa.String(length=128), nullable=False),
        sa.Column("entity_id", sa.UUID(as_uuid=False), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_audit_family_created", "audit_logs", ["family_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_audit_family_created", table_name="audit_logs")
    op.drop_table("audit_logs")
    op.drop_index("ix_conversation_channel", table_name="conversation_states")
    op.drop_table("conversation_states")
    op.drop_index("ix_calendar_member_date_status", table_name="calendar_snapshots")
    op.drop_table("calendar_snapshots")
    op.drop_table("nudge_preferences")
    op.drop_index("ix_tasks_family_date", table_name="tasks")
    op.drop_table("tasks")
    op.drop_table("daily_plans")
    op.drop_table("telegram_identities")
    op.drop_table("channels")
    op.drop_table("members")
    op.drop_table("families")
