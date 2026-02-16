from __future__ import annotations

import os
import httpx
import importlib.util
from pathlib import Path

from fastapi import FastAPI
from fastapi import Header, HTTPException

from family_os.bot_service import parse_update_to_ingest, render_telegram_calls
from family_os.telegram_router import route_telegram_message
from family_os.store import STORE

try:
    from apps.core_api.app.dinner_telegram import parse_vote_callback_data
except ModuleNotFoundError:  # pragma: no cover - direct module loading in tests
    DINNER_TELEGRAM_PATH = Path(__file__).resolve().parents[1] / "core_api" / "app" / "dinner_telegram.py"
    _DINNER_SPEC = importlib.util.spec_from_file_location("dinner_telegram", DINNER_TELEGRAM_PATH)
    if _DINNER_SPEC is None or _DINNER_SPEC.loader is None:
        raise RuntimeError("Could not load dinner telegram helper module")
    _dinner_module = importlib.util.module_from_spec(_DINNER_SPEC)
    _DINNER_SPEC.loader.exec_module(_dinner_module)
    parse_vote_callback_data = _dinner_module.parse_vote_callback_data


app = FastAPI(title="Family OS Bot Service")


def _validate_secret(token: str | None) -> None:
    expected = os.getenv("TELEGRAM_WEBHOOK_SECRET", "")
    if expected and token != expected:
        raise HTTPException(status_code=401, detail="Invalid webhook secret")


def _forward_dinner_vote(update: dict) -> dict | None:
    callback_query = update.get("callback_query")
    if not isinstance(callback_query, dict):
        return None
    data = callback_query.get("data")
    if not isinstance(data, str):
        return None
    parsed = parse_vote_callback_data(data)
    if parsed is None:
        return None

    family_id = os.getenv("DINNER_DEFAULT_FAMILY_ID", "")
    if not family_id:
        return {"status": "ignored", "reason": "family_id_missing"}

    core_api_base = os.getenv("CORE_API_BASE", "").rstrip("/")
    if not core_api_base:
        return {"status": "queued", "reason": "core_api_base_missing", **parsed}

    url = f"{core_api_base}/api/planning/dinner/{parsed['plan_id']}/vote"
    payload = {
        "family_id": family_id,
        "member_id": parsed["member_id"],
        "vote": parsed["vote"],
        "note": "telegram_callback",
    }
    with httpx.Client(timeout=15.0) as client:
        response = client.post(url, json=payload, headers={"x-parent-session": "telegram-bot"})
    if response.status_code >= 400:
        return {"status": "error", "code": response.status_code, "body": response.text}
    body = response.json() if response.text else {}
    return {"status": "ok", "result": body, **parsed}


@app.post("/webhook/telegram")
def telegram_webhook(
    update: dict,
    x_telegram_bot_api_secret_token: str | None = Header(default=None, alias="X-Telegram-Bot-Api-Secret-Token"),
) -> dict:
    _validate_secret(x_telegram_bot_api_secret_token)
    forwarded_vote = _forward_dinner_vote(update)
    if forwarded_vote is not None:
        return {"vote": forwarded_vote}
    ingest = parse_update_to_ingest(update)
    actions = route_telegram_message(STORE, ingest)
    payload = [action.model_dump() for action in actions]
    telegram_calls = render_telegram_calls(payload)
    return {"calls": telegram_calls}
