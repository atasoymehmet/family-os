from __future__ import annotations

from datetime import datetime

from family_os.enums import Sensitivity
from family_os.store import STORE
from family_os.worker_jobs import calendar_screenshot_request_job, daily_briefing_job, morning_nudge_job

from .celery_app import celery_app


@celery_app.task(name="worker.calendar_screenshot_request_job")
def calendar_screenshot_request() -> dict[str, object]:
    actions = calendar_screenshot_request_job(STORE, "family-1")
    return {"count": len(actions)}


@celery_app.task(name="worker.morning_nudge_job")
def morning_nudge() -> dict[str, str]:
    return morning_nudge_job(STORE, "family-1", "mother", datetime.now(), Sensitivity.ROMANTIC)


@celery_app.task(name="worker.daily_briefing_job")
def daily_briefing() -> dict[str, str]:
    return daily_briefing_job(STORE, "family-1", datetime.now().date())


@celery_app.task(name="worker.recompute_plan_on_snapshot_confirm")
def recompute_plan_on_snapshot_confirm(member_id: str, on_date: str) -> dict[str, str]:
    _ = member_id
    _ = on_date
    return {"status": "queued", "event": "PLAN_RECOMPUTE_REQUESTED"}
