"""add family auth pins table and seed

Revision ID: 0005_family_auth_pins
Revises: 0004_seed_defaults_rules
Create Date: 2026-02-16
"""

from __future__ import annotations

from datetime import datetime

from alembic import op
import sqlalchemy as sa


revision = "0005_family_auth_pins"
down_revision = "0004_seed_defaults_rules"
branch_labels = None
depends_on = None


FAMILY_ID = "4fa67dc2-a16f-4c5e-bd9e-a4f5cf8f3b12"
FAMILY_AUTH_PIN_ID = "c11eb6fe-f0c2-49ca-a4c7-58f88be910f7"


def upgrade() -> None:
    op.create_table(
        "family_auth_pins",
        sa.Column("id", sa.UUID(as_uuid=False), primary_key=True),
        sa.Column("family_id", sa.UUID(as_uuid=False), sa.ForeignKey("families.id"), nullable=False),
        sa.Column("pin", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("family_id", name="uq_family_auth_pin_family"),
    )

    now = datetime.utcnow()
    bind = op.get_bind()
    bind.execute(
        sa.text(
            """
            INSERT INTO family_auth_pins (id, family_id, pin, created_at, updated_at)
            VALUES (
                CAST(:id AS uuid),
                CAST(:family_id AS uuid),
                :pin,
                :created_at,
                :updated_at
            )
            ON CONFLICT (family_id)
            DO UPDATE SET
                pin = EXCLUDED.pin,
                updated_at = EXCLUDED.updated_at
            """
        ),
        {
            "id": FAMILY_AUTH_PIN_ID,
            "family_id": FAMILY_ID,
            "pin": "1234",
            "created_at": now,
            "updated_at": now,
        },
    )


def downgrade() -> None:
    op.drop_table("family_auth_pins")
