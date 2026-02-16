from family_os.schemas import TelegramIngestRequest
from family_os.store import InMemoryStore
from family_os.telegram_router import route_telegram_message


def req(text: str) -> TelegramIngestRequest:
    return TelegramIngestRequest(telegram_chat_id=1, telegram_user_id=2, message_text=text)


def test_router_start_and_setup() -> None:
    store = InMemoryStore()
    start = route_telegram_message(store, req("/start"))[0]
    setup = route_telegram_message(store, req("/setup"))[0]
    assert "Use /setup" in start.text
    assert "Family name" in setup.text
    assert store.get_state(1) is not None


def test_router_link_commands() -> None:
    store = InMemoryStore()
    route_telegram_message(store, req("/link_group"))
    assert store.get_channel(1) == ("FAMILY_GROUP", None, "family-1")
    route_telegram_message(store, req("/link_private"))
    assert store.get_channel(1) == ("PARENT_PRIVATE", "mother", "family-1")


def test_router_today_approve_done_undo_unknown() -> None:
    store = InMemoryStore()
    route_telegram_message(store, req("/today"))
    approved = route_telegram_message(store, req("/approve"))[0]
    assert "Plan approved" in approved.text

    done = route_telegram_message(store, req("/done"))[0]
    assert done.text.startswith("Done:")

    undo = route_telegram_message(store, req("/undo"))[0]
    assert undo.text.startswith("Undone:")

    unknown = route_telegram_message(store, req("/something"))[0]
    assert "Unknown command" in unknown.text


def test_router_done_undo_empty_branches() -> None:
    store = InMemoryStore()
    no_open = route_telegram_message(store, req("/done"))[0]
    no_recent = route_telegram_message(store, req("/undo"))[0]
    assert no_open.text == "No open tasks."
    assert no_recent.text == "No recently done tasks."
