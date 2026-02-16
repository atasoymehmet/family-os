from __future__ import annotations

from collections import defaultdict
from datetime import date
from uuid import uuid4

from family_os.enums import DailyPlanStatus, TaskStatus
from family_os.schemas import AuditLog, CalendarSnapshot, ConversationState, DailyPlan, Family, Member, NudgePreference, Task


class InMemoryStore:
    def __init__(self) -> None:
        self.families: dict[str, Family] = {}
        self.members: dict[str, Member] = {}
        self.tasks: dict[str, Task] = {}
        self.plans: dict[tuple[str, date], DailyPlan] = {}
        self.nudge_prefs: dict[str, NudgePreference] = {}
        self.audit_logs: list[AuditLog] = []
        self.channels: dict[int, tuple[str, str | None, str]] = {}
        self.calendar_busy: dict[tuple[str, date], list[dict[str, str]]] = defaultdict(list)
        self.calendar_snapshots: dict[str, CalendarSnapshot] = {}
        self.conversation_states: dict[int, ConversationState] = {}
        self.parent_pins: dict[str, str] = {}
        self.pickup_history: dict[str, int] = defaultdict(int)

    def create_family(self, family_id: str, name: str, timezone: str = "Europe/Istanbul") -> Family:
        family = Family(id=family_id, name=name, timezone=timezone)
        self.families[family.id] = family
        return family

    def upsert_family(self, family_id: str, name: str, timezone: str) -> Family:
        family = Family(id=family_id, name=name, timezone=timezone)
        self.families[family.id] = family
        return family

    def add_member(self, family_id: str, role: str, display_name: str, member_id: str | None = None) -> Member:
        generated_id = member_id or str(uuid4())
        member = Member(id=generated_id, family_id=family_id, role=role, display_name=display_name)
        self.members[member.id] = member
        return member

    def list_members(self, family_id: str) -> list[Member]:
        return [m for m in self.members.values() if m.family_id == family_id]

    def add_task(self, task: Task) -> None:
        self.tasks[task.id] = task

    def get_tasks_for_date(self, family_id: str, on_date: date) -> list[Task]:
        return [
            t
            for t in self.tasks.values()
            if t.family_id == family_id and t.date == on_date
        ]

    def mark_done(self, task_id: str) -> Task:
        task = self.tasks[task_id]
        task.status = TaskStatus.DONE
        return task

    def mark_todo(self, task_id: str) -> Task:
        task = self.tasks[task_id]
        task.status = TaskStatus.TODO
        return task

    def upsert_plan(self, plan: DailyPlan) -> DailyPlan:
        self.plans[(plan.family_id, plan.date)] = plan
        return plan

    def get_plan(self, family_id: str, on_date: date) -> DailyPlan | None:
        return self.plans.get((family_id, on_date))

    def approve_plan(self, family_id: str, on_date: date) -> DailyPlan:
        plan = self.plans[(family_id, on_date)]
        plan.status = DailyPlanStatus.APPROVED
        return plan

    def get_or_create_nudge_pref(self, member_id: str) -> NudgePreference:
        if member_id not in self.nudge_prefs:
            self.nudge_prefs[member_id] = NudgePreference(member_id=member_id)
        return self.nudge_prefs[member_id]

    def set_channel(self, chat_id: int, channel_type: str, family_id: str, member_id: str | None) -> None:
        self.channels[chat_id] = (channel_type, member_id, family_id)

    def get_channel(self, chat_id: int) -> tuple[str, str | None, str] | None:
        return self.channels.get(chat_id)

    def log(self, log: AuditLog) -> None:
        self.audit_logs.append(log)

    def set_state(self, family_id: str, channel_id: int, state_key: str, payload: dict) -> ConversationState:
        state = ConversationState(family_id=family_id, channel_id=channel_id, state_key=state_key, state_payload=payload)
        self.conversation_states[channel_id] = state
        return state

    def get_state(self, channel_id: int) -> ConversationState | None:
        return self.conversation_states.get(channel_id)

    def create_snapshot(self, family_id: str, member_id: str, on_date: date, intervals: list[dict[str, str]], confidence: float) -> CalendarSnapshot:
        snapshot_id = f"snapshot-{member_id}-{on_date.isoformat()}"
        snapshot = CalendarSnapshot(
            id=snapshot_id,
            family_id=family_id,
            member_id=member_id,
            date=on_date,
            extracted_busy_intervals_json=intervals,
            confidence=confidence,
            status="EXTRACTED",
        )
        self.calendar_snapshots[snapshot_id] = snapshot
        self.calendar_busy[(member_id, on_date)] = intervals
        return snapshot

    def confirm_snapshot(self, snapshot_id: str, override_intervals: list[dict[str, str]] | None = None) -> CalendarSnapshot:
        snapshot = self.calendar_snapshots[snapshot_id]
        snapshot.status = "CONFIRMED"
        if override_intervals is not None:
            self.calendar_busy[(snapshot.member_id, snapshot.date)] = override_intervals
        return snapshot

    def reject_snapshot(self, snapshot_id: str) -> CalendarSnapshot:
        snapshot = self.calendar_snapshots[snapshot_id]
        snapshot.status = "REJECTED"
        return snapshot


STORE = InMemoryStore()
