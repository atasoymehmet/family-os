from datetime import date, datetime

from family_os.enums import ChannelType, Sensitivity
from family_os.schemas import NudgePreference
from family_os.store import InMemoryStore
from family_os.schemas import Task
from family_os.worker_jobs import auto_assign_open_tasks_job, calendar_screenshot_request_job, daily_briefing_job, morning_nudge_job


def test_calendar_request_job_logs() -> None:
    store = InMemoryStore()
    actions = calendar_screenshot_request_job(store, "f1")
    assert len(actions) == 2
    assert len(store.audit_logs) == 2


def test_morning_nudge_disabled() -> None:
    store = InMemoryStore()
    pref = store.get_or_create_nudge_pref("mother")
    pref.is_enabled = False
    result = morning_nudge_job(store, "f1", "mother", datetime(2026, 2, 15, 9, 0), Sensitivity.SAFE)
    assert result["status"] == "disabled"


def test_morning_nudge_deferred() -> None:
    store = InMemoryStore()
    pref = store.get_or_create_nudge_pref("mother")
    pref.quiet_hours_start = pref.send_time_local
    pref.quiet_hours_end = pref.send_time_local.replace(hour=10)
    result = morning_nudge_job(store, "f1", "mother", datetime(2026, 2, 15, 8, 0), Sensitivity.SAFE)
    assert result["status"] == "deferred"
    assert "send_at" in result


def test_morning_nudge_blocked_opt_in_and_sent() -> None:
    store = InMemoryStore()
    pref = NudgePreference(member_id="mother")
    pref.quiet_hours_start = pref.quiet_hours_start.replace(hour=23)
    pref.quiet_hours_end = pref.quiet_hours_end.replace(hour=6)
    store.nudge_prefs["mother"] = pref

    blocked = morning_nudge_job(store, "f1", "mother", datetime(2026, 2, 15, 9, 0), Sensitivity.ADULT)
    assert blocked["status"] == "blocked_opt_in"

    pref.adult_opt_in = True
    sent = morning_nudge_job(store, "f1", "mother", datetime(2026, 2, 15, 9, 0), Sensitivity.ROMANTIC)
    assert sent["status"] == "sent"
    assert len(store.audit_logs) == 1


def test_morning_nudge_blocked_channel() -> None:
    store = InMemoryStore()
    pref = store.get_or_create_nudge_pref("mother")
    pref.quiet_hours_start = pref.quiet_hours_start.replace(hour=23)
    pref.quiet_hours_end = pref.quiet_hours_end.replace(hour=6)
    result = morning_nudge_job(
        store,
        "f1",
        "mother",
        datetime(2026, 2, 15, 9, 0),
        Sensitivity.ROMANTIC,
        channel_type=ChannelType.FAMILY_GROUP,
    )
    assert result["status"] == "blocked_channel"


def test_daily_briefing_creates_plan_and_logs() -> None:
    store = InMemoryStore()
    result = daily_briefing_job(store, "f1", date(2026, 2, 15))
    assert result["status"] == "posted"
    assert len(store.audit_logs) == 1


def test_auto_assign_open_tasks_job_assigns_parent_members() -> None:
    store = InMemoryStore()
    family_id = "f1"
    on_date = date(2026, 2, 15)
    mother = store.add_member(family_id, "PARENT", "Melek", member_id="m1")
    _father = store.add_member(family_id, "PARENT_ADMIN", "Mehmet", member_id="m2")

    store.add_task(Task(id="t1", family_id=family_id, date=on_date, title="Laundry", category="CHORES"))
    store.add_task(Task(id="t2", family_id=family_id, date=on_date, title="Trash", category="CHORES"))

    result = auto_assign_open_tasks_job(store, family_id, on_date)
    assert result["open_count"] == 2
    assert result["assigned_count"] == 2
    assigned = store.get_tasks_for_date(family_id, on_date)
    assert assigned[0].assigned_to_member_id is not None
    assert any(task.assigned_to_member_id == mother.id for task in assigned)


def test_auto_assign_open_tasks_job_without_members() -> None:
    store = InMemoryStore()
    result = auto_assign_open_tasks_job(store, "f1", date(2026, 2, 15))
    assert result == {"open_count": 0, "assigned_count": 0}
