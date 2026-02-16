"""seed default Atasoylar family data

Revision ID: 0002_seed_atasoylar
Revises: 0001_init_family_os
Create Date: 2026-02-16
"""

from __future__ import annotations

from datetime import datetime

from alembic import op
import sqlalchemy as sa


revision = "0002_seed_atasoylar"
down_revision = "0001_init_family_os"
branch_labels = None
depends_on = None


FAMILY_ID = "4fa67dc2-a16f-4c5e-bd9e-a4f5cf8f3b12"
MEMBER_ROWS = (
    {
        "id": "9fb3e9c8-9d3f-4f24-a9b2-2d503a8f57a1",
        "role": "PARENT",
        "display_name": "Mehmet",
        "birth_year": 1987,
        "is_active": True,
    },
    {
        "id": "f3911f7f-f053-4ad6-b92d-b7fa0e2ee810",
        "role": "PARENT_ADMIN",
        "display_name": "Melek",
        "birth_year": 1988,
        "is_active": True,
    },
    {
        "id": "5d5abf2f-e609-4d08-9435-f18de73adfd9",
        "role": "CHILD",
        "display_name": "Lina",
        "birth_year": 2016,
        "is_active": True,
    },
    {
        "id": "2ad30aad-8f46-4b35-aecf-16abf74a66b0",
        "role": "CHILD",
        "display_name": "Melina",
        "birth_year": 2020,
        "is_active": True,
    },
)


def upgrade() -> None:
    bind = op.get_bind()
    now = datetime.utcnow()

    bind.execute(
        sa.text(
            """
            INSERT INTO families (id, name, timezone, created_at)
            VALUES (CAST(:id AS uuid), :name, :timezone, :created_at)
            ON CONFLICT (id)
            DO UPDATE SET
                name = EXCLUDED.name,
                timezone = EXCLUDED.timezone
            """
        ),
        {
            "id": FAMILY_ID,
            "name": "Atasoylar Ailesi",
            "timezone": "Antalya",
            "created_at": now,
        },
    )

    for member in MEMBER_ROWS:
        bind.execute(
            sa.text(
                """
                INSERT INTO members (id, family_id, role, display_name, birth_year, is_active, created_at)
                VALUES (
                    CAST(:id AS uuid),
                    CAST(:family_id AS uuid),
                    CAST(:role AS member_role),
                    :display_name,
                    :birth_year,
                    :is_active,
                    :created_at
                )
                ON CONFLICT (id)
                DO UPDATE SET
                    family_id = EXCLUDED.family_id,
                    role = EXCLUDED.role,
                    display_name = EXCLUDED.display_name,
                    birth_year = EXCLUDED.birth_year,
                    is_active = EXCLUDED.is_active
                """
            ),
            {
                "id": member["id"],
                "family_id": FAMILY_ID,
                "role": member["role"],
                "display_name": member["display_name"],
                "birth_year": member["birth_year"],
                "is_active": member["is_active"],
                "created_at": now,
            },
        )


def downgrade() -> None:
    bind = op.get_bind()
    bind.execute(
        sa.text(
            """
            DELETE FROM members
            WHERE id IN (
                CAST(:id1 AS uuid),
                CAST(:id2 AS uuid),
                CAST(:id3 AS uuid),
                CAST(:id4 AS uuid)
            )
            """
        ),
        {
            "id1": MEMBER_ROWS[0]["id"],
            "id2": MEMBER_ROWS[1]["id"],
            "id3": MEMBER_ROWS[2]["id"],
            "id4": MEMBER_ROWS[3]["id"],
        },
    )
    bind.execute(
        sa.text("DELETE FROM families WHERE id = CAST(:id AS uuid)"),
        {"id": FAMILY_ID},
    )
