from __future__ import annotations

from datetime import date

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel

from family_os.enums import ChannelType, Sensitivity
from family_os.orchestrator import generate_daily_plan
from family_os.policies import guard_sensitive_channel
from family_os.schemas import TelegramIngestRequest, TelegramIngestResponse
from family_os.store import STORE
from family_os.telegram_router import route_telegram_message


app = FastAPI(title="Family OS MVP1")


class PinLoginRequest(BaseModel):
    family_id: str
    pin: str


class FamilyUpsertRequest(BaseModel):
    family_id: str
    name: str
    timezone: str = "Europe/Istanbul"


class MemberCreateRequest(BaseModel):
    family_id: str
    role: str
    display_name: str


class MemberUpdateRequest(BaseModel):
    display_name: str
    is_active: bool = True


class LinkRequest(BaseModel):
    family_id: str
    telegram_chat_id: int
    member_id: str | None = None


class TaskActionRequest(BaseModel):
    family_id: str


class PlanEditRequest(BaseModel):
    family_id: str
    summary_text: str


class KidsDoneRequest(BaseModel):
    family_id: str


class NudgeGenerateRequest(BaseModel):
    family_id: str
    member_id: str
    sensitivity: Sensitivity = Sensitivity.SAFE


class NudgePrefUpdateRequest(BaseModel):
    member_id: str
    is_enabled: bool
    adult_opt_in: bool


class SnapshotUploadRequest(BaseModel):
    family_id: str
    member_id: str
    date_hint: date
    telegram_chat_id: int
    intervals: list[dict[str, str]]


class SnapshotConfirmRequest(BaseModel):
    action: str
    override_intervals: list[dict[str, str]] | None = None


def require_parent_auth(x_parent_session: str | None = Header(default=None)) -> str:
    if x_parent_session != "parent-session":
        raise HTTPException(status_code=401, detail="Parent auth required")
    return x_parent_session


def require_kids_token(x_kids_token: str | None = Header(default=None)) -> str:
    if x_kids_token != "kids-token":
        raise HTTPException(status_code=401, detail="Kids token required")
    return x_kids_token


@app.post("/api/auth/pin/login")
def pin_login(payload: PinLoginRequest) -> dict[str, str]:
    expected = STORE.parent_pins.get(payload.family_id, "1234")
    if payload.pin != expected:
        raise HTTPException(status_code=401, detail="Invalid PIN")
    return {"session": "parent-session", "family_id": payload.family_id}


@app.post("/api/auth/logout")
def logout(_session: str = Depends(require_parent_auth)) -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/telegram/ingest", response_model=TelegramIngestResponse)
def telegram_ingest(payload: TelegramIngestRequest) -> TelegramIngestResponse:
    actions = route_telegram_message(STORE, payload)
    return TelegramIngestResponse(actions=actions)


@app.get("/api/family")
def get_family(family_id: str) -> dict[str, str]:
    family = STORE.families.get(family_id)
    if not family:
        raise HTTPException(status_code=404, detail="Family not found")
    return {"id": family.id, "name": family.name, "timezone": family.timezone}


@app.put("/api/family")
def put_family(payload: FamilyUpsertRequest) -> dict[str, str]:
    family = STORE.upsert_family(payload.family_id, payload.name, payload.timezone)
    return {"id": family.id, "name": family.name, "timezone": family.timezone}


@app.get("/api/members")
def members_get(family_id: str) -> dict[str, list[dict[str, str | bool]]]:
    rows = STORE.list_members(family_id)
    return {
        "members": [
            {"id": m.id, "role": m.role, "display_name": m.display_name, "is_active": m.is_active}
            for m in rows
        ]
    }


@app.post("/api/members")
def members_post(payload: MemberCreateRequest) -> dict[str, str]:
    member = STORE.add_member(payload.family_id, payload.role, payload.display_name)
    return {"id": member.id, "role": member.role, "display_name": member.display_name}


@app.put("/api/members/{member_id}")
def members_put(member_id: str, payload: MemberUpdateRequest) -> dict[str, str | bool]:
    member = STORE.members.get(member_id)
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")
    member.display_name = payload.display_name
    member.is_active = payload.is_active
    return {"id": member.id, "display_name": member.display_name, "is_active": member.is_active}


@app.post("/api/telegram/link-group")
def link_group(payload: LinkRequest) -> dict[str, str]:
    STORE.set_channel(payload.telegram_chat_id, ChannelType.FAMILY_GROUP.value, payload.family_id, None)
    return {"status": "linked"}


@app.post("/api/telegram/link-private")
def link_private(payload: LinkRequest) -> dict[str, str]:
    if not payload.member_id:
        raise HTTPException(status_code=400, detail="member_id required")
    STORE.set_channel(payload.telegram_chat_id, ChannelType.PARENT_PRIVATE.value, payload.family_id, payload.member_id)
    return {"status": "linked"}


@app.get("/api/telegram/channels")
def list_channels(family_id: str) -> dict[str, list[dict[str, str | int | None]]]:
    values = []
    for chat_id, (channel_type, member_id, c_family_id) in STORE.channels.items():
        if c_family_id == family_id:
            values.append({"telegram_chat_id": chat_id, "type": channel_type, "member_id": member_id})
    return {"channels": values}


@app.get("/api/plans/today")
def plans_today(family_id: str) -> dict[str, str]:
    plan = generate_daily_plan(STORE, family_id, date.today())
    return {"status": plan.status.value, "summary": plan.summary_text}


@app.post("/api/plans/{plan_date}/draft")
def draft_plan(plan_date: str, family_id: str) -> dict[str, str]:
    parsed = date.fromisoformat(plan_date)
    plan = generate_daily_plan(STORE, family_id, parsed)
    return {"status": plan.status.value, "summary": plan.summary_text}


@app.post("/api/plans/{plan_date}/approve")
def approve(plan_date: str, payload: TaskActionRequest) -> dict[str, str]:
    parsed = date.fromisoformat(plan_date)
    plan = STORE.approve_plan(payload.family_id, parsed)
    return {"status": plan.status.value}


@app.post("/api/plans/{plan_date}/edit")
def edit_plan(plan_date: str, payload: PlanEditRequest) -> dict[str, str]:
    parsed = date.fromisoformat(plan_date)
    plan = STORE.get_plan(payload.family_id, parsed)
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    plan.summary_text = payload.summary_text
    return {"status": "edited", "summary": plan.summary_text}


@app.get("/api/tasks")
def get_tasks(family_id: str, date_query: str) -> dict[str, list[dict[str, str]]]:
    parsed = date.fromisoformat(date_query)
    tasks = STORE.get_tasks_for_date(family_id, parsed)
    return {
        "tasks": [
            {
                "id": t.id,
                "title": t.title,
                "status": t.status.value,
            }
            for t in tasks
        ]
    }


@app.post("/api/tasks/{task_id}/done")
def task_done(task_id: str, payload: TaskActionRequest) -> dict[str, str]:
    _ = payload
    task = STORE.mark_done(task_id)
    return {"status": task.status.value}


@app.post("/api/tasks/{task_id}/undo")
def task_undo(task_id: str, payload: TaskActionRequest) -> dict[str, str]:
    _ = payload
    task = STORE.mark_todo(task_id)
    return {"status": task.status.value}


@app.get("/api/kids/today")
def kids_today(_token: str = Depends(require_kids_token)) -> dict[str, list[str]]:
    return {"items": ["Brush teeth", "Pack bag", "Read 10 minutes"]}


@app.post("/api/kids/today/items/{item_id}/done")
def kids_done(item_id: str, payload: KidsDoneRequest, _token: str = Depends(require_kids_token)) -> dict[str, str]:
    _ = payload
    return {"status": "done", "item_id": item_id}


@app.get("/api/kids/templates")
def kids_templates(_session: str = Depends(require_parent_auth)) -> dict[str, list[dict[str, object]]]:
    return {"templates": [{"name": "WEEKDAY", "items": ["Brush teeth", "Pack bag", "Read"]}]}


@app.post("/api/kids/templates")
def kids_templates_create(_session: str = Depends(require_parent_auth)) -> dict[str, str]:
    return {"status": "created"}


@app.put("/api/kids/templates/{template_id}")
def kids_templates_update(template_id: str, _session: str = Depends(require_parent_auth)) -> dict[str, str]:
    return {"status": "updated", "template_id": template_id}


@app.get("/api/nudges/prefs")
def nudge_prefs(member_id: str, _session: str = Depends(require_parent_auth)) -> dict[str, str | bool]:
    pref = STORE.get_or_create_nudge_pref(member_id)
    return {"member_id": member_id, "is_enabled": pref.is_enabled, "adult_opt_in": pref.adult_opt_in}


@app.put("/api/nudges/prefs")
def nudge_prefs_update(payload: NudgePrefUpdateRequest, _session: str = Depends(require_parent_auth)) -> dict[str, str | bool]:
    pref = STORE.get_or_create_nudge_pref(payload.member_id)
    pref.is_enabled = payload.is_enabled
    pref.adult_opt_in = payload.adult_opt_in
    return {"member_id": payload.member_id, "is_enabled": pref.is_enabled, "adult_opt_in": pref.adult_opt_in}


@app.post("/api/nudges/generate")
def nudge_generate(payload: NudgeGenerateRequest) -> dict[str, str]:
    channel = STORE.get_channel(999999)
    channel_type = ChannelType.PARENT_PRIVATE if not channel else ChannelType(channel[0])
    if not guard_sensitive_channel(payload.sensitivity, channel_type):
        raise HTTPException(status_code=400, detail="Sensitive content can only be sent to private channels")
    pref = STORE.get_or_create_nudge_pref(payload.member_id)
    if payload.sensitivity == Sensitivity.ADULT and not pref.adult_opt_in:
        raise HTTPException(status_code=400, detail="Adult opt-in is required")
    return {"status": "generated"}


@app.post("/api/calendar/snapshots/upload")
def snapshot_upload(payload: SnapshotUploadRequest) -> dict[str, object]:
    channel = STORE.get_channel(payload.telegram_chat_id)
    if not channel or channel[0] != ChannelType.PARENT_PRIVATE.value or channel[1] != payload.member_id:
        raise HTTPException(status_code=400, detail="Snapshots are only accepted from linked parent private channels")
    snapshot = STORE.create_snapshot(payload.family_id, payload.member_id, payload.date_hint, payload.intervals, confidence=0.8)
    return {
        "snapshot_id": snapshot.id,
        "extracted_intervals": snapshot.extracted_busy_intervals_json,
        "confidence": snapshot.confidence,
    }


@app.post("/api/calendar/snapshots/{snapshot_id}/confirm")
def snapshot_confirm(snapshot_id: str, payload: SnapshotConfirmRequest) -> dict[str, str]:
    if payload.action == "CONFIRM":
        snapshot = STORE.confirm_snapshot(snapshot_id, payload.override_intervals)
        return {"snapshot_id": snapshot.id, "status": snapshot.status}
    if payload.action == "REJECT":
        snapshot = STORE.reject_snapshot(snapshot_id)
        return {"snapshot_id": snapshot.id, "status": snapshot.status}
    raise HTTPException(status_code=400, detail="Invalid action")


@app.get("/api/calendar/today")
def calendar_today(member_id: str, _session: str = Depends(require_parent_auth)) -> dict[str, object]:
    intervals = STORE.calendar_busy.get((member_id, date.today()), [])
    return {"member_id": member_id, "intervals": intervals}
