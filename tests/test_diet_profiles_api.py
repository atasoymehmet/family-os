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


def test_get_diet_profiles_returns_family_rows(monkeypatch: pytest.MonkeyPatch) -> None:
    assert core_main is not None
    monkeypatch.setenv("AUTO_MIGRATE_ON_STARTUP", "false")

    def fake_auth(_x_parent_session: str | None = None) -> dict[str, str]:
        return {"token": "parent-t", "family_id": "f1"}

    def fake_query_all(_query: str, _params: dict[str, object]) -> list[dict[str, object]]:
        return [
            {
                "member_id": "m1",
                "diet_type": "KETO",
                "allergens_json": ["nuts"],
                "restrictions_json": ["no_sugar"],
                "macro_targets_json": {"protein": 120},
                "notes": "protein focused",
            }
        ]

    original_auth = core_main.require_parent_auth
    core_main.app.dependency_overrides[original_auth] = fake_auth
    monkeypatch.setattr(core_main, "_query_all", fake_query_all)

    with TestClient(core_main.app) as client:
        response = client.get("/api/planning/diet-profiles", params={"family_id": "f1"}, headers={"x-parent-session": "parent-t"})

    core_main.app.dependency_overrides.clear()
    assert response.status_code == 200
    assert response.json()["profiles"][0]["diet_type"] == "KETO"


def test_put_diet_profile_upserts(monkeypatch: pytest.MonkeyPatch) -> None:
    assert core_main is not None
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
        response = client.put(
            "/api/planning/diet-profile/m1",
            headers={"x-parent-session": "parent-t"},
            json={
                "family_id": "f1",
                "diet_type": "KETO",
                "allergens": ["nuts"],
                "restrictions": ["no_sugar"],
                "macro_targets": {"protein": 120},
                "notes": "protein focused",
            },
        )

    core_main.app.dependency_overrides.clear()
    assert response.status_code == 200
    assert captured
    assert captured[0]["diet_type"] == "KETO"


def test_put_diet_profile_rejects_family_scope_mismatch(monkeypatch: pytest.MonkeyPatch) -> None:
    assert core_main is not None
    monkeypatch.setenv("AUTO_MIGRATE_ON_STARTUP", "false")

    def fake_auth(_x_parent_session: str | None = None) -> dict[str, str]:
        return {"token": "parent-t", "family_id": "f1"}

    monkeypatch.setattr(core_main, "_resolve_member_family_id", lambda _member_id: "f2")
    original_auth = core_main.require_parent_auth
    core_main.app.dependency_overrides[original_auth] = fake_auth

    with TestClient(core_main.app) as client:
        response = client.put(
            "/api/planning/diet-profile/m1",
            headers={"x-parent-session": "parent-t"},
            json={
                "family_id": "f1",
                "diet_type": "KETO",
                "allergens": [],
                "restrictions": [],
                "macro_targets": {},
                "notes": None,
            },
        )

    core_main.app.dependency_overrides.clear()
    assert response.status_code == 403
