from family_os.bot_service import parse_update_to_ingest, render_telegram_calls


def test_parse_update_to_ingest_with_photo() -> None:
    payload = {
        "message": {
            "chat": {"id": 123},
            "from": {"id": 456},
            "text": "/today",
            "photo": [{"file_id": "x"}],
        }
    }
    parsed = parse_update_to_ingest(payload)
    assert parsed.telegram_chat_id == 123
    assert parsed.telegram_user_id == 456
    assert parsed.message_text == "/today"
    assert parsed.attachments[0]["type"] == "photo"


def test_parse_update_to_ingest_missing_message() -> None:
    parsed = parse_update_to_ingest({})
    assert parsed.telegram_chat_id == 0
    assert parsed.telegram_user_id == 0
    assert parsed.message_text == ""


def test_render_telegram_calls_filters_non_send() -> None:
    calls = render_telegram_calls(
        [
            {"type": "sendMessage", "chat_id": 1, "text": "hello"},
            {"type": "noop", "chat_id": 2, "text": "skip"},
        ]
    )
    assert len(calls) == 1
    assert calls[0]["method"] == "sendMessage"
