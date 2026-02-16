from __future__ import annotations

import importlib.util
import os
from pathlib import Path

from fastapi.testclient import TestClient
import pytest


RUN_DB_TESTS = os.getenv("RUN_CORE_DB_TESTS") == "1"

CORE_MAIN_PATH = Path(__file__).resolve().parents[1] / "apps" / "core_api" / "app" / "main.py"
_SPEC = importlib.util.spec_from_file_location("core_api_main_db", CORE_MAIN_PATH)
if _SPEC is None or _SPEC.loader is None:
    raise RuntimeError("Could not load core API module")

core_main = None
try:
    _candidate = importlib.util.module_from_spec(_SPEC)
    _SPEC.loader.exec_module(_candidate)
    core_main = _candidate
except ModuleNotFoundError:
    core_main = None

pytestmark = pytest.mark.skipif(
    (not RUN_DB_TESTS) or (core_main is None),
    reason="DB integration tests require RUN_CORE_DB_TESTS=1 and core deps",
)


SEEDED_FAMILY_ID = "4fa67dc2-a16f-4c5e-bd9e-a4f5cf8f3b12"


def _login(client: TestClient) -> str:
    response = client.post(
        "/api/auth/pin/login",
        json={"family_id": SEEDED_FAMILY_ID, "pin": "1234"},
    )
    assert response.status_code == 200
    token = response.json()["session"]
    assert isinstance(token, str)
    assert token.startswith("parent-")
    return token


def test_db_backed_session_lifecycle() -> None:
    assert core_main is not None
    with TestClient(core_main.app) as client:
        token = _login(client)
        logout_ok = client.post("/api/auth/logout", headers={"x-parent-session": token})
        assert logout_ok.status_code == 200

        logout_again = client.post("/api/auth/logout", headers={"x-parent-session": token})
        assert logout_again.status_code == 401


def test_db_family_scope_blocks_cross_family_write() -> None:
    assert core_main is not None
    with TestClient(core_main.app) as client:
        token = _login(client)

        blocked = client.post(
            "/api/kids/templates",
            headers={"x-parent-session": token},
            json={
                "family_id": "11111111-1111-1111-1111-111111111111",
                "name": "cross-family-template",
                "items": ["test"],
                "is_default": False,
                "is_active": True,
            },
        )
        assert blocked.status_code == 403

        allowed = client.post(
            "/api/kids/templates",
            headers={"x-parent-session": token},
            json={
                "family_id": SEEDED_FAMILY_ID,
                "name": "same-family-template",
                "items": ["item1", "item2"],
                "is_default": False,
                "is_active": True,
            },
        )
        assert allowed.status_code == 200
