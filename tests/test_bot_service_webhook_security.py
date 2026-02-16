from __future__ import annotations

import importlib.util
from pathlib import Path

from fastapi.testclient import TestClient
import pytest


BOT_MAIN_PATH = Path(__file__).resolve().parents[1] / "apps" / "bot_service" / "main.py"
_SPEC = importlib.util.spec_from_file_location("bot_service_main", BOT_MAIN_PATH)
if _SPEC is None or _SPEC.loader is None:
    raise RuntimeError("Could not load bot service module")

bot_main = None
try:
    _candidate = importlib.util.module_from_spec(_SPEC)
    _SPEC.loader.exec_module(_candidate)
    bot_main = _candidate
except ModuleNotFoundError:
    bot_main = None

pytestmark = pytest.mark.skipif(bot_main is None, reason="bot service optional deps are not installed")


def test_webhook_rejects_wrong_secret(monkeypatch) -> None:
    assert bot_main is not None
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", "demo-secret")
    client = TestClient(bot_main.app)
    res = client.post(
        "/webhook/telegram",
        json={"message": {}},
        headers={"X-Telegram-Bot-Api-Secret-Token": "bad"},
    )
    assert res.status_code == 401


def test_webhook_accepts_correct_secret(monkeypatch) -> None:
    assert bot_main is not None
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", "demo-secret")
    client = TestClient(bot_main.app)
    res = client.post(
        "/webhook/telegram",
        json={"message": {}},
        headers={"X-Telegram-Bot-Api-Secret-Token": "demo-secret"},
    )
    assert res.status_code == 200
