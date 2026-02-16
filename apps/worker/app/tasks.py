from __future__ import annotations

from datetime import datetime

from family_os.enums import Sensitivity
from family_os.store import STORE
from family_os.worker_jobs import calendar_screenshot_request_job, daily_briefing_job, morning_nudge_job
import os
import httpx

try:
    from .celery_app import celery_app
except ImportError:  # pragma: no cover - direct module loading in tests
    from apps.worker.app.celery_app import celery_app


def _run_http_job(path: str) -> dict[str, object]:
    base = os.getenv("CORE_API_BASE", "").rstrip("/")
    family_ids = [f.strip() for f in os.getenv("DINNER_JOB_FAMILY_IDS", "").split(",") if f.strip()]
    if not base or not family_ids:
        return {"status": "ok", "processed": 0}

    processed = 0
    with httpx.Client(timeout=15.0) as client:
        for family_id in family_ids:
            url = f"{base}{path}"
            try:
                if path.endswith("/run"):
                    response = client.post(url, params={"family_id": family_id}, headers={"x-parent-session": "worker"})
                elif path.endswith("/finalize-window"):
                    response = client.post(url, params={"family_id": family_id}, headers={"x-parent-session": "worker"})
                else:
                    response = client.post(url, params={"family_id": family_id}, headers={"x-parent-session": "worker"})
                if response.status_code < 400:
                    processed += 1
            except Exception:
                continue
    return {"status": "ok", "processed": processed}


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


@celery_app.task(name="worker.dinner_generate_attempt")
def dinner_generate_attempt() -> dict[str, object]:
    return _run_http_job("/api/planning/dinner/run")


@celery_app.task(name="worker.dinner_finalize_window")
def dinner_finalize_window() -> dict[str, object]:
    return _run_http_job("/api/planning/dinner/finalize-window")


@celery_app.task(name="worker.dinner_cutoff_enforcer")
def dinner_cutoff_enforcer() -> dict[str, object]:
    return _run_http_job("/api/planning/dinner/finalize-window")
