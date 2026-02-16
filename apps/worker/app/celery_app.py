from __future__ import annotations

import os

from celery import Celery
from celery.schedules import crontab


REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

celery_app = Celery("family_os_worker", broker=REDIS_URL, backend=REDIS_URL)

celery_app.conf.update(
    timezone="Europe/Istanbul",
    enable_utc=False,
    beat_schedule={
        "calendarScreenshotRequestJob": {
            "task": "worker.calendar_screenshot_request_job",
            "schedule": crontab(hour=8, minute=0),
        },
        "morningNudgeJob": {
            "task": "worker.morning_nudge_job",
            "schedule": crontab(hour=7, minute=30),
        },
        "dailyBriefingJob": {
            "task": "worker.daily_briefing_job",
            "schedule": crontab(hour=9, minute=0),
        },
    },
)

celery_app.autodiscover_tasks(["apps.worker.app.tasks"])
