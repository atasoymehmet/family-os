from __future__ import annotations

from datetime import date, datetime

from family_os.enums import Sensitivity
from family_os.store import InMemoryStore
from family_os.worker_jobs import auto_assign_open_tasks_job, calendar_screenshot_request_job, daily_briefing_job, morning_nudge_job


def cron_schedule_config() -> dict[str, dict[str, str]]:
    return {
        "calendarScreenshotRequestJob": {"cron": "0 8 * * *", "timezone": "Europe/Istanbul"},
        "morningNudgeJob": {"cron": "30 7 * * *", "timezone": "Europe/Istanbul"},
        "dailyBriefingJob": {"cron": "0 9 * * *", "timezone": "Europe/Istanbul"},
    }


def run_daily_crons(store: InMemoryStore, family_id: str, now_local: datetime) -> dict[str, object]:
    calendar = calendar_screenshot_request_job(store, family_id)
    nudge = morning_nudge_job(store, family_id, "mother", now_local, Sensitivity.ROMANTIC)
    briefing = daily_briefing_job(store, family_id, on_date=now_local.date())
    assignment = auto_assign_open_tasks_job(store, family_id, on_date=now_local.date())
    return {
        "calendar": calendar,
        "nudge": nudge,
        "briefing": briefing,
        "assignment": assignment,
    }
