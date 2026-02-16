from __future__ import annotations

from datetime import date, time
from typing import Any

from pydantic import BaseModel, Field

from family_os.enums import DailyPlanStatus, TaskStatus


class Task(BaseModel):
    id: str
    family_id: str
    date: date
    title: str
    category: str
    assigned_to_member_id: str | None = None
    status: TaskStatus = TaskStatus.TODO


class DailyPlan(BaseModel):
    id: str
    family_id: str
    date: date
    status: DailyPlanStatus = DailyPlanStatus.DRAFT
    summary_text: str


class NudgePreference(BaseModel):
    member_id: str
    is_enabled: bool = True
    send_time_local: time = time(7, 30)
    quiet_hours_start: time = time(22, 0)
    quiet_hours_end: time = time(7, 30)
    adult_opt_in: bool = False


class AuditLog(BaseModel):
    family_id: str
    action: str
    entity_type: str
    entity_id: str | None = None
    metadata_json: dict[str, Any] = Field(default_factory=dict)


class TelegramIngestRequest(BaseModel):
    telegram_chat_id: int
    telegram_user_id: int
    message_text: str
    attachments: list[dict[str, Any]] = Field(default_factory=list)


class TelegramAction(BaseModel):
    type: str = "sendMessage"
    chat_id: int
    text: str
    buttons: list[list[str]] | None = None


class TelegramIngestResponse(BaseModel):
    actions: list[TelegramAction]


class Family(BaseModel):
    id: str
    name: str
    timezone: str = "Europe/Istanbul"


class Member(BaseModel):
    id: str
    family_id: str
    role: str
    display_name: str
    is_active: bool = True


class ConversationState(BaseModel):
    family_id: str
    channel_id: int
    state_key: str
    state_payload: dict[str, Any] = Field(default_factory=dict)


class CalendarSnapshot(BaseModel):
    id: str
    family_id: str
    member_id: str
    date: date
    extracted_busy_intervals_json: list[dict[str, str]] = Field(default_factory=list)
    confidence: float = 0.0
    status: str = "EXTRACTED"
