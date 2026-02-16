from __future__ import annotations

from typing import Any

from family_os.schemas import TelegramIngestRequest


def parse_update_to_ingest(update: dict[str, Any]) -> TelegramIngestRequest:
    message = update.get("message", {})
    text = message.get("text", "")
    attachments = []
    if "photo" in message:
        attachments.append({"type": "photo"})
    return TelegramIngestRequest(
        telegram_chat_id=message.get("chat", {}).get("id", 0),
        telegram_user_id=message.get("from", {}).get("id", 0),
        message_text=text,
        attachments=attachments,
    )


def render_telegram_calls(actions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    calls = []
    for action in actions:
        if action.get("type") == "sendMessage":
            calls.append(
                {
                    "method": "sendMessage",
                    "chat_id": action["chat_id"],
                    "text": action["text"],
                }
            )
    return calls
