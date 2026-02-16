"""add birth date and default settings schema

Revision ID: 0003_defaults_schema
Revises: 0002_seed_atasoylar
Create Date: 2026-02-16
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0003_defaults_schema"
down_revision = "0002_seed_atasoylar"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("members", sa.Column("birth_date", sa.Date(), nullable=True))

    op.create_table(
        "family_settings",
        sa.Column("id", sa.UUID(as_uuid=False), primary_key=True),
        sa.Column("family_id", sa.UUID(as_uuid=False), sa.ForeignKey("families.id"), nullable=False),
        sa.Column("language", sa.String(length=32), nullable=False),
        sa.Column("week_starts_on", sa.String(length=16), nullable=False),
        sa.Column("quiet_hours_start", sa.Time(), nullable=False),
        sa.Column("quiet_hours_end", sa.Time(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("family_id", name="uq_family_settings_family"),
    )

    op.create_table(
        "family_rules",
        sa.Column("id", sa.UUID(as_uuid=False), primary_key=True),
        sa.Column("family_id", sa.UUID(as_uuid=False), sa.ForeignKey("families.id"), nullable=False),
        sa.Column("rule_key", sa.String(length=128), nullable=False),
        sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("config_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("family_id", "rule_key", name="uq_family_rule_key"),
    )
    op.create_index("ix_family_rules_family_id", "family_rules", ["family_id"])

    op.create_table(
        "kids_templates",
        sa.Column("id", sa.UUID(as_uuid=False), primary_key=True),
        sa.Column("family_id", sa.UUID(as_uuid=False), sa.ForeignKey("families.id"), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("items_json", sa.JSON(), nullable=False),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("family_id", "name", name="uq_kids_template_name"),
    )
    op.create_index("ix_kids_templates_family_id", "kids_templates", ["family_id"])


def downgrade() -> None:
    op.drop_index("ix_kids_templates_family_id", table_name="kids_templates")
    op.drop_table("kids_templates")
    op.drop_index("ix_family_rules_family_id", table_name="family_rules")
    op.drop_table("family_rules")
    op.drop_table("family_settings")
    op.drop_column("members", "birth_date")
