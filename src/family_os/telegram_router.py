from __future__ import annotations

from datetime import date

from family_os.orchestrator import generate_daily_plan
from family_os.schemas import TelegramAction, TelegramIngestRequest
from family_os.store import InMemoryStore


def route_telegram_message(store: InMemoryStore, payload: TelegramIngestRequest) -> list[TelegramAction]:
    text = payload.message_text.strip()
    if text.startswith("/start"):
        return [TelegramAction(chat_id=payload.telegram_chat_id, text="Welcome to Family OS. Use /setup.")]

    if text.startswith("/setup"):
        store.set_state("family-1", payload.telegram_chat_id, "SETUP_ASK_FAMILY_NAME", {})
        return [TelegramAction(chat_id=payload.telegram_chat_id, text="Setup started. Family name?")]

    if text.startswith("/link_group"):
        store.set_channel(payload.telegram_chat_id, "FAMILY_GROUP", "family-1", None)
        return [TelegramAction(chat_id=payload.telegram_chat_id, text="Family group linked.")]

    if text.startswith("/link_private"):
        store.set_channel(payload.telegram_chat_id, "PARENT_PRIVATE", "family-1", "mother")
        return [TelegramAction(chat_id=payload.telegram_chat_id, text="Private channel linked.")]

    if text.startswith("/today"):
        plan = generate_daily_plan(store, family_id="family-1", for_date=date.today())
        return [TelegramAction(chat_id=payload.telegram_chat_id, text=plan.summary_text)]

    if text.startswith("/approve"):
        plan = store.approve_plan("family-1", date.today())
        return [TelegramAction(chat_id=payload.telegram_chat_id, text=f"Plan approved: {plan.date}")]

    if text.startswith("/done"):
        open_tasks = [t for t in store.get_tasks_for_date("family-1", date.today()) if t.status == "TODO"]
        if not open_tasks:
            return [TelegramAction(chat_id=payload.telegram_chat_id, text="No open tasks.")]
        first = open_tasks[0]
        store.mark_done(first.id)
        return [TelegramAction(chat_id=payload.telegram_chat_id, text=f"Done: {first.title}")]

    if text.startswith("/undo"):
        done_tasks = [t for t in store.get_tasks_for_date("family-1", date.today()) if t.status == "DONE"]
        if not done_tasks:
            return [TelegramAction(chat_id=payload.telegram_chat_id, text="No recently done tasks.")]
        first = done_tasks[0]
        store.mark_todo(first.id)
        return [TelegramAction(chat_id=payload.telegram_chat_id, text=f"Undone: {first.title}")]

    return [TelegramAction(chat_id=payload.telegram_chat_id, text="Unknown command. Use /help")]
