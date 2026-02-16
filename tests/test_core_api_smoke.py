from __future__ import annotations

import importlib.util
from pathlib import Path

from fastapi.testclient import TestClient
import pytest


CORE_MAIN_PATH = Path(__file__).resolve().parents[1] / "apps" / "core_api" / "app" / "main.py"
_SPEC = importlib.util.spec_from_file_location("core_api_main", CORE_MAIN_PATH)
if _SPEC is None or _SPEC.loader is None:
    raise RuntimeError("Could not load core API module")

core_main = None
try:
    _candidate = importlib.util.module_from_spec(_SPEC)
    _SPEC.loader.exec_module(_candidate)
    core_main = _candidate
except ModuleNotFoundError:
    core_main = None

pytestmark = pytest.mark.skipif(core_main is None, reason="core API optional deps are not installed")


def test_core_api_telegram_ingest_route(monkeypatch) -> None:
    assert core_main is not None
    monkeypatch.setenv("AUTO_MIGRATE_ON_STARTUP", "false")
    with TestClient(core_main.app) as client:
        response = client.post(
            "/api/telegram/ingest",
            json={
                "telegram_chat_id": 1,
                "telegram_user_id": 2,
                "message_text": "/setup",
                "attachments": [],
            },
        )
    assert response.status_code == 200
    assert isinstance(response.json().get("actions"), list)


def test_core_api_family_read_route_with_stubbed_db(monkeypatch) -> None:
    assert core_main is not None
    monkeypatch.setenv("AUTO_MIGRATE_ON_STARTUP", "false")

    def fake_query_one(_query: str, _params: dict[str, object]) -> dict[str, object] | None:
        return {"id": "f1", "name": "Atasoylar Ailesi", "timezone": "Europe/Istanbul"}

    monkeypatch.setattr(core_main, "_query_one", fake_query_one)

    with TestClient(core_main.app) as client:
        response = client.get("/api/family", params={"family_id": "f1"})
    assert response.status_code == 200
    assert response.json()["name"] == "Atasoylar Ailesi"


def test_core_api_kids_today_with_template(monkeypatch) -> None:
    assert core_main is not None
    monkeypatch.setenv("AUTO_MIGRATE_ON_STARTUP", "false")

    def fake_query_one(_query: str, _params: dict[str, object]) -> dict[str, object] | None:
        return {"items_json": ["Dis fircala", "Cantani hazirla"]}

    monkeypatch.setattr(core_main, "_query_one", fake_query_one)

    with TestClient(core_main.app) as client:
        response = client.get("/api/kids/today", headers={"x-kids-token": "kids-token"})
    assert response.status_code == 200
    assert response.json()["items"] == ["Dis fircala", "Cantani hazirla"]


def test_core_api_parent_session_login_logout(monkeypatch) -> None:
    assert core_main is not None
    monkeypatch.setenv("AUTO_MIGRATE_ON_STARTUP", "false")

    sessions: set[str] = set()

    def fake_query_one(query: str, params: dict[str, object]) -> dict[str, object] | None:
        if "FROM family_auth_pins" in query:
            return {"pin": "1234"}
        if "FROM parent_sessions" in query:
            token = str(params.get("token", ""))
            if token in sessions:
                return {"token": token, "family_id": "f1"}
            return None
        return None

    def fake_execute(query: str, params: dict[str, object]) -> None:
        if "INSERT INTO parent_sessions" in query:
            sessions.add(str(params["token"]))
        if "DELETE FROM parent_sessions" in query and "token" in params:
            sessions.discard(str(params["token"]))

    monkeypatch.setattr(core_main, "_query_one", fake_query_one)
    monkeypatch.setattr(core_main, "_execute", fake_execute)

    with TestClient(core_main.app) as client:
        login = client.post("/api/auth/pin/login", json={"family_id": "f1", "pin": "1234"})
        assert login.status_code == 200
        session_token = login.json()["session"]

        logout_ok = client.post("/api/auth/logout", headers={"x-parent-session": session_token})
        assert logout_ok.status_code == 200

        logout_again = client.post("/api/auth/logout", headers={"x-parent-session": session_token})
        assert logout_again.status_code == 401


def test_core_api_task_suggestions_endpoint(monkeypatch) -> None:
    assert core_main is not None
    monkeypatch.setenv("AUTO_MIGRATE_ON_STARTUP", "false")

    def fake_auth(_x_parent_session: str | None = None) -> dict[str, str]:
        return {"token": "parent-t", "family_id": "f1"}

    def fake_suggestions(_family_id: str, _date_query: str) -> list[dict[str, object]]:
        return [{"title": "Laundry", "assigned_to_member_id": "m1", "reason": "balanced"}]

    original_auth = core_main.require_parent_auth
    monkeypatch.setattr(core_main, "_generate_task_suggestions", fake_suggestions)
    core_main.app.dependency_overrides[original_auth] = fake_auth

    with TestClient(core_main.app) as client:
        response = client.get(
            "/api/tasks/suggestions",
            params={"family_id": "f1", "date_query": "2026-02-16"},
            headers={"x-parent-session": "parent-t"},
        )
    core_main.app.dependency_overrides.clear()
    assert response.status_code == 200
    assert response.json()["suggestions"][0]["title"] == "Laundry"


def test_core_api_kids_done_returns_gamification(monkeypatch) -> None:
    assert core_main is not None
    monkeypatch.setenv("AUTO_MIGRATE_ON_STARTUP", "false")

    def fake_gamify(**_kwargs) -> dict[str, object]:
        return {
            "points_gain": 10,
            "total_points": 120,
            "current_streak": 4,
            "best_streak": 6,
            "completed_day": False,
        }

    monkeypatch.setattr(core_main, "_update_kids_gamification", fake_gamify)

    with TestClient(core_main.app) as client:
        response = client.post(
            "/api/kids/today/items/1/done",
            headers={"x-kids-token": "kids-token"},
            json={"family_id": "f1", "member_id": "m1", "item_title": "Dis fircala", "points": 10},
        )
    assert response.status_code == 200
    assert response.json()["total_points"] == 120


def test_core_api_create_task_and_assign_worker(monkeypatch) -> None:
    assert core_main is not None
    monkeypatch.setenv("AUTO_MIGRATE_ON_STARTUP", "false")

    def fake_auth(_x_parent_session: str | None = None) -> dict[str, str]:
        return {"token": "parent-t", "family_id": "f1"}

    def fake_execute(_query: str, _params: dict[str, object]) -> None:
        return None

    def fake_assign(_family_id: str, _date_query: str) -> dict[str, int]:
        return {"open_count": 2, "assigned_count": 2}

    original_auth = core_main.require_parent_auth
    monkeypatch.setattr(core_main, "_execute", fake_execute)
    monkeypatch.setattr(core_main, "_assign_open_tasks_worker", fake_assign)
    core_main.app.dependency_overrides[original_auth] = fake_auth

    with TestClient(core_main.app) as client:
        created = client.post(
            "/api/tasks",
            json={
                "family_id": "f1",
                "date_query": "2026-02-16",
                "title": "New Task",
                "category": "CHORES",
                "assigned_to_member_id": None,
                "source": "PANEL",
            },
        )
        assert created.status_code == 200
        assert created.json()["assigned_to_member_id"] is None

        assigned = client.post(
            "/api/tasks/assign/worker",
            params={"family_id": "f1", "date_query": "2026-02-16"},
            headers={"x-parent-session": "parent-t"},
        )
        assert assigned.status_code == 200
        assert assigned.json()["assigned_count"] == 2

    core_main.app.dependency_overrides.clear()
