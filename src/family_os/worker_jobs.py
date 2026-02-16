from __future__ import annotations

from datetime import date, datetime

from family_os.enums import ChannelType, Sensitivity
from family_os.orchestrator import generate_daily_plan
from family_os.policies import guard_adult_opt_in, guard_sensitive_channel, is_in_quiet_hours, next_quiet_end
from family_os.schemas import AuditLog, NudgePreference
from family_os.store import InMemoryStore


def calendar_screenshot_request_job(store: InMemoryStore, family_id: str) -> list[dict[str, str]]:
    actions = [
        {"member_id": "mother", "message": "Please share today's calendar screenshot."},
        {"member_id": "father", "message": "Please share today's calendar screenshot."},
    ]
    for item in actions:
        store.log(
            AuditLog(
                family_id=family_id,
                action="CALENDAR_REQUEST_SENT",
                entity_type="job",
                metadata_json=item,
            )
        )
    return actions


def morning_nudge_job(
    store: InMemoryStore,
    family_id: str,
    member_id: str,
    now_local: datetime,
    sensitivity: Sensitivity,
    channel_type: ChannelType = ChannelType.PARENT_PRIVATE,
) -> dict[str, str]:
    pref: NudgePreference = store.get_or_create_nudge_pref(member_id)
    if not pref.is_enabled:
        return {"status": "disabled"}
    if is_in_quiet_hours(now_local, pref):
        return {"status": "deferred", "send_at": next_quiet_end(now_local, pref).isoformat()}
    if not guard_adult_opt_in(pref.adult_opt_in, sensitivity):
        return {"status": "blocked_opt_in"}
    if not guard_sensitive_channel(sensitivity, channel_type):
        return {"status": "blocked_channel"}

    store.log(
        AuditLog(
            family_id=family_id,
            action="NUDGE_SENT",
            entity_type="nudge",
            metadata_json={"member_id": member_id, "sensitivity": sensitivity.value},
        )
    )
    return {"status": "sent", "text": "Take 30 seconds to share one appreciation today."}


def daily_briefing_job(store: InMemoryStore, family_id: str, on_date: date) -> dict[str, str]:
    plan = generate_daily_plan(store, family_id=family_id, for_date=on_date)
    store.log(
        AuditLog(
            family_id=family_id,
            action="DAILY_BRIEFING_POSTED",
            entity_type="plan",
            entity_id=plan.id,
            metadata_json={"date": on_date.isoformat()},
        )
    )
    return {"status": "posted", "summary": plan.summary_text}


def auto_assign_open_tasks_job(store: InMemoryStore, family_id: str, on_date: date) -> dict[str, int]:
    members = [m for m in store.list_members(family_id) if m.is_active and m.role in {"PARENT", "PARENT_ADMIN"}]
    if not members:
        return {"open_count": 0, "assigned_count": 0}

    open_tasks = [t for t in store.get_tasks_for_date(family_id, on_date) if t.assigned_to_member_id is None]
    assigned_count = 0
    for idx, task in enumerate(open_tasks):
        member = members[idx % len(members)]
        task.assigned_to_member_id = member.id
        assigned_count += 1
    return {"open_count": len(open_tasks), "assigned_count": assigned_count}
