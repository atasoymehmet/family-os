from datetime import datetime

from family_os.scheduler import cron_schedule_config, run_daily_crons
from family_os.store import InMemoryStore


def test_cron_schedule_config() -> None:
    cfg = cron_schedule_config()
    assert cfg["calendarScreenshotRequestJob"]["cron"] == "0 8 * * *"
    assert cfg["morningNudgeJob"]["timezone"] == "Europe/Istanbul"


def test_run_daily_crons() -> None:
    store = InMemoryStore()
    store.add_member("f1", "PARENT", "Melek", member_id="m1")
    now = datetime(2026, 2, 15, 9, 0)
    result = run_daily_crons(store, "f1", now)
    assert "calendar" in result
    assert "nudge" in result
    assert "briefing" in result
    assert "assignment" in result
