from __future__ import annotations

import importlib.util
from pathlib import Path

from fastapi.testclient import TestClient


BOT_MAIN_PATH = Path(__file__).resolve().parents[1] / "apps" / "bot_service" / "main.py"
_SPEC = importlib.util.spec_from_file_location("bot_service_main", BOT_MAIN_PATH)
if _SPEC is None or _SPEC.loader is None:
    raise RuntimeError("Could not load bot service module")
bot_main = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(bot_main)


def test_bot_service_handles_dinner_vote_callback_without_core_api(monkeypatch) -> None:
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", "demo-secret")
    monkeypatch.setenv("DINNER_DEFAULT_FAMILY_ID", "f1")
    monkeypatch.delenv("CORE_API_BASE", raising=False)

    with TestClient(bot_main.app) as client:
        response = client.post(
            "/webhook/telegram",
            headers={"X-Telegram-Bot-Api-Secret-Token": "demo-secret"},
            json={
                "callback_query": {
                    "id": "cb1",
                    "data": "DINNER_VOTE|plan-1|p1|APPROVE",
                }
            },
        )

    assert response.status_code == 200
    body = response.json()
    assert body["vote"]["status"] == "queued"
    assert body["vote"]["plan_id"] == "plan-1"
