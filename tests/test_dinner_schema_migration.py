from __future__ import annotations

from pathlib import Path


MODELS_PATH = Path(__file__).resolve().parents[1] / "apps" / "core_api" / "app" / "models.py"
MIGRATION_PATH = Path(__file__).resolve().parents[1] / "apps" / "core_api" / "alembic" / "versions" / "0008_add_dinner_planning.py"


def test_dinner_planning_migration_exists() -> None:
    assert MIGRATION_PATH.exists()


def test_models_include_dinner_domain_tables() -> None:
    text = MODELS_PATH.read_text(encoding="utf-8")
    for attr in [
        "MemberDietProfile",
        "DinnerPlan",
        "DinnerPlanCandidate",
        "DinnerApprovalVote",
        "DinnerHistory",
        "ShoppingList",
    ]:
        assert f"class {attr}(Base):" in text


def test_migration_has_unique_vote_per_parent_per_plan() -> None:
    text = MIGRATION_PATH.read_text(encoding="utf-8")
    assert "uq_dinner_approval_vote_plan_member" in text
