from __future__ import annotations

import os

from fastapi import FastAPI
from fastapi import Header, HTTPException

from family_os.bot_service import parse_update_to_ingest, render_telegram_calls
from family_os.telegram_router import route_telegram_message
from family_os.store import STORE


app = FastAPI(title="Family OS Bot Service")


def _validate_secret(token: str | None) -> None:
    expected = os.getenv("TELEGRAM_WEBHOOK_SECRET", "")
    if expected and token != expected:
        raise HTTPException(status_code=401, detail="Invalid webhook secret")


@app.post("/webhook/telegram")
def telegram_webhook(
    update: dict,
    x_telegram_bot_api_secret_token: str | None = Header(default=None, alias="X-Telegram-Bot-Api-Secret-Token"),
) -> dict:
    _validate_secret(x_telegram_bot_api_secret_token)
    ingest = parse_update_to_ingest(update)
    actions = route_telegram_message(STORE, ingest)
    payload = [action.model_dump() for action in actions]
    telegram_calls = render_telegram_calls(payload)
    return {"calls": telegram_calls}
