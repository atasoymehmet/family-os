from datetime import date

from fastapi.testclient import TestClient

from family_os.app import app
from family_os.store import STORE


client = TestClient(app)


def parent_headers() -> dict[str, str]:
    return {"x-parent-session": "parent-session"}


def test_auth_login_and_logout() -> None:
    STORE.parent_pins["f1"] = "7777"
    bad = client.post("/api/auth/pin/login", json={"family_id": "f1", "pin": "1111"})
    ok = client.post("/api/auth/pin/login", json={"family_id": "f1", "pin": "7777"})
    logout_blocked = client.post("/api/auth/logout")
    logout_ok = client.post("/api/auth/logout", headers=parent_headers())
    assert bad.status_code == 401
    assert ok.status_code == 200
    assert logout_blocked.status_code == 401
    assert logout_ok.status_code == 200


def test_family_and_members_crud() -> None:
    missing = client.get("/api/family", params={"family_id": "f1"})
    assert missing.status_code == 404

    upsert = client.put("/api/family", json={"family_id": "f1", "name": "My Home", "timezone": "Europe/Istanbul"})
    fetched = client.get("/api/family", params={"family_id": "f1"})
    assert upsert.status_code == 200
    assert fetched.status_code == 200
    assert fetched.json()["name"] == "My Home"

    member = client.post("/api/members", json={"family_id": "f1", "role": "PARENT", "display_name": "Anne"})
    member_id = member.json()["id"]
    listed = client.get("/api/members", params={"family_id": "f1"})
    updated = client.put(f"/api/members/{member_id}", json={"display_name": "Anne A.", "is_active": False})
    missing_update = client.put("/api/members/missing", json={"display_name": "x", "is_active": True})
    assert listed.status_code == 200
    assert updated.status_code == 200
    assert missing_update.status_code == 404


def test_telegram_ingest_and_link_endpoints() -> None:
    response = client.post(
        "/api/telegram/ingest",
        json={"telegram_chat_id": 1, "telegram_user_id": 2, "message_text": "/setup", "attachments": []},
    )
    assert response.status_code == 200

    group = client.post("/api/telegram/link-group", json={"family_id": "f1", "telegram_chat_id": 100})
    private_fail = client.post("/api/telegram/link-private", json={"family_id": "f1", "telegram_chat_id": 101})
    private_ok = client.post(
        "/api/telegram/link-private",
        json={"family_id": "f1", "telegram_chat_id": 101, "member_id": "mother"},
    )
    channels = client.get("/api/telegram/channels", params={"family_id": "f1"})
    assert group.status_code == 200
    assert private_fail.status_code == 400
    assert private_ok.status_code == 200
    assert len(channels.json()["channels"]) == 2


def test_plan_task_edit_and_draft_flow() -> None:
    today = date.today().isoformat()
    drafted = client.post(f"/api/plans/{today}/draft", params={"family_id": "f1"})
    today_plan = client.get("/api/plans/today", params={"family_id": "f1"})
    edited = client.post(
        f"/api/plans/{today}/edit",
        json={"family_id": "f1", "summary_text": "Updated summary"},
    )
    missing_edit = client.post(
        "/api/plans/2026-02-14/edit",
        json={"family_id": "f1", "summary_text": "No plan"},
    )
    approved = client.post(f"/api/plans/{today}/approve", json={"family_id": "f1"})
    tasks = client.get("/api/tasks", params={"family_id": "f1", "date_query": today})
    task_id = tasks.json()["tasks"][0]["id"]
    done = client.post(f"/api/tasks/{task_id}/done", json={"family_id": "f1"})
    undo = client.post(f"/api/tasks/{task_id}/undo", json={"family_id": "f1"})
    assert drafted.status_code == 200
    assert today_plan.status_code == 200
    assert edited.status_code == 200
    assert missing_edit.status_code == 404
    assert approved.json()["status"] == "APPROVED"
    assert done.json()["status"] == "DONE"
    assert undo.json()["status"] == "TODO"


def test_kids_token_scope_and_templates() -> None:
    blocked = client.get("/api/kids/today")
    ok = client.get("/api/kids/today", headers={"x-kids-token": "kids-token"})
    done = client.post(
        "/api/kids/today/items/a1/done",
        json={"family_id": "f1"},
        headers={"x-kids-token": "kids-token"},
    )
    templates_blocked = client.get("/api/kids/templates")
    templates = client.get("/api/kids/templates", headers=parent_headers())
    created = client.post("/api/kids/templates", headers=parent_headers())
    updated = client.put("/api/kids/templates/t1", headers=parent_headers())
    assert blocked.status_code == 401
    assert ok.status_code == 200
    assert done.json()["status"] == "done"
    assert templates_blocked.status_code == 401
    assert templates.status_code == 200
    assert created.status_code == 200
    assert updated.status_code == 200


def test_nudges_prefs_and_generate_guards() -> None:
    blocked = client.get("/api/nudges/prefs", params={"member_id": "mother"})
    ok = client.get(
        "/api/nudges/prefs",
        params={"member_id": "mother"},
        headers=parent_headers(),
    )
    changed = client.put(
        "/api/nudges/prefs",
        json={"member_id": "mother", "is_enabled": False, "adult_opt_in": False},
        headers=parent_headers(),
    )
    assert blocked.status_code == 401
    assert ok.status_code == 200
    assert changed.status_code == 200

    STORE.set_channel(999999, "FAMILY_GROUP", "f1", None)
    bad_channel = client.post(
        "/api/nudges/generate",
        json={"family_id": "f1", "member_id": "mother", "sensitivity": "romantic"},
    )
    assert bad_channel.status_code == 400

    STORE.set_channel(999999, "PARENT_PRIVATE", "f1", "mother")
    bad_optin = client.post(
        "/api/nudges/generate",
        json={"family_id": "f1", "member_id": "mother", "sensitivity": "adult"},
    )
    assert bad_optin.status_code == 400

    pref = STORE.get_or_create_nudge_pref("mother")
    pref.adult_opt_in = True
    generated = client.post(
        "/api/nudges/generate",
        json={"family_id": "f1", "member_id": "mother", "sensitivity": "adult"},
    )
    assert generated.status_code == 200


def test_calendar_upload_confirm_reject_today() -> None:
    today = date.today().isoformat()
    STORE.set_channel(777, "FAMILY_GROUP", "f1", None)
    blocked_upload = client.post(
        "/api/calendar/snapshots/upload",
        json={
            "family_id": "f1",
            "member_id": "mother",
            "date_hint": today,
            "telegram_chat_id": 777,
            "intervals": [{"start": "10:00", "end": "11:00"}],
        },
    )
    assert blocked_upload.status_code == 400

    STORE.set_channel(778, "PARENT_PRIVATE", "f1", "mother")
    uploaded = client.post(
        "/api/calendar/snapshots/upload",
        json={
            "family_id": "f1",
            "member_id": "mother",
            "date_hint": today,
            "telegram_chat_id": 778,
            "intervals": [{"start": "10:00", "end": "11:00"}],
        },
    )
    assert uploaded.status_code == 200
    snapshot_id = uploaded.json()["snapshot_id"]

    invalid = client.post(
        f"/api/calendar/snapshots/{snapshot_id}/confirm",
        json={"action": "MAYBE"},
    )
    assert invalid.status_code == 400

    confirmed = client.post(
        f"/api/calendar/snapshots/{snapshot_id}/confirm",
        json={"action": "CONFIRM", "override_intervals": [{"start": "12:00", "end": "13:00"}]},
    )
    assert confirmed.status_code == 200

    rejected = client.post(f"/api/calendar/snapshots/{snapshot_id}/confirm", json={"action": "REJECT"})
    assert rejected.status_code == 200

    blocked = client.get("/api/calendar/today", params={"member_id": "mother"})
    ok = client.get(
        "/api/calendar/today",
        params={"member_id": "mother"},
        headers=parent_headers(),
    )
    assert blocked.status_code == 401
    assert ok.status_code == 200
    assert ok.json()["intervals"][0]["start"] == "12:00"
