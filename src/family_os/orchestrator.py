from __future__ import annotations

from datetime import date
from uuid import uuid4

from family_os.schemas import DailyPlan, Task
from family_os.store import InMemoryStore


def generate_daily_plan(store: InMemoryStore, family_id: str, for_date: date) -> DailyPlan:
    existing = store.get_plan(family_id, for_date)
    if existing:
        return existing

    chore_titles = ["Kitchen cleanup", "Laundry", "Trash out"]
    assignees = ["mother", "father", "mother"]
    for idx, title in enumerate(chore_titles):
        store.add_task(
            Task(
                id=f"task-{for_date.isoformat()}-{idx}",
                family_id=family_id,
                date=for_date,
                title=title,
                category="CHORES",
                assigned_to_member_id=assignees[idx],
            )
        )

    summary = (
        "Pickup suggestion: waiting for calendar confirmation. "
        "Meal: one-pot dinner. Chores: Kitchen cleanup, Laundry, Trash out."
    )
    plan = DailyPlan(id=str(uuid4()), family_id=family_id, date=for_date, summary_text=summary)
    return store.upsert_plan(plan)


def decide_pickup_assignee(
    mom_busy: list[dict[str, str]],
    dad_busy: list[dict[str, str]],
    pickup_time: str,
    mom_recent_count: int,
    dad_recent_count: int,
) -> str:
    def score(busy: list[dict[str, str]], recent_count: int) -> int:
        result = recent_count
        for interval in busy:
            if interval["start"] <= pickup_time < interval["end"]:
                result += 100
            if interval["end"] == pickup_time:
                result += 10
        return result

    mom_score = score(mom_busy, mom_recent_count)
    dad_score = score(dad_busy, dad_recent_count)
    return "mother" if mom_score <= dad_score else "father"
