"""seed family defaults and rules

Revision ID: 0004_seed_defaults_rules
Revises: 0003_defaults_schema
Create Date: 2026-02-16
"""

from __future__ import annotations

from datetime import date, datetime
import json

from alembic import op
import sqlalchemy as sa


revision = "0004_seed_defaults_rules"
down_revision = "0003_defaults_schema"
branch_labels = None
depends_on = None


FAMILY_ID = "4fa67dc2-a16f-4c5e-bd9e-a4f5cf8f3b12"
FAMILY_SETTINGS_ID = "113a00f8-9ad8-4697-94d2-72c7143890d9"
KIDS_TEMPLATE_ID = "dfab3e5f-74cb-4434-9f4f-fffb9f76f6f7"

RULE_ROWS = (
    {
        "id": "10bbf8b6-57cc-4fc9-b721-f53e28529e0d",
        "rule_key": "SENSITIVE_ONLY_PRIVATE_CHANNEL",
        "is_enabled": True,
        "config_json": {"applies_to": ["PARENT", "PARENT_ADMIN", "CHILD"]},
    },
    {
        "id": "6e69f1aa-87db-4f10-9f2b-c333f846a370",
        "rule_key": "ADULT_CONTENT_REQUIRES_OPT_IN",
        "is_enabled": True,
        "config_json": {"default_opt_in": False},
    },
    {
        "id": "29ec5f19-6955-4d64-a7ac-244fdd4bd2ec",
        "rule_key": "CHILD_ADULT_CONTENT_BLOCK",
        "is_enabled": True,
        "config_json": {"blocked_sensitivity": ["ADULT"]},
    },
)

MEMBER_ROWS = (
    {
        "id": "9fb3e9c8-9d3f-4f24-a9b2-2d503a8f57a1",
        "role": "PARENT",
        "display_name": "Melek",
        "birth_date": date(1988, 1, 17),
        "birth_year": 1988,
    },
    {
        "id": "f3911f7f-f053-4ad6-b92d-b7fa0e2ee810",
        "role": "PARENT_ADMIN",
        "display_name": "Mehmet",
        "birth_date": date(1987, 2, 1),
        "birth_year": 1987,
    },
    {
        "id": "5d5abf2f-e609-4d08-9435-f18de73adfd9",
        "role": "CHILD",
        "display_name": "Lina",
        "birth_date": date(2016, 9, 18),
        "birth_year": 2016,
    },
    {
        "id": "2ad30aad-8f46-4b35-aecf-16abf74a66b0",
        "role": "CHILD",
        "display_name": "Melina",
        "birth_date": date(2020, 3, 11),
        "birth_year": 2020,
    },
)

KIDS_TODAY_ITEMS = ["Dis fircala", "Cantani hazirla", "30 dk kitap oku"]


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
            "timezone": "Europe/Istanbul",
            "created_at": now,
        },
    )

    for member in MEMBER_ROWS:
        bind.execute(
            sa.text(
                """
                INSERT INTO members (id, family_id, role, display_name, birth_date, birth_year, is_active, created_at)
                VALUES (
                    CAST(:id AS uuid),
                    CAST(:family_id AS uuid),
                    CAST(:role AS member_role),
                    :display_name,
                    :birth_date,
                    :birth_year,
                    true,
                    :created_at
                )
                ON CONFLICT (id)
                DO UPDATE SET
                    family_id = EXCLUDED.family_id,
                    role = EXCLUDED.role,
                    display_name = EXCLUDED.display_name,
                    birth_date = EXCLUDED.birth_date,
                    birth_year = EXCLUDED.birth_year,
                    is_active = EXCLUDED.is_active
                """
            ),
            {
                "id": member["id"],
                "family_id": FAMILY_ID,
                "role": member["role"],
                "display_name": member["display_name"],
                "birth_date": member["birth_date"],
                "birth_year": member["birth_year"],
                "created_at": now,
            },
        )

    bind.execute(
        sa.text(
            """
            INSERT INTO family_settings (
                id,
                family_id,
                language,
                week_starts_on,
                quiet_hours_start,
                quiet_hours_end,
                created_at,
                updated_at
            )
            VALUES (
                CAST(:id AS uuid),
                CAST(:family_id AS uuid),
                :language,
                :week_starts_on,
                :quiet_hours_start,
                :quiet_hours_end,
                :created_at,
                :updated_at
            )
            ON CONFLICT (family_id)
            DO UPDATE SET
                language = EXCLUDED.language,
                week_starts_on = EXCLUDED.week_starts_on,
                quiet_hours_start = EXCLUDED.quiet_hours_start,
                quiet_hours_end = EXCLUDED.quiet_hours_end,
                updated_at = EXCLUDED.updated_at
            """
        ),
        {
            "id": FAMILY_SETTINGS_ID,
            "family_id": FAMILY_ID,
            "language": "tr",
            "week_starts_on": "MONDAY",
            "quiet_hours_start": "23:00:00",
            "quiet_hours_end": "07:30:00",
            "created_at": now,
            "updated_at": now,
        },
    )

    for rule in RULE_ROWS:
        bind.execute(
            sa.text(
                """
                INSERT INTO family_rules (id, family_id, rule_key, is_enabled, config_json, created_at, updated_at)
                VALUES (
                    CAST(:id AS uuid),
                    CAST(:family_id AS uuid),
                    :rule_key,
                    :is_enabled,
                    CAST(:config_json AS jsonb),
                    :created_at,
                    :updated_at
                )
                ON CONFLICT (family_id, rule_key)
                DO UPDATE SET
                    is_enabled = EXCLUDED.is_enabled,
                    config_json = EXCLUDED.config_json,
                    updated_at = EXCLUDED.updated_at
                """
            ),
            {
                "id": rule["id"],
                "family_id": FAMILY_ID,
                "rule_key": rule["rule_key"],
                "is_enabled": rule["is_enabled"],
                "config_json": json.dumps(rule["config_json"]),
                "created_at": now,
                "updated_at": now,
            },
        )

    bind.execute(
        sa.text(
            """
            INSERT INTO kids_templates (id, family_id, name, items_json, is_default, is_active, created_at, updated_at)
            VALUES (
                CAST(:id AS uuid),
                CAST(:family_id AS uuid),
                :name,
                CAST(:items_json AS jsonb),
                :is_default,
                :is_active,
                :created_at,
                :updated_at
            )
            ON CONFLICT (family_id, name)
            DO UPDATE SET
                items_json = EXCLUDED.items_json,
                is_default = EXCLUDED.is_default,
                is_active = EXCLUDED.is_active,
                updated_at = EXCLUDED.updated_at
            """
        ),
        {
            "id": KIDS_TEMPLATE_ID,
            "family_id": FAMILY_ID,
            "name": "varsayilan-gunluk",
            "items_json": json.dumps(KIDS_TODAY_ITEMS),
            "is_default": True,
            "is_active": True,
            "created_at": now,
            "updated_at": now,
        },
    )


def downgrade() -> None:
    bind = op.get_bind()
    bind.execute(
        sa.text(
            """
            DELETE FROM kids_templates
            WHERE family_id = CAST(:family_id AS uuid)
              AND name = :name
            """
        ),
        {"family_id": FAMILY_ID, "name": "varsayilan-gunluk"},
    )
    bind.execute(
        sa.text(
            """
            DELETE FROM family_rules
            WHERE family_id = CAST(:family_id AS uuid)
            """
        ),
        {"family_id": FAMILY_ID},
    )
    bind.execute(
        sa.text(
            """
            DELETE FROM family_settings
            WHERE family_id = CAST(:family_id AS uuid)
            """
        ),
        {"family_id": FAMILY_ID},
    )
