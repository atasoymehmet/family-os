from __future__ import annotations

import importlib.util
from datetime import datetime
from pathlib import Path
import sys

from fastapi.testclient import TestClient


CORE_MAIN_PATH = Path(__file__).resolve().parents[1] / "apps" / "core_api" / "app" / "main.py"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_SPEC = importlib.util.spec_from_file_location("core_api_main", CORE_MAIN_PATH)
if _SPEC is None or _SPEC.loader is None:
    raise RuntimeError("Could not load core API module")

core_main = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(core_main)


def test_dinner_vote_endpoint_persists_single_parent_vote(monkeypatch) -> None:
    monkeypatch.setenv("AUTO_MIGRATE_ON_STARTUP", "false")

    def fake_auth(_x_parent_session: str | None = None) -> dict[str, str]:
        return {"token": "parent-t", "family_id": "f1"}

    captured: list[dict[str, object]] = []

    def fake_execute(_query: str, params: dict[str, object]) -> None:
        captured.append(params)

    monkeypatch.setattr(core_main, "_resolve_member_family_id", lambda _member_id: "f1")
    monkeypatch.setattr(core_main, "_execute", fake_execute)
    original_auth = core_main.require_parent_auth
    core_main.app.dependency_overrides[original_auth] = fake_auth

    with TestClient(core_main.app) as client:
        response = client.post(
            "/api/planning/dinner/plan-1/vote",
            headers={"x-parent-session": "parent-t"},
            json={"family_id": "f1", "member_id": "p1", "vote": "APPROVE", "note": "ok"},
        )

    core_main.app.dependency_overrides.clear()
    assert response.status_code == 200
    assert captured
    assert captured[0]["vote"] == "APPROVE"


def test_dinner_finalize_creates_shopping_list_when_finalized(monkeypatch) -> None:
    monkeypatch.setenv("AUTO_MIGRATE_ON_STARTUP", "false")

    executed_queries: list[str] = []

    def fake_auth(_x_parent_session: str | None = None) -> dict[str, str]:
        return {"token": "parent-t", "family_id": "f1"}

    def fake_query_one(query: str, _params: dict[str, object]) -> dict[str, object] | None:
        if "FROM dinner_plans" in query:
            return {
                "id": "plan-1",
                "family_id": "f1",
                "attempt_no": 1,
                "response_deadline_at": datetime(2026, 2, 17, 9, 30),
                "cutoff_at": datetime(2026, 2, 17, 11, 0),
                "chosen_meal_name": "Firinda Somon ve Sebze",
            }
        if "FROM dinner_plan_candidates" in query:
            return {"ingredients_json": [{"name": "somon", "quantity": "1"}]}
        return None

    def fake_query_all(_query: str, _params: dict[str, object]) -> list[dict[str, object]]:
        return [{"member_id": "p1", "vote": "APPROVE"}]

    def fake_execute(query: str, _params: dict[str, object]) -> None:
        executed_queries.append(query)

    monkeypatch.setattr(core_main, "_query_one", fake_query_one)
    monkeypatch.setattr(core_main, "_query_all", fake_query_all)
    monkeypatch.setattr(core_main, "_execute", fake_execute)
    monkeypatch.setattr(
        core_main,
        "evaluate_decision",
        lambda **_kwargs: {"status": "APPROVED_SINGLE_RESPONSE", "finalized": True},
    )
    original_auth = core_main.require_parent_auth
    core_main.app.dependency_overrides[original_auth] = fake_auth

    with TestClient(core_main.app) as client:
        response = client.post(
            "/api/planning/dinner/plan-1/finalize",
            headers={"x-parent-session": "parent-t"},
            json={"family_id": "f1", "now_iso": "2026-02-17T09:31:00"},
        )

    core_main.app.dependency_overrides.clear()
    assert response.status_code == 200
    assert any("INSERT INTO shopping_lists" in query for query in executed_queries)
