from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace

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


def test_create_task_normalizes_panel_source_to_manual(monkeypatch: pytest.MonkeyPatch) -> None:
    assert core_main is not None
    monkeypatch.setenv("AUTO_MIGRATE_ON_STARTUP", "false")

    captured: list[dict[str, object]] = []

    def fake_execute(_query: str, params: dict[str, object]) -> None:
        captured.append(params)

    monkeypatch.setattr(core_main, "_execute", fake_execute)

    with TestClient(core_main.app) as client:
        response = client.post(
            "/api/tasks",
            json={
                "family_id": "f1",
                "date_query": "2026-02-16",
                "title": "Yeni gorev",
                "category": "CHORES",
                "assigned_to_member_id": None,
                "source": "PANEL",
            },
        )

    assert response.status_code == 200
    assert captured
    assert captured[0]["source"] == "MANUAL"


def test_assign_worker_uses_supported_task_source(monkeypatch: pytest.MonkeyPatch) -> None:
    assert core_main is not None
    monkeypatch.setenv("AUTO_MIGRATE_ON_STARTUP", "false")

    updates: list[str] = []

    def fake_query_all(_query: str, _params: dict[str, object]) -> list[dict[str, object]]:
        return [{"id": "task-1"}]

    def fake_pick(_family_id: str, _date_query: str) -> str | None:
        return "member-1"

    def fake_execute(query: str, _params: dict[str, object]) -> None:
        updates.append(query)

    monkeypatch.setattr(core_main, "_query_all", fake_query_all)
    monkeypatch.setattr(core_main, "_pick_best_member_for_task", fake_pick)
    monkeypatch.setattr(core_main, "_execute", fake_execute)

    result = core_main._assign_open_tasks_worker("f1", "2026-02-16")
    assert result["assigned_count"] == 1
    assert updates
    assert "source = 'ORCHESTRATOR'" in updates[0]


def test_suggestions_apply_uses_supported_task_source(monkeypatch: pytest.MonkeyPatch) -> None:
    assert core_main is not None
    monkeypatch.setenv("AUTO_MIGRATE_ON_STARTUP", "false")

    executed: list[str] = []

    def fake_execute(query: str, _params: dict[str, object]) -> None:
        executed.append(query)

    monkeypatch.setattr(core_main, "_execute", fake_execute)

    class DummySuggestion:
        def model_dump(self) -> dict[str, str]:
            return {
                "title": "Laundry",
                "assigned_to_member_id": "member-1",
                "reason": "balanced",
            }

    payload = SimpleNamespace(
        family_id="f1",
        date_query="2026-02-16",
        suggestions=[DummySuggestion()],
    )

    result = core_main.task_suggestions_apply(payload, session={"token": "parent-t", "family_id": "f1"})
    assert result["status"] == "applied"
    assert executed
    assert "'ORCHESTRATOR'" in executed[0]
