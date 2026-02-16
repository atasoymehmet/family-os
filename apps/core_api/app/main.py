from __future__ import annotations

from datetime import date, datetime, timedelta
import json
import logging
import os
from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel
from sqlalchemy import create_engine, text

from family_os.schemas import TelegramIngestRequest, TelegramIngestResponse
from family_os.store import STORE
from family_os.telegram_router import route_telegram_message

try:
    from .dinner_ai import build_dinner_context, choose_dinner_with_ai
    from .dinner_state_machine import evaluate_decision
except ImportError:  # pragma: no cover - fallback for direct module loading in tests
    import importlib.util

    _APP_DIR = Path(__file__).resolve().parent

    _DINNER_AI_SPEC = importlib.util.spec_from_file_location("dinner_ai", _APP_DIR / "dinner_ai.py")
    if _DINNER_AI_SPEC is None or _DINNER_AI_SPEC.loader is None:
        raise RuntimeError("Could not load dinner_ai module")
    _dinner_ai_module = importlib.util.module_from_spec(_DINNER_AI_SPEC)
    _DINNER_AI_SPEC.loader.exec_module(_dinner_ai_module)

    _DINNER_SM_SPEC = importlib.util.spec_from_file_location("dinner_state_machine", _APP_DIR / "dinner_state_machine.py")
    if _DINNER_SM_SPEC is None or _DINNER_SM_SPEC.loader is None:
        raise RuntimeError("Could not load dinner_state_machine module")
    _dinner_sm_module = importlib.util.module_from_spec(_DINNER_SM_SPEC)
    _DINNER_SM_SPEC.loader.exec_module(_dinner_sm_module)

    build_dinner_context = _dinner_ai_module.build_dinner_context
    choose_dinner_with_ai = _dinner_ai_module.choose_dinner_with_ai
    evaluate_decision = _dinner_sm_module.evaluate_decision


logger = logging.getLogger(__name__)

_SEED_FAMILY_NAME = "Atasoylar Ailesi"
_DEFAULT_PIN = "1234"
_SUPPORTED_TASK_SOURCES = {"TEMPLATE", "MANUAL", "ORCHESTRATOR"}
_TASK_SOURCE_ALIASES = {
    "PANEL": "MANUAL",
    "PANEL_BULK": "MANUAL",
    "AUTO_ASSIGNER": "ORCHESTRATOR",
    "SUGGESTION_ENGINE": "ORCHESTRATOR",
}


class PinLoginRequest(BaseModel):
    family_id: str
    pin: str


class FamilyUpsertRequest(BaseModel):
    family_id: str
    name: str
    timezone: str = "Europe/Istanbul"


class FamilySettingsUpdateRequest(BaseModel):
    family_id: str
    language: str
    week_starts_on: str
    quiet_hours_start: str
    quiet_hours_end: str


class FamilyRuleUpdateRequest(BaseModel):
    family_id: str
    rule_key: str
    is_enabled: bool
    config_json: dict[str, object] | None = None


class MemberCreateRequest(BaseModel):
    family_id: str
    role: str
    display_name: str
    birth_date: str | None = None
    is_active: bool = True


class MemberUpdateRequest(BaseModel):
    display_name: str
    birth_date: str | None = None
    is_active: bool = True


class NudgePrefUpdateRequest(BaseModel):
    member_id: str
    is_enabled: bool
    adult_opt_in: bool


class NudgeGenerateRequest(BaseModel):
    family_id: str
    member_id: str
    sensitivity: str = "safe"


class LinkRequest(BaseModel):
    family_id: str
    telegram_chat_id: int
    member_id: str | None = None


class TaskActionRequest(BaseModel):
    family_id: str


class PlanEditRequest(BaseModel):
    family_id: str
    summary_text: str


class TaskCreateRequest(BaseModel):
    family_id: str
    date_query: str
    title: str
    category: str = "CHORES"
    assigned_to_member_id: str | None = None
    source: str = "PANEL"


class KidsDoneRequest(BaseModel):
    family_id: str
    member_id: str | None = None
    item_title: str | None = None
    points: int | None = None


class SnapshotUploadRequest(BaseModel):
    family_id: str
    member_id: str
    date_hint: date
    telegram_chat_id: int
    intervals: list[dict[str, str]]


class SnapshotConfirmRequest(BaseModel):
    action: str
    override_intervals: list[dict[str, str]] | None = None


class TelegramWebhookRequest(BaseModel):
    family_id: str
    telegram_chat_id: int
    telegram_user_id: int
    message_text: str
    event_type: str = "MESSAGE"


class TaskSuggestion(BaseModel):
    title: str
    assigned_to_member_id: str
    reason: str


class TaskSuggestionApplyRequest(BaseModel):
    family_id: str
    date_query: str
    suggestions: list[TaskSuggestion] | None = None


class DietProfileUpsertRequest(BaseModel):
    family_id: str
    diet_type: str
    allergens: list[str] = []
    restrictions: list[str] = []
    macro_targets: dict[str, object] = {}
    notes: str | None = None


class DinnerVoteRequest(BaseModel):
    family_id: str
    member_id: str
    vote: str
    note: str | None = None


class DinnerFinalizeRequest(BaseModel):
    family_id: str
    now_iso: str | None = None


class KidsTemplateUpsertRequest(BaseModel):
    family_id: str
    name: str
    items: list[str]
    is_default: bool = False
    is_active: bool = True


app = FastAPI(title="Family OS Core API")


def _is_truthy(value: str | None) -> bool:
    if value is None:
        return False
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _database_url() -> str:
    return os.getenv("DATABASE_URL", "postgresql+psycopg://family:family@localhost:5432/family_os")


def _engine():
    return create_engine(_database_url(), pool_pre_ping=True)


def _run_migrations_and_verify_seed() -> None:
    alembic_ini_path = Path(__file__).resolve().parents[1] / "alembic.ini"
    script_location = Path(__file__).resolve().parents[1] / "alembic"
    core_api_root = Path(__file__).resolve().parents[1]
    config = Config(str(alembic_ini_path))
    config.set_main_option("sqlalchemy.url", _database_url())
    config.set_main_option("script_location", str(script_location))
    config.set_main_option("prepend_sys_path", str(core_api_root))

    command.upgrade(config, "head")

    engine = _engine()
    try:
        with engine.connect() as conn:
            seed_exists = conn.execute(
                text("SELECT 1 FROM families WHERE name = :name LIMIT 1"),
                {"name": _SEED_FAMILY_NAME},
            ).scalar()
        if not seed_exists:
            raise RuntimeError("Default seed verification failed")
    finally:
        engine.dispose()


def _query_one(query: str, params: dict[str, object]) -> dict[str, object] | None:
    engine = _engine()
    try:
        with engine.connect() as conn:
            row = conn.execute(text(query), params).mappings().first()
            return dict(row) if row else None
    finally:
        engine.dispose()


def _query_all(query: str, params: dict[str, object]) -> list[dict[str, object]]:
    engine = _engine()
    try:
        with engine.connect() as conn:
            rows = conn.execute(text(query), params).mappings().all()
            return [dict(row) for row in rows]
    finally:
        engine.dispose()


def _execute(query: str, params: dict[str, object]) -> None:
    engine = _engine()
    try:
        with engine.begin() as conn:
            conn.execute(text(query), params)
    finally:
        engine.dispose()


def _execute_returning_one(query: str, params: dict[str, object]) -> dict[str, object] | None:
    engine = _engine()
    try:
        with engine.begin() as conn:
            row = conn.execute(text(query), params).mappings().first()
            return dict(row) if row else None
    finally:
        engine.dispose()


def _log_sync_event(family_id: str, direction: str, event_type: str, payload: dict[str, object]) -> None:
    try:
        _execute(
            """
            INSERT INTO sync_events (id, family_id, direction, event_type, payload_json, created_at)
            VALUES (
                CAST(:id AS uuid),
                CAST(:family_id AS uuid),
                :direction,
                :event_type,
                CAST(:payload_json AS jsonb),
                NOW()
            )
            """,
            {
                "id": str(uuid4()),
                "family_id": family_id,
                "direction": direction,
                "event_type": event_type,
                "payload_json": json.dumps(payload),
            },
        )
    except Exception:
        logger.exception("Failed to persist sync event")


def _parse_hhmm_to_minutes(value: str) -> int:
    parts = value.split(":")
    if len(parts) < 2:
        return 0
    try:
        hours = int(parts[0])
        minutes = int(parts[1])
    except ValueError:
        return 0
    return max(0, min(23, hours)) * 60 + max(0, min(59, minutes))


def _interval_duration_minutes(interval: dict[str, object]) -> int:
    start = str(interval.get("start", ""))
    end = str(interval.get("end", ""))
    start_m = _parse_hhmm_to_minutes(start)
    end_m = _parse_hhmm_to_minutes(end)
    if end_m <= start_m:
        return 0
    return end_m - start_m


def require_parent_auth(x_parent_session: str | None = Header(default=None)) -> dict[str, str]:
    if not x_parent_session:
        raise HTTPException(status_code=401, detail="Parent auth required")

    row = _query_one(
        """
        SELECT token, family_id::text AS family_id
        FROM parent_sessions
        WHERE token = :token
          AND expires_at > NOW()
        LIMIT 1
        """,
        {"token": x_parent_session},
    )
    if row is None:
        raise HTTPException(status_code=401, detail="Parent auth required")

    if _session_sliding_ttl():
        _execute(
            """
            UPDATE parent_sessions
            SET expires_at = :expires_at
            WHERE token = :token
            """,
            {
                "expires_at": datetime.utcnow() + timedelta(days=_session_ttl_days()),
                "token": x_parent_session,
            },
        )

    return {"token": x_parent_session, "family_id": str(row["family_id"])}


def require_kids_token(x_kids_token: str | None = Header(default=None)) -> str:
    if x_kids_token != "kids-token":
        raise HTTPException(status_code=401, detail="Kids token required")
    return x_kids_token


def _default_plan_summary() -> str:
    return (
        "Pickup suggestion: waiting for calendar confirmation. "
        "Meal: one-pot dinner. Chores: Kitchen cleanup, Laundry, Trash out."
    )


def _normalize_task_source(raw_source: str) -> str:
    source = raw_source.strip().upper()
    mapped = _TASK_SOURCE_ALIASES.get(source, source)
    if mapped in _SUPPORTED_TASK_SOURCES:
        return mapped
    return "MANUAL"


def _parse_dt(value: object | None) -> datetime | None:
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            return None
    return None


def _ensure_default_tasks(family_id: str, plan_date: str) -> None:
    existing = _query_one(
        """
        SELECT 1
        FROM tasks
        WHERE family_id::text = :family_id
          AND date = CAST(:plan_date AS date)
        LIMIT 1
        """,
        {"family_id": family_id, "plan_date": plan_date},
    )
    if existing is not None:
        return

    default_titles = ["Kitchen cleanup", "Laundry", "Trash out"]
    for title in default_titles:
        _execute(
            """
            INSERT INTO tasks (
                id,
                family_id,
                date,
                title,
                category,
                assigned_to_member_id,
                status,
                source,
                created_at,
                completed_at
            )
            VALUES (
                CAST(:id AS uuid),
                CAST(:family_id AS uuid),
                CAST(:plan_date AS date),
                :title,
                'CHORES',
                NULL,
                'TODO',
                'ORCHESTRATOR',
                NOW(),
                NULL
            )
            """,
            {
                "id": str(uuid4()),
                "family_id": family_id,
                "plan_date": plan_date,
                "title": title,
            },
        )


def _upsert_draft_plan(family_id: str, plan_date: str) -> None:
    _execute(
        """
        INSERT INTO daily_plans (id, family_id, date, status, summary_text, created_at, approved_at)
        VALUES (
            CAST(:id AS uuid),
            CAST(:family_id AS uuid),
            CAST(:plan_date AS date),
            'DRAFT',
            :summary_text,
            NOW(),
            NULL
        )
        ON CONFLICT (family_id, date)
        DO UPDATE SET
            status = 'DRAFT',
            summary_text = EXCLUDED.summary_text
        """,
        {
            "id": str(uuid4()),
            "family_id": family_id,
            "plan_date": plan_date,
            "summary_text": _default_plan_summary(),
        },
    )
    _ensure_default_tasks(family_id, plan_date)


def _is_rule_enabled(family_id: str, rule_key: str, default: bool = True) -> bool:
    row = _query_one(
        """
        SELECT is_enabled
        FROM family_rules
        WHERE family_id::text = :family_id
          AND rule_key = :rule_key
        LIMIT 1
        """,
        {"family_id": family_id, "rule_key": rule_key},
    )
    if row is None:
        return default
    return bool(row["is_enabled"])


def _session_ttl_days() -> int:
    value = os.getenv("PARENT_SESSION_TTL_DAYS", "30")
    try:
        parsed = int(value)
    except ValueError:
        return 30
    return 30 if parsed <= 0 else parsed


def _single_session_per_family() -> bool:
    return _is_truthy(os.getenv("SINGLE_PARENT_SESSION_PER_FAMILY", "false"))


def _session_sliding_ttl() -> bool:
    return _is_truthy(os.getenv("SESSION_SLIDING_TTL", "true"))


def _assert_session_family_scope(session: dict[str, str], family_id: str) -> None:
    if session["family_id"] != family_id:
        raise HTTPException(status_code=403, detail="Session scope does not match family")


def _resolve_member_family_id(member_id: str) -> str | None:
    row = _query_one(
        """
        SELECT family_id::text AS family_id
        FROM members
        WHERE id::text = :member_id
        LIMIT 1
        """,
        {"member_id": member_id},
    )
    if row is None:
        return None
    return str(row["family_id"])


def _resolve_family_id_by_chat(telegram_chat_id: int) -> str | None:
    try:
        row = _query_one(
            """
            SELECT family_id::text AS family_id
            FROM channels
            WHERE telegram_chat_id = :telegram_chat_id
            LIMIT 1
            """,
            {"telegram_chat_id": telegram_chat_id},
        )
    except Exception:
        logger.exception("Failed to resolve family by chat id")
        return None
    if row is None:
        return None
    return str(row["family_id"])


def _generate_task_suggestions(family_id: str, date_query: str) -> list[dict[str, object]]:
    members = _query_all(
        """
        SELECT id::text AS id, display_name
        FROM members
        WHERE family_id::text = :family_id
          AND is_active = true
          AND role IN ('PARENT', 'PARENT_ADMIN')
        ORDER BY created_at ASC
        """,
        {"family_id": family_id},
    )
    if not members:
        return []

    ranking: list[dict[str, object]] = []
    for member in members:
        done_row = _query_one(
            """
            SELECT COUNT(*)::int AS done_count
            FROM tasks
            WHERE family_id::text = :family_id
              AND assigned_to_member_id::text = :member_id
              AND status = 'DONE'
              AND date >= CAST(:date_query AS date) - INTERVAL '14 days'
            """,
            {
                "family_id": family_id,
                "member_id": member["id"],
                "date_query": date_query,
            },
        )
        done_count = 0 if done_row is None else int(done_row["done_count"])

        cal_row = _query_one(
            """
            SELECT extracted_busy_intervals_json
            FROM calendar_snapshots
            WHERE family_id::text = :family_id
              AND member_id::text = :member_id
              AND date = CAST(:date_query AS date)
              AND status = 'CONFIRMED'
            ORDER BY confirmed_at DESC NULLS LAST, created_at DESC
            LIMIT 1
            """,
            {
                "family_id": family_id,
                "member_id": member["id"],
                "date_query": date_query,
            },
        )
        busy_minutes = 0
        if cal_row and isinstance(cal_row.get("extracted_busy_intervals_json"), list):
            busy_minutes = sum(
                _interval_duration_minutes(interval)
                for interval in cal_row["extracted_busy_intervals_json"]
                if isinstance(interval, dict)
            )

        load_score = done_count * 10 + busy_minutes
        ranking.append(
            {
                "id": str(member["id"]),
                "display_name": str(member["display_name"]),
                "done_count": done_count,
                "busy_minutes": busy_minutes,
                "load_score": load_score,
            }
        )

    ranking.sort(key=lambda x: int(x["load_score"]))
    suggestion_titles = ["Kitchen cleanup", "Laundry", "Trash out", "Market run"]
    suggestions: list[dict[str, object]] = []
    for idx, title in enumerate(suggestion_titles):
        member = ranking[idx % len(ranking)]
        suggestions.append(
            {
                "title": title,
                "assigned_to_member_id": member["id"],
                "assigned_to_display_name": member["display_name"],
                "reason": f"Load score {member['load_score']} (14d done={member['done_count']}, busy={member['busy_minutes']}m)",
                "score": member["load_score"],
            }
        )
    return suggestions


def _task_assignment_config(family_id: str) -> dict[str, object]:
    config: dict[str, object] = {
        "recent_done_weight": 10,
        "busy_minute_weight": 1,
        "daily_load_weight": 25,
        "max_tasks_per_day": 6,
        "parents_only": True,
        "active_only": True,
    }
    row = _query_one(
        """
        SELECT config_json
        FROM family_rules
        WHERE family_id::text = :family_id
          AND rule_key = 'TASK_ASSIGNMENT'
          AND is_enabled = true
        LIMIT 1
        """,
        {"family_id": family_id},
    )
    if row and isinstance(row.get("config_json"), dict):
        cfg = row["config_json"]
        config.update(cfg)
    return config


def _pick_best_member_for_task(family_id: str, date_query: str) -> str | None:
    cfg = _task_assignment_config(family_id)
    members = _query_all(
        """
        SELECT id::text AS id, role, is_active
        FROM members
        WHERE family_id::text = :family_id
        ORDER BY created_at ASC
        """,
        {"family_id": family_id},
    )
    candidates: list[dict[str, object]] = []
    for member in members:
        role = str(member.get("role", ""))
        if bool(cfg.get("parents_only", True)) and role not in {"PARENT", "PARENT_ADMIN"}:
            continue
        if bool(cfg.get("active_only", True)) and not bool(member.get("is_active", False)):
            continue
        member_id = str(member["id"])

        recent_done_row = _query_one(
            """
            SELECT COUNT(*)::int AS cnt
            FROM tasks
            WHERE family_id::text = :family_id
              AND assigned_to_member_id::text = :member_id
              AND status = 'DONE'
              AND date >= CAST(:date_query AS date) - INTERVAL '14 days'
            """,
            {"family_id": family_id, "member_id": member_id, "date_query": date_query},
        )
        recent_done = 0 if recent_done_row is None else int(recent_done_row["cnt"])

        daily_load_row = _query_one(
            """
            SELECT COUNT(*)::int AS cnt
            FROM tasks
            WHERE family_id::text = :family_id
              AND assigned_to_member_id::text = :member_id
              AND date = CAST(:date_query AS date)
            """,
            {"family_id": family_id, "member_id": member_id, "date_query": date_query},
        )
        daily_load = 0 if daily_load_row is None else int(daily_load_row["cnt"])

        if daily_load >= int(cfg.get("max_tasks_per_day", 6)):
            continue

        cal_row = _query_one(
            """
            SELECT extracted_busy_intervals_json
            FROM calendar_snapshots
            WHERE family_id::text = :family_id
              AND member_id::text = :member_id
              AND date = CAST(:date_query AS date)
              AND status = 'CONFIRMED'
            ORDER BY confirmed_at DESC NULLS LAST, created_at DESC
            LIMIT 1
            """,
            {"family_id": family_id, "member_id": member_id, "date_query": date_query},
        )
        busy_minutes = 0
        intervals_raw = cal_row.get("extracted_busy_intervals_json") if cal_row else None
        if isinstance(intervals_raw, list):
            busy_minutes = sum(_interval_duration_minutes(x) for x in intervals_raw if isinstance(x, dict))

        score = (
            recent_done * int(cfg.get("recent_done_weight", 10))
            + busy_minutes * int(cfg.get("busy_minute_weight", 1))
            + daily_load * int(cfg.get("daily_load_weight", 25))
        )
        candidates.append({"member_id": member_id, "score": score})

    if not candidates:
        return None
    candidates.sort(key=lambda x: int(x["score"]))
    return str(candidates[0]["member_id"])


def _assign_open_tasks_worker(family_id: str, date_query: str) -> dict[str, int]:
    open_tasks = _query_all(
        """
        SELECT id::text AS id
        FROM tasks
        WHERE family_id::text = :family_id
          AND date = CAST(:date_query AS date)
          AND assigned_to_member_id IS NULL
        ORDER BY created_at ASC
        """,
        {"family_id": family_id, "date_query": date_query},
    )
    assigned = 0
    for task in open_tasks:
        member_id = _pick_best_member_for_task(family_id, date_query)
        if member_id is None:
            continue
        _execute(
            """
            UPDATE tasks
            SET assigned_to_member_id = CAST(:member_id AS uuid),
                source = 'ORCHESTRATOR'
            WHERE id::text = :task_id
            """,
            {"task_id": str(task["id"]), "member_id": member_id},
        )
        assigned += 1
    return {"open_count": len(open_tasks), "assigned_count": assigned}


def _update_kids_gamification(
    family_id: str,
    member_id: str,
    item_key: str,
    item_title: str,
    points: int,
    today_str: str,
) -> dict[str, object]:
    inserted = _execute_returning_one(
        """
        INSERT INTO kids_item_completions (id, family_id, member_id, date, item_key, item_title, points, created_at)
        VALUES (
            CAST(:id AS uuid),
            CAST(:family_id AS uuid),
            CAST(:member_id AS uuid),
            CAST(:date AS date),
            :item_key,
            :item_title,
            :points,
            NOW()
        )
        ON CONFLICT (member_id, date, item_key)
        DO NOTHING
        RETURNING id::text AS id
        """,
        {
            "id": str(uuid4()),
            "family_id": family_id,
            "member_id": member_id,
            "date": today_str,
            "item_key": item_key,
            "item_title": item_title,
            "points": points,
        },
    )
    points_gain = points if inserted is not None else 0

    done_row = _query_one(
        """
        SELECT COUNT(*)::int AS cnt
        FROM kids_item_completions
        WHERE member_id::text = :member_id
          AND date = CAST(:date AS date)
        """,
        {"member_id": member_id, "date": today_str},
    )
    done_count = 0 if done_row is None else int(done_row["cnt"])

    template_row = _query_one(
        """
        SELECT items_json
        FROM kids_templates
        WHERE family_id::text = :family_id
          AND is_default = true
          AND is_active = true
        ORDER BY updated_at DESC
        LIMIT 1
        """,
        {"family_id": family_id},
    )
    template_count = 3
    if template_row and isinstance(template_row.get("items_json"), list):
        template_count = max(1, len(template_row["items_json"]))

    completed_day = done_count >= template_count

    streak_row = _query_one(
        """
        SELECT current_streak, best_streak, last_completed_date::text AS last_completed_date, total_points
        FROM kids_streaks
        WHERE member_id::text = :member_id
        LIMIT 1
        """,
        {"member_id": member_id},
    )

    current_streak = 0
    best_streak = 0
    total_points = points_gain
    if streak_row is None:
        if completed_day:
            current_streak = 1
            best_streak = 1
        _execute(
            """
            INSERT INTO kids_streaks (member_id, current_streak, best_streak, last_completed_date, total_points, updated_at)
            VALUES (
                CAST(:member_id AS uuid),
                :current_streak,
                :best_streak,
                CAST(:last_completed_date AS date),
                :total_points,
                NOW()
            )
            """,
            {
                "member_id": member_id,
                "current_streak": current_streak,
                "best_streak": best_streak,
                "last_completed_date": today_str if completed_day else None,
                "total_points": total_points,
            },
        )
    else:
        current_streak = int(streak_row["current_streak"])
        best_streak = int(streak_row["best_streak"])
        total_points = int(streak_row["total_points"]) + points_gain
        last_completed_raw = streak_row["last_completed_date"]

        if completed_day:
            if last_completed_raw == today_str:
                pass
            else:
                previous_day = (date.fromisoformat(today_str) - timedelta(days=1)).isoformat()
                if last_completed_raw == previous_day:
                    current_streak += 1
                else:
                    current_streak = 1
                best_streak = max(best_streak, current_streak)

        _execute(
            """
            UPDATE kids_streaks
            SET current_streak = :current_streak,
                best_streak = :best_streak,
                last_completed_date = CAST(:last_completed_date AS date),
                total_points = :total_points,
                updated_at = NOW()
            WHERE member_id::text = :member_id
            """,
            {
                "member_id": member_id,
                "current_streak": current_streak,
                "best_streak": best_streak,
                "last_completed_date": today_str if completed_day else last_completed_raw,
                "total_points": total_points,
            },
        )

    if completed_day and current_streak in {3, 7, 14}:
        badge_key = f"STREAK_{current_streak}"
        _execute(
            """
            INSERT INTO kids_badges (id, member_id, badge_key, awarded_at, meta_json)
            VALUES (
                CAST(:id AS uuid),
                CAST(:member_id AS uuid),
                :badge_key,
                NOW(),
                CAST(:meta_json AS jsonb)
            )
            ON CONFLICT (member_id, badge_key)
            DO NOTHING
            """,
            {
                "id": str(uuid4()),
                "member_id": member_id,
                "badge_key": badge_key,
                "meta_json": json.dumps({"streak": current_streak}),
            },
        )

    if completed_day and current_streak > 0 and current_streak % 7 == 0:
        _execute(
            """
            INSERT INTO parent_rewards (id, family_id, member_id, reward_key, status, created_at, redeemed_at)
            VALUES (
                CAST(:id AS uuid),
                CAST(:family_id AS uuid),
                CAST(:member_id AS uuid),
                'FAMILY_TREAT',
                'PENDING',
                NOW(),
                NULL
            )
            """,
            {
                "id": str(uuid4()),
                "family_id": family_id,
                "member_id": member_id,
            },
        )

    return {
        "points_gain": points_gain,
        "total_points": total_points,
        "current_streak": current_streak,
        "best_streak": best_streak,
        "completed_day": completed_day,
    }


@app.on_event("startup")
def run_db_bootstrap() -> None:
    if not _is_truthy(os.getenv("AUTO_MIGRATE_ON_STARTUP", "true")):
        logger.info("AUTO_MIGRATE_ON_STARTUP is disabled")
        return

    strict = _is_truthy(os.getenv("AUTO_MIGRATE_STRICT", "false"))
    try:
        _run_migrations_and_verify_seed()
        logger.info("Migrations and seed verification completed")
    except Exception:
        logger.exception("Failed to run migrations/seed verification")
        if strict:
            raise


@app.post("/api/auth/pin/login")
def pin_login(payload: PinLoginRequest) -> dict[str, str]:
    row = _query_one(
        """
        SELECT pin
        FROM family_auth_pins
        WHERE family_id::text = :family_id
        LIMIT 1
        """,
        {"family_id": payload.family_id},
    )
    expected_pin = _DEFAULT_PIN if row is None else str(row["pin"])
    if payload.pin != expected_pin:
        raise HTTPException(status_code=401, detail="Invalid PIN")

    _execute(
        """
        DELETE FROM parent_sessions
        WHERE expires_at <= NOW()
        """,
        {},
    )

    if _single_session_per_family():
        _execute(
            """
            DELETE FROM parent_sessions
            WHERE family_id::text = :family_id
            """,
            {"family_id": payload.family_id},
        )

    session_token = f"parent-{uuid4()}"
    _execute(
        """
        INSERT INTO parent_sessions (id, family_id, token, expires_at, created_at)
        VALUES (
            CAST(:id AS uuid),
            CAST(:family_id AS uuid),
            :token,
            :expires_at,
            :created_at
        )
        """,
        {
            "id": str(uuid4()),
            "family_id": payload.family_id,
            "token": session_token,
            "expires_at": datetime.utcnow() + timedelta(days=_session_ttl_days()),
            "created_at": datetime.utcnow(),
        },
    )
    return {"session": session_token, "family_id": payload.family_id}


@app.post("/api/auth/logout")
def logout(session: dict[str, str] = Depends(require_parent_auth)) -> dict[str, str]:
    _execute(
        """
        DELETE FROM parent_sessions
        WHERE token = :token
        """,
        {"token": session["token"]},
    )
    return {"status": "ok"}


@app.post("/api/telegram/ingest", response_model=TelegramIngestResponse)
def telegram_ingest(payload: TelegramIngestRequest) -> TelegramIngestResponse:
    actions = route_telegram_message(STORE, payload)
    family_id = _resolve_family_id_by_chat(payload.telegram_chat_id)
    if family_id is not None:
        _log_sync_event(
            family_id,
            "TELEGRAM_TO_PANEL",
            "TELEGRAM_INGEST",
            {
                "chat_id": payload.telegram_chat_id,
                "user_id": payload.telegram_user_id,
                "message_text": payload.message_text,
                "actions": [action.model_dump() for action in actions],
            },
        )
    return TelegramIngestResponse(actions=actions)


@app.post("/api/telegram/webhook", response_model=TelegramIngestResponse)
def telegram_webhook(payload: TelegramWebhookRequest) -> TelegramIngestResponse:
    ingest_payload = TelegramIngestRequest(
        telegram_chat_id=payload.telegram_chat_id,
        telegram_user_id=payload.telegram_user_id,
        message_text=payload.message_text,
        attachments=[],
    )
    actions = route_telegram_message(STORE, ingest_payload)
    _log_sync_event(
        payload.family_id,
        "TELEGRAM_TO_PANEL",
        payload.event_type,
        {
            "chat_id": payload.telegram_chat_id,
            "user_id": payload.telegram_user_id,
            "message_text": payload.message_text,
            "actions": [action.model_dump() for action in actions],
        },
    )
    return TelegramIngestResponse(actions=actions)


@app.get("/api/sync/events")
def get_sync_events(
    family_id: str,
    limit: int = 50,
    session: dict[str, str] = Depends(require_parent_auth),
) -> dict[str, list[dict[str, object]]]:
    _assert_session_family_scope(session, family_id)
    bounded_limit = max(1, min(200, limit))
    rows = _query_all(
        """
        SELECT id::text AS id, direction, event_type, payload_json, created_at
        FROM sync_events
        WHERE family_id::text = :family_id
        ORDER BY created_at DESC
        LIMIT :limit
        """,
        {"family_id": family_id, "limit": bounded_limit},
    )
    return {"events": rows}


@app.get("/api/family")
def get_family(family_id: str) -> dict[str, str]:
    row = _query_one(
        """
        SELECT id::text AS id, name, timezone
        FROM families
        WHERE id::text = :family_id
        LIMIT 1
        """,
        {"family_id": family_id},
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Family not found")
    return {"id": str(row["id"]), "name": str(row["name"]), "timezone": str(row["timezone"])}


@app.put("/api/family")
def put_family(payload: FamilyUpsertRequest) -> dict[str, str]:
    _execute(
        """
        INSERT INTO families (id, name, timezone, created_at)
        VALUES (CAST(:id AS uuid), :name, :timezone, NOW())
        ON CONFLICT (id)
        DO UPDATE SET
            name = EXCLUDED.name,
            timezone = EXCLUDED.timezone
        """,
        {
            "id": payload.family_id,
            "name": payload.name,
            "timezone": payload.timezone,
        },
    )
    return {"id": payload.family_id, "name": payload.name, "timezone": payload.timezone}


@app.get("/api/family/settings")
def get_family_settings(family_id: str, session: dict[str, str] = Depends(require_parent_auth)) -> dict[str, str]:
    _assert_session_family_scope(session, family_id)
    row = _query_one(
        """
        SELECT language, week_starts_on, quiet_hours_start::text AS quiet_hours_start, quiet_hours_end::text AS quiet_hours_end
        FROM family_settings
        WHERE family_id::text = :family_id
        LIMIT 1
        """,
        {"family_id": family_id},
    )
    if row is None:
        return {
            "family_id": family_id,
            "language": "tr",
            "week_starts_on": "MONDAY",
            "quiet_hours_start": "23:00:00",
            "quiet_hours_end": "07:30:00",
        }
    return {
        "family_id": family_id,
        "language": str(row["language"]),
        "week_starts_on": str(row["week_starts_on"]),
        "quiet_hours_start": str(row["quiet_hours_start"]),
        "quiet_hours_end": str(row["quiet_hours_end"]),
    }


@app.put("/api/family/settings")
def put_family_settings(payload: FamilySettingsUpdateRequest, session: dict[str, str] = Depends(require_parent_auth)) -> dict[str, str]:
    _assert_session_family_scope(session, payload.family_id)
    _execute(
        """
        INSERT INTO family_settings (
            id,
            family_id,
            language,
            week_starts_on,
            quiet_hours_start,
            quiet_hours_end,
            created_at,
            updated_at
        )
        VALUES (
            CAST(:id AS uuid),
            CAST(:family_id AS uuid),
            :language,
            :week_starts_on,
            CAST(:quiet_hours_start AS time),
            CAST(:quiet_hours_end AS time),
            NOW(),
            NOW()
        )
        ON CONFLICT (family_id)
        DO UPDATE SET
            language = EXCLUDED.language,
            week_starts_on = EXCLUDED.week_starts_on,
            quiet_hours_start = EXCLUDED.quiet_hours_start,
            quiet_hours_end = EXCLUDED.quiet_hours_end,
            updated_at = NOW()
        """,
        {
            "id": str(uuid4()),
            "family_id": payload.family_id,
            "language": payload.language,
            "week_starts_on": payload.week_starts_on,
            "quiet_hours_start": payload.quiet_hours_start,
            "quiet_hours_end": payload.quiet_hours_end,
        },
    )
    _log_sync_event(
        payload.family_id,
        "PANEL_TO_TELEGRAM",
        "FAMILY_SETTINGS_UPDATED",
        {
            "language": payload.language,
            "week_starts_on": payload.week_starts_on,
            "quiet_hours_start": payload.quiet_hours_start,
            "quiet_hours_end": payload.quiet_hours_end,
        },
    )
    return {
        "family_id": payload.family_id,
        "language": payload.language,
        "week_starts_on": payload.week_starts_on,
        "quiet_hours_start": payload.quiet_hours_start,
        "quiet_hours_end": payload.quiet_hours_end,
    }


@app.get("/api/family/rules")
def get_family_rules(family_id: str, session: dict[str, str] = Depends(require_parent_auth)) -> dict[str, list[dict[str, object]]]:
    _assert_session_family_scope(session, family_id)
    rows = _query_all(
        """
        SELECT rule_key, is_enabled, config_json
        FROM family_rules
        WHERE family_id::text = :family_id
        ORDER BY rule_key ASC
        """,
        {"family_id": family_id},
    )
    return {"rules": rows}


@app.get("/api/planning/diet-profiles")
def get_diet_profiles(
    family_id: str,
    session: dict[str, str] = Depends(require_parent_auth),
) -> dict[str, list[dict[str, object]]]:
    _assert_session_family_scope(session, family_id)
    rows = _query_all(
        """
        SELECT member_id::text AS member_id,
               diet_type,
               allergens_json,
               restrictions_json,
               macro_targets_json,
               notes
        FROM member_diet_profiles
        WHERE family_id::text = :family_id
        ORDER BY created_at ASC
        """,
        {"family_id": family_id},
    )
    return {
        "profiles": [
            {
                "member_id": str(row["member_id"]),
                "diet_type": str(row["diet_type"]),
                "allergens": row.get("allergens_json") or [],
                "restrictions": row.get("restrictions_json") or [],
                "macro_targets": row.get("macro_targets_json") or {},
                "notes": row.get("notes"),
            }
            for row in rows
        ]
    }


@app.put("/api/planning/diet-profile/{member_id}")
def put_diet_profile(
    member_id: str,
    payload: DietProfileUpsertRequest,
    session: dict[str, str] = Depends(require_parent_auth),
) -> dict[str, object]:
    _assert_session_family_scope(session, payload.family_id)

    member_family_id = _resolve_member_family_id(member_id)
    if member_family_id is None:
        raise HTTPException(status_code=404, detail="Member not found")
    _assert_session_family_scope(session, member_family_id)

    _execute(
        """
        INSERT INTO member_diet_profiles (
            id,
            family_id,
            member_id,
            diet_type,
            allergens_json,
            restrictions_json,
            macro_targets_json,
            notes,
            created_at,
            updated_at
        )
        VALUES (
            CAST(:id AS uuid),
            CAST(:family_id AS uuid),
            CAST(:member_id AS uuid),
            :diet_type,
            CAST(:allergens_json AS jsonb),
            CAST(:restrictions_json AS jsonb),
            CAST(:macro_targets_json AS jsonb),
            :notes,
            NOW(),
            NOW()
        )
        ON CONFLICT (member_id)
        DO UPDATE SET
            family_id = EXCLUDED.family_id,
            diet_type = EXCLUDED.diet_type,
            allergens_json = EXCLUDED.allergens_json,
            restrictions_json = EXCLUDED.restrictions_json,
            macro_targets_json = EXCLUDED.macro_targets_json,
            notes = EXCLUDED.notes,
            updated_at = NOW()
        """,
        {
            "id": str(uuid4()),
            "family_id": payload.family_id,
            "member_id": member_id,
            "diet_type": payload.diet_type.strip().upper(),
            "allergens_json": json.dumps(payload.allergens),
            "restrictions_json": json.dumps(payload.restrictions),
            "macro_targets_json": json.dumps(payload.macro_targets),
            "notes": payload.notes,
        },
    )

    return {
        "member_id": member_id,
        "family_id": payload.family_id,
        "diet_type": payload.diet_type.strip().upper(),
        "allergens": payload.allergens,
        "restrictions": payload.restrictions,
        "macro_targets": payload.macro_targets,
        "notes": payload.notes,
    }


@app.get("/api/planning/dinner/history")
def get_dinner_history(
    family_id: str,
    days: int = 30,
    session: dict[str, str] = Depends(require_parent_auth),
) -> dict[str, list[dict[str, object]]]:
    _assert_session_family_scope(session, family_id)
    bounded_days = max(1, min(90, days))
    rows = _query_all(
        """
        SELECT served_date::text AS served_date,
               meal_name,
               ingredients_json,
               diet_fit_json
        FROM dinner_history
        WHERE family_id::text = :family_id
          AND served_date >= CURRENT_DATE - (:days || ' days')::interval
        ORDER BY served_date DESC
        """,
        {"family_id": family_id, "days": bounded_days},
    )
    return {"history": rows}


@app.post("/api/planning/dinner/run")
def run_dinner_planning(
    family_id: str,
    session: dict[str, str] = Depends(require_parent_auth),
) -> dict[str, object]:
    _assert_session_family_scope(session, family_id)

    profile_rows = _query_all(
        """
        SELECT member_id::text AS member_id,
               diet_type,
               allergens_json,
               restrictions_json,
               macro_targets_json,
               notes
        FROM member_diet_profiles
        WHERE family_id::text = :family_id
        """,
        {"family_id": family_id},
    )
    history_rows = _query_all(
        """
        SELECT served_date::text AS served_date,
               meal_name,
               ingredients_json,
               diet_fit_json
        FROM dinner_history
        WHERE family_id::text = :family_id
          AND served_date >= CURRENT_DATE - INTERVAL '30 days'
        ORDER BY served_date DESC
        """,
        {"family_id": family_id},
    )

    now = datetime.utcnow()
    today = date.today()
    context = build_dinner_context(family_id=family_id, plan_date=today, diet_profiles=profile_rows, dinner_history=history_rows)
    ai_result = choose_dinner_with_ai(context)

    existing = _query_one(
        """
        SELECT COALESCE(MAX(attempt_no), 0) AS max_attempt
        FROM dinner_plans
        WHERE family_id::text = :family_id
          AND plan_date = CURRENT_DATE
        """,
        {"family_id": family_id},
    )
    next_attempt = int(existing["max_attempt"]) + 1 if existing and existing.get("max_attempt") is not None else 1

    plan_id = str(uuid4())
    response_deadline_at = now + timedelta(minutes=30)
    cutoff_at = datetime.combine(today, datetime.min.time()).replace(hour=11, minute=0)

    _execute(
        """
        INSERT INTO dinner_plans (
            id,
            family_id,
            plan_date,
            attempt_no,
            status,
            chosen_meal_name,
            ai_reasoning_summary,
            response_deadline_at,
            cutoff_at,
            decision_reason,
            finalized_at,
            created_at,
            updated_at
        )
        VALUES (
            CAST(:id AS uuid),
            CAST(:family_id AS uuid),
            CURRENT_DATE,
            :attempt_no,
            'PENDING_APPROVAL',
            :chosen_meal_name,
            :ai_reasoning_summary,
            :response_deadline_at,
            :cutoff_at,
            NULL,
            NULL,
            NOW(),
            NOW()
        )
        """,
        {
            "id": plan_id,
            "family_id": family_id,
            "attempt_no": next_attempt,
            "chosen_meal_name": ai_result["chosen_meal_name"],
            "ai_reasoning_summary": ai_result["ai_reasoning_summary"],
            "response_deadline_at": response_deadline_at,
            "cutoff_at": cutoff_at,
        },
    )

    for candidate in ai_result["candidates"]:
        _execute(
            """
            INSERT INTO dinner_plan_candidates (
                id,
                dinner_plan_id,
                meal_name,
                ingredients_json,
                nutrition_meta_json,
                similarity_score,
                is_selected,
                created_at
            )
            VALUES (
                CAST(:id AS uuid),
                CAST(:dinner_plan_id AS uuid),
                :meal_name,
                CAST(:ingredients_json AS jsonb),
                CAST(:nutrition_meta_json AS jsonb),
                :similarity_score,
                :is_selected,
                NOW()
            )
            """,
            {
                "id": str(uuid4()),
                "dinner_plan_id": plan_id,
                "meal_name": candidate["meal_name"],
                "ingredients_json": json.dumps(candidate["ingredients"]),
                "nutrition_meta_json": json.dumps(candidate["nutrition_meta"]),
                "similarity_score": candidate["similarity_score"],
                "is_selected": bool(candidate.get("is_selected", False)),
            },
        )

    return {
        "plan_id": plan_id,
        "attempt_no": next_attempt,
        "status": "PENDING_APPROVAL",
        "chosen_meal_name": ai_result["chosen_meal_name"],
    }


@app.get("/api/planning/dinner/today")
def get_today_dinner_plan(
    family_id: str,
    session: dict[str, str] = Depends(require_parent_auth),
) -> dict[str, object]:
    _assert_session_family_scope(session, family_id)
    row = _query_one(
        """
        SELECT id::text AS id,
               attempt_no,
               status,
               chosen_meal_name,
               ai_reasoning_summary,
               response_deadline_at,
               cutoff_at,
               decision_reason,
               finalized_at
        FROM dinner_plans
        WHERE family_id::text = :family_id
          AND plan_date = CURRENT_DATE
        ORDER BY attempt_no DESC
        LIMIT 1
        """,
        {"family_id": family_id},
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Dinner plan not found")
    return row


@app.get("/api/planning/dinner/candidates")
def get_dinner_candidates(
    plan_id: str,
    family_id: str,
    session: dict[str, str] = Depends(require_parent_auth),
) -> dict[str, list[dict[str, object]]]:
    _assert_session_family_scope(session, family_id)
    rows = _query_all(
        """
        SELECT meal_name, similarity_score, is_selected
        FROM dinner_plan_candidates
        WHERE dinner_plan_id::text = :plan_id
        ORDER BY created_at ASC
        """,
        {"plan_id": plan_id},
    )
    return {"candidates": rows}


@app.post("/api/planning/dinner/{plan_id}/vote")
def vote_dinner_plan(
    plan_id: str,
    payload: DinnerVoteRequest,
    session: dict[str, str] = Depends(require_parent_auth),
) -> dict[str, object]:
    _assert_session_family_scope(session, payload.family_id)
    member_family_id = _resolve_member_family_id(payload.member_id)
    if member_family_id is None:
        raise HTTPException(status_code=404, detail="Member not found")
    _assert_session_family_scope(session, member_family_id)

    vote = payload.vote.strip().upper()
    if vote not in {"APPROVE", "REJECT"}:
        raise HTTPException(status_code=400, detail="Invalid vote")

    _execute(
        """
        INSERT INTO dinner_approval_votes (
            id,
            dinner_plan_id,
            family_id,
            member_id,
            vote,
            note,
            voted_at
        )
        VALUES (
            CAST(:id AS uuid),
            CAST(:dinner_plan_id AS uuid),
            CAST(:family_id AS uuid),
            CAST(:member_id AS uuid),
            :vote,
            :note,
            NOW()
        )
        ON CONFLICT (dinner_plan_id, member_id)
        DO UPDATE SET
            vote = EXCLUDED.vote,
            note = EXCLUDED.note,
            voted_at = NOW()
        """,
        {
            "id": str(uuid4()),
            "dinner_plan_id": plan_id,
            "family_id": payload.family_id,
            "member_id": payload.member_id,
            "vote": vote,
            "note": payload.note,
        },
    )
    return {"status": "recorded", "plan_id": plan_id, "vote": vote}


@app.post("/api/planning/dinner/{plan_id}/finalize")
def finalize_dinner_plan(
    plan_id: str,
    payload: DinnerFinalizeRequest,
    session: dict[str, str] = Depends(require_parent_auth),
) -> dict[str, object]:
    _assert_session_family_scope(session, payload.family_id)
    plan = _query_one(
        """
        SELECT id::text AS id,
               family_id::text AS family_id,
               attempt_no,
               chosen_meal_name,
               response_deadline_at,
               cutoff_at
        FROM dinner_plans
        WHERE id::text = :plan_id
          AND family_id::text = :family_id
        LIMIT 1
        """,
        {"plan_id": plan_id, "family_id": payload.family_id},
    )
    if plan is None:
        raise HTTPException(status_code=404, detail="Dinner plan not found")

    votes = _query_all(
        """
        SELECT member_id::text AS member_id, vote
        FROM dinner_approval_votes
        WHERE dinner_plan_id::text = :plan_id
        """,
        {"plan_id": plan_id},
    )

    now = _parse_dt(payload.now_iso) or datetime.utcnow()
    response_deadline_at = _parse_dt(plan.get("response_deadline_at"))
    cutoff_at = _parse_dt(plan.get("cutoff_at"))
    if response_deadline_at is None or cutoff_at is None:
        raise HTTPException(status_code=500, detail="Dinner plan deadlines are invalid")

    decision = evaluate_decision(
        votes=votes,
        response_deadline_at=response_deadline_at,
        now=now,
        cutoff_at=cutoff_at,
        attempt_no=int(plan["attempt_no"]),
        max_attempts=3,
    )

    if not decision.get("finalized", False):
        return decision

    status = str(decision["status"])
    _execute(
        """
        UPDATE dinner_plans
        SET status = :status,
            decision_reason = :decision_reason,
            finalized_at = NOW(),
            updated_at = NOW()
        WHERE id::text = :plan_id
        """,
        {"plan_id": plan_id, "status": status, "decision_reason": status},
    )

    selected = _query_one(
        """
        SELECT ingredients_json
        FROM dinner_plan_candidates
        WHERE dinner_plan_id::text = :plan_id
          AND is_selected = true
        ORDER BY created_at DESC
        LIMIT 1
        """,
        {"plan_id": plan_id},
    )
    ingredients_json = selected.get("ingredients_json") if selected else []
    ingredients = ingredients_json if isinstance(ingredients_json, list) else []

    _execute(
        """
        INSERT INTO shopping_lists (
            id,
            family_id,
            dinner_plan_id,
            items_json,
            status,
            sent_to_telegram_at,
            created_at,
            updated_at
        )
        VALUES (
            CAST(:id AS uuid),
            CAST(:family_id AS uuid),
            CAST(:dinner_plan_id AS uuid),
            CAST(:items_json AS jsonb),
            'READY',
            NULL,
            NOW(),
            NOW()
        )
        ON CONFLICT (dinner_plan_id)
        DO UPDATE SET
            items_json = EXCLUDED.items_json,
            status = EXCLUDED.status,
            updated_at = NOW()
        """,
        {
            "id": str(uuid4()),
            "family_id": payload.family_id,
            "dinner_plan_id": plan_id,
            "items_json": json.dumps(ingredients),
        },
    )

    _execute(
        """
        INSERT INTO dinner_history (
            id,
            family_id,
            source_plan_id,
            served_date,
            meal_name,
            ingredients_json,
            diet_fit_json,
            created_at
        )
        VALUES (
            CAST(:id AS uuid),
            CAST(:family_id AS uuid),
            CAST(:source_plan_id AS uuid),
            CURRENT_DATE,
            :meal_name,
            CAST(:ingredients_json AS jsonb),
            CAST(:diet_fit_json AS jsonb),
            NOW()
        )
        """,
        {
            "id": str(uuid4()),
            "family_id": payload.family_id,
            "source_plan_id": plan_id,
            "meal_name": str(plan.get("chosen_meal_name") or "AI Dinner"),
            "ingredients_json": json.dumps(ingredients),
            "diet_fit_json": json.dumps({"decision": status}),
        },
    )

    return {
        "status": status,
        "plan_id": plan_id,
        "finalized": True,
    }


@app.post("/api/planning/dinner/finalize-window")
def finalize_dinner_window(
    family_id: str,
    session: dict[str, str] = Depends(require_parent_auth),
) -> dict[str, object]:
    _assert_session_family_scope(session, family_id)
    plan = _query_one(
        """
        SELECT id::text AS id
        FROM dinner_plans
        WHERE family_id::text = :family_id
          AND plan_date = CURRENT_DATE
          AND status = 'PENDING_APPROVAL'
        ORDER BY attempt_no DESC
        LIMIT 1
        """,
        {"family_id": family_id},
    )
    if plan is None:
        return {"status": "ok", "processed": 0}

    result = finalize_dinner_plan(
        str(plan["id"]),
        DinnerFinalizeRequest(family_id=family_id, now_iso=None),
        session,
    )
    if result.get("status") == "RETRY":
        run_dinner_planning(family_id, session)
        return {"status": "ok", "processed": 1, "action": "retry"}
    return {"status": "ok", "processed": 1, "action": "finalized", "result": result}


@app.put("/api/family/rules")
def put_family_rule(payload: FamilyRuleUpdateRequest, session: dict[str, str] = Depends(require_parent_auth)) -> dict[str, object]:
    _assert_session_family_scope(session, payload.family_id)
    config_json = payload.config_json or {}
    _execute(
        """
        INSERT INTO family_rules (id, family_id, rule_key, is_enabled, config_json, created_at, updated_at)
        VALUES (
            CAST(:id AS uuid),
            CAST(:family_id AS uuid),
            :rule_key,
            :is_enabled,
            CAST(:config_json AS jsonb),
            NOW(),
            NOW()
        )
        ON CONFLICT (family_id, rule_key)
        DO UPDATE SET
            is_enabled = EXCLUDED.is_enabled,
            config_json = EXCLUDED.config_json,
            updated_at = NOW()
        """,
        {
            "id": str(uuid4()),
            "family_id": payload.family_id,
            "rule_key": payload.rule_key,
            "is_enabled": payload.is_enabled,
            "config_json": json.dumps(config_json),
        },
    )
    _log_sync_event(
        payload.family_id,
        "PANEL_TO_TELEGRAM",
        "FAMILY_RULE_UPDATED",
        {
            "rule_key": payload.rule_key,
            "is_enabled": payload.is_enabled,
        },
    )
    return {
        "family_id": payload.family_id,
        "rule_key": payload.rule_key,
        "is_enabled": payload.is_enabled,
    }


@app.get("/api/members")
def members_get(family_id: str) -> dict[str, list[dict[str, object]]]:
    rows = _query_all(
        """
        SELECT id::text AS id, role, display_name, birth_date, is_active
        FROM members
        WHERE family_id::text = :family_id
        ORDER BY created_at ASC
        """,
        {"family_id": family_id},
    )
    return {"members": rows}


@app.post("/api/members")
def members_post(payload: MemberCreateRequest) -> dict[str, object]:
    member_id = str(uuid4())
    _execute(
        """
        INSERT INTO members (id, family_id, role, display_name, birth_date, birth_year, is_active, created_at)
        VALUES (
            CAST(:id AS uuid),
            CAST(:family_id AS uuid),
            CAST(:role AS member_role),
            :display_name,
            :birth_date,
            :birth_year,
            :is_active,
            NOW()
        )
        """,
        {
            "id": member_id,
            "family_id": payload.family_id,
            "role": payload.role,
            "display_name": payload.display_name,
            "birth_date": payload.birth_date,
            "birth_year": int(payload.birth_date[:4]) if payload.birth_date else None,
            "is_active": payload.is_active,
        },
    )
    return {
        "id": member_id,
        "role": payload.role,
        "display_name": payload.display_name,
        "birth_date": payload.birth_date,
        "is_active": payload.is_active,
    }


@app.put("/api/members/{member_id}")
def members_put(member_id: str, payload: MemberUpdateRequest) -> dict[str, object]:
    _execute(
        """
        UPDATE members
        SET display_name = :display_name,
            birth_date = :birth_date,
            birth_year = :birth_year,
            is_active = :is_active
        WHERE id::text = :member_id
        """,
        {
            "member_id": member_id,
            "display_name": payload.display_name,
            "birth_date": payload.birth_date,
            "birth_year": int(payload.birth_date[:4]) if payload.birth_date else None,
            "is_active": payload.is_active,
        },
    )
    row = _query_one(
        """
        SELECT id::text AS id, display_name, birth_date, is_active
        FROM members
        WHERE id::text = :member_id
        LIMIT 1
        """,
        {"member_id": member_id},
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Member not found")
    return row


@app.get("/api/kids/templates")
def kids_templates(session: dict[str, str] = Depends(require_parent_auth)) -> dict[str, list[dict[str, object]]]:
    rows = _query_all(
        """
        SELECT name, items_json AS items, is_default, is_active
        FROM kids_templates
        WHERE is_active = true
          AND family_id::text = :family_id
        ORDER BY is_default DESC, updated_at DESC
        """,
        {"family_id": session["family_id"]},
    )
    return {"templates": rows}


@app.post("/api/kids/templates")
def kids_templates_create(
    payload: KidsTemplateUpsertRequest | None = None,
    session: dict[str, str] = Depends(require_parent_auth),
) -> dict[str, object]:
    if payload is None:
        return {"status": "created"}

    _assert_session_family_scope(session, payload.family_id)

    template_id = str(uuid4())
    _execute(
        """
        INSERT INTO kids_templates (id, family_id, name, items_json, is_default, is_active, created_at, updated_at)
        VALUES (
            CAST(:id AS uuid),
            CAST(:family_id AS uuid),
            :name,
            CAST(:items_json AS jsonb),
            :is_default,
            :is_active,
            :created_at,
            :updated_at
        )
        ON CONFLICT (family_id, name)
        DO UPDATE SET
            items_json = EXCLUDED.items_json,
            is_default = EXCLUDED.is_default,
            is_active = EXCLUDED.is_active,
            updated_at = EXCLUDED.updated_at
        """,
        {
            "id": template_id,
            "family_id": payload.family_id,
            "name": payload.name,
            "items_json": json.dumps(payload.items),
            "is_default": payload.is_default,
            "is_active": payload.is_active,
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
        },
    )
    return {"status": "created", "name": payload.name}


@app.put("/api/kids/templates/{template_id}")
def kids_templates_update(
    template_id: str,
    payload: KidsTemplateUpsertRequest | None = None,
    session: dict[str, str] = Depends(require_parent_auth),
) -> dict[str, object]:
    if payload is None:
        row = _query_one(
            """
            SELECT family_id::text AS family_id
            FROM kids_templates
            WHERE id::text = :template_id
            LIMIT 1
            """,
            {"template_id": template_id},
        )
        if row is not None:
            _assert_session_family_scope(session, str(row["family_id"]))
        return {"status": "updated", "template_id": template_id}

    _assert_session_family_scope(session, payload.family_id)

    _execute(
        """
        UPDATE kids_templates
        SET name = :name,
            items_json = CAST(:items_json AS jsonb),
            is_default = :is_default,
            is_active = :is_active,
            updated_at = :updated_at
        WHERE id::text = :template_id
        """,
        {
            "template_id": template_id,
            "name": payload.name,
            "items_json": json.dumps(payload.items),
            "is_default": payload.is_default,
            "is_active": payload.is_active,
            "updated_at": datetime.utcnow(),
        },
    )
    return {"status": "updated", "template_id": template_id}


@app.get("/api/nudges/prefs")
def nudge_prefs(member_id: str, session: dict[str, str] = Depends(require_parent_auth)) -> dict[str, object]:
    member_family_id = _resolve_member_family_id(member_id)
    if member_family_id is None:
        raise HTTPException(status_code=404, detail="Member not found")
    _assert_session_family_scope(session, member_family_id)

    row = _query_one(
        """
        SELECT is_enabled, adult_opt_in
        FROM nudge_preferences
        WHERE member_id::text = :member_id
        ORDER BY id
        LIMIT 1
        """,
        {"member_id": member_id},
    )
    if row is None:
        return {"member_id": member_id, "is_enabled": True, "adult_opt_in": False}
    return {"member_id": member_id, "is_enabled": bool(row["is_enabled"]), "adult_opt_in": bool(row["adult_opt_in"])}


@app.put("/api/nudges/prefs")
def nudge_prefs_update(payload: NudgePrefUpdateRequest, session: dict[str, str] = Depends(require_parent_auth)) -> dict[str, object]:
    member_family_id = _resolve_member_family_id(payload.member_id)
    if member_family_id is None:
        raise HTTPException(status_code=404, detail="Member not found")
    _assert_session_family_scope(session, member_family_id)

    row = _query_one(
        """
        SELECT id::text AS id
        FROM nudge_preferences
        WHERE member_id::text = :member_id
        ORDER BY id
        LIMIT 1
        """,
        {"member_id": payload.member_id},
    )

    if row is None:
        _execute(
            """
            INSERT INTO nudge_preferences (
                id,
                member_id,
                is_enabled,
                style,
                send_time_local,
                quiet_hours_start,
                quiet_hours_end,
                adult_opt_in,
                adult_level
            )
            VALUES (
                CAST(:id AS uuid),
                CAST(:member_id AS uuid),
                :is_enabled,
                'WARM',
                '09:00:00',
                '23:00:00',
                '07:00:00',
                :adult_opt_in,
                NULL
            )
            """,
            {
                "id": str(uuid4()),
                "member_id": payload.member_id,
                "is_enabled": payload.is_enabled,
                "adult_opt_in": payload.adult_opt_in,
            },
        )
    else:
        _execute(
            """
            UPDATE nudge_preferences
            SET is_enabled = :is_enabled,
                adult_opt_in = :adult_opt_in
            WHERE id::text = :id
            """,
            {
                "id": row["id"],
                "is_enabled": payload.is_enabled,
                "adult_opt_in": payload.adult_opt_in,
            },
        )

    return {
        "member_id": payload.member_id,
        "is_enabled": payload.is_enabled,
        "adult_opt_in": payload.adult_opt_in,
    }


@app.post("/api/telegram/link-group")
def link_group(payload: LinkRequest) -> dict[str, str]:
    _execute(
        """
        INSERT INTO channels (id, family_id, type, telegram_chat_id, member_id, is_active, created_at)
        VALUES (
            CAST(:id AS uuid),
            CAST(:family_id AS uuid),
            'FAMILY_GROUP',
            :telegram_chat_id,
            NULL,
            true,
            NOW()
        )
        ON CONFLICT (telegram_chat_id)
        DO UPDATE SET
            family_id = EXCLUDED.family_id,
            type = EXCLUDED.type,
            member_id = NULL,
            is_active = true
        """,
        {
            "id": str(uuid4()),
            "family_id": payload.family_id,
            "telegram_chat_id": payload.telegram_chat_id,
        },
    )
    _log_sync_event(
        payload.family_id,
        "PANEL_TO_TELEGRAM",
        "LINK_GROUP",
        {"telegram_chat_id": payload.telegram_chat_id},
    )
    return {"status": "linked"}


@app.post("/api/telegram/link-private")
def link_private(payload: LinkRequest) -> dict[str, str]:
    if not payload.member_id:
        raise HTTPException(status_code=400, detail="member_id required")

    _execute(
        """
        INSERT INTO channels (id, family_id, type, telegram_chat_id, member_id, is_active, created_at)
        VALUES (
            CAST(:id AS uuid),
            CAST(:family_id AS uuid),
            'PARENT_PRIVATE',
            :telegram_chat_id,
            CAST(:member_id AS uuid),
            true,
            NOW()
        )
        ON CONFLICT (telegram_chat_id)
        DO UPDATE SET
            family_id = EXCLUDED.family_id,
            type = EXCLUDED.type,
            member_id = EXCLUDED.member_id,
            is_active = true
        """,
        {
            "id": str(uuid4()),
            "family_id": payload.family_id,
            "telegram_chat_id": payload.telegram_chat_id,
            "member_id": payload.member_id,
        },
    )
    _log_sync_event(
        payload.family_id,
        "PANEL_TO_TELEGRAM",
        "LINK_PRIVATE",
        {"telegram_chat_id": payload.telegram_chat_id, "member_id": payload.member_id},
    )
    return {"status": "linked"}


@app.get("/api/telegram/channels")
def list_channels(family_id: str) -> dict[str, list[dict[str, object]]]:
    rows = _query_all(
        """
        SELECT telegram_chat_id, type, member_id::text AS member_id
        FROM channels
        WHERE family_id::text = :family_id
        ORDER BY created_at ASC
        """,
        {"family_id": family_id},
    )
    return {"channels": rows}


@app.get("/api/plans/today")
def plans_today(family_id: str) -> dict[str, str]:
    today = date.today().isoformat()
    _upsert_draft_plan(family_id, today)
    row = _query_one(
        """
        SELECT status, summary_text
        FROM daily_plans
        WHERE family_id::text = :family_id
          AND date = CURRENT_DATE
        LIMIT 1
        """,
        {"family_id": family_id},
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Plan not found")
    return {"status": str(row["status"]), "summary": str(row["summary_text"])}


@app.post("/api/plans/{plan_date}/draft")
def draft_plan(plan_date: str, family_id: str) -> dict[str, str]:
    _upsert_draft_plan(family_id, plan_date)
    row = _query_one(
        """
        SELECT status, summary_text
        FROM daily_plans
        WHERE family_id::text = :family_id
          AND date = CAST(:plan_date AS date)
        LIMIT 1
        """,
        {"family_id": family_id, "plan_date": plan_date},
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Plan not found")
    return {"status": str(row["status"]), "summary": str(row["summary_text"])}


@app.post("/api/plans/{plan_date}/approve")
def approve_plan(plan_date: str, payload: TaskActionRequest) -> dict[str, str]:
    _execute(
        """
        UPDATE daily_plans
        SET status = 'APPROVED',
            approved_at = NOW()
        WHERE family_id::text = :family_id
          AND date = CAST(:plan_date AS date)
        """,
        {"family_id": payload.family_id, "plan_date": plan_date},
    )
    row = _query_one(
        """
        SELECT status
        FROM daily_plans
        WHERE family_id::text = :family_id
          AND date = CAST(:plan_date AS date)
        LIMIT 1
        """,
        {"family_id": payload.family_id, "plan_date": plan_date},
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Plan not found")
    return {"status": str(row["status"])}


@app.post("/api/plans/{plan_date}/edit")
def edit_plan(plan_date: str, payload: PlanEditRequest) -> dict[str, str]:
    _execute(
        """
        UPDATE daily_plans
        SET summary_text = :summary_text
        WHERE family_id::text = :family_id
          AND date = CAST(:plan_date AS date)
        """,
        {
            "family_id": payload.family_id,
            "plan_date": plan_date,
            "summary_text": payload.summary_text,
        },
    )
    row = _query_one(
        """
        SELECT summary_text
        FROM daily_plans
        WHERE family_id::text = :family_id
          AND date = CAST(:plan_date AS date)
        LIMIT 1
        """,
        {"family_id": payload.family_id, "plan_date": plan_date},
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Plan not found")
    return {"status": "edited", "summary": str(row["summary_text"])}


@app.get("/api/tasks")
def get_tasks(family_id: str, date_query: str) -> dict[str, list[dict[str, object]]]:
    rows = _query_all(
        """
        SELECT id::text AS id, title, status, assigned_to_member_id::text AS assigned_to_member_id
        FROM tasks
        WHERE family_id::text = :family_id
          AND date = CAST(:date_query AS date)
        ORDER BY created_at ASC
        """,
        {"family_id": family_id, "date_query": date_query},
    )
    return {
        "tasks": [
            {
                "id": str(row["id"]),
                "title": str(row["title"]),
                "status": str(row["status"]),
                "assigned_to_member_id": row["assigned_to_member_id"],
            }
            for row in rows
        ]
    }


@app.post("/api/tasks")
def create_task(payload: TaskCreateRequest) -> dict[str, object]:
    task_id = str(uuid4())
    normalized_source = _normalize_task_source(payload.source)
    _execute(
        """
        INSERT INTO tasks (
            id,
            family_id,
            date,
            title,
            category,
            assigned_to_member_id,
            status,
            source,
            created_at,
            completed_at
        )
        VALUES (
            CAST(:id AS uuid),
            CAST(:family_id AS uuid),
            CAST(:date_query AS date),
            :title,
            :category,
            CAST(:assigned_to_member_id AS uuid),
            'TODO',
            :source,
            NOW(),
            NULL
        )
        """,
            {
                "id": task_id,
                "family_id": payload.family_id,
                "date_query": payload.date_query,
                "title": payload.title,
                "category": payload.category,
                "assigned_to_member_id": payload.assigned_to_member_id,
                "source": normalized_source,
            },
        )
    _log_sync_event(
        payload.family_id,
        "PANEL_TO_TELEGRAM",
        "TASK_CREATED",
        {
            "task_id": task_id,
            "title": payload.title,
            "assigned_to_member_id": payload.assigned_to_member_id,
        },
    )
    return {
        "id": task_id,
        "family_id": payload.family_id,
        "title": payload.title,
        "assigned_to_member_id": payload.assigned_to_member_id,
        "status": "TODO",
    }


@app.post("/api/tasks/assign/worker")
def assign_open_tasks_worker(
    family_id: str,
    date_query: str,
    session: dict[str, str] = Depends(require_parent_auth),
) -> dict[str, int]:
    _assert_session_family_scope(session, family_id)
    result = _assign_open_tasks_worker(family_id, date_query)
    _log_sync_event(
        family_id,
        "PANEL_TO_TELEGRAM",
        "TASK_ASSIGNMENT_WORKER_RUN",
        {"date_query": date_query, **result},
    )
    return result


@app.get("/api/tasks/suggestions")
def task_suggestions(
    family_id: str,
    date_query: str,
    session: dict[str, str] = Depends(require_parent_auth),
) -> dict[str, list[dict[str, object]]]:
    _assert_session_family_scope(session, family_id)
    suggestions = _generate_task_suggestions(family_id, date_query)
    return {"suggestions": suggestions}


@app.post("/api/tasks/suggestions/apply")
def task_suggestions_apply(
    payload: TaskSuggestionApplyRequest,
    session: dict[str, str] = Depends(require_parent_auth),
) -> dict[str, object]:
    _assert_session_family_scope(session, payload.family_id)
    suggestions_raw = payload.suggestions
    suggestions = [s.model_dump() for s in suggestions_raw] if suggestions_raw else _generate_task_suggestions(payload.family_id, payload.date_query)

    created = 0
    for suggestion in suggestions:
        _execute(
            """
            INSERT INTO tasks (
                id,
                family_id,
                date,
                title,
                category,
                assigned_to_member_id,
                status,
                source,
                created_at,
                completed_at
            )
            VALUES (
                CAST(:id AS uuid),
                CAST(:family_id AS uuid),
                CAST(:date_query AS date),
                :title,
                'CHORES',
                CAST(:assigned_to_member_id AS uuid),
                'TODO',
                'ORCHESTRATOR',
                NOW(),
                NULL
            )
            """,
            {
                "id": str(uuid4()),
                "family_id": payload.family_id,
                "date_query": payload.date_query,
                "title": str(suggestion["title"]),
                "assigned_to_member_id": str(suggestion["assigned_to_member_id"]),
            },
        )
        created += 1

    _log_sync_event(
        payload.family_id,
        "PANEL_TO_TELEGRAM",
        "TASK_SUGGESTIONS_APPLIED",
        {"date_query": payload.date_query, "created": created},
    )

    return {"status": "applied", "created": created, "suggestions": suggestions}


@app.post("/api/tasks/{task_id}/done")
def task_done(task_id: str, payload: TaskActionRequest) -> dict[str, str]:
    _execute(
        """
        UPDATE tasks
        SET status = 'DONE',
            completed_at = NOW()
        WHERE id::text = :task_id
          AND family_id::text = :family_id
        """,
        {"task_id": task_id, "family_id": payload.family_id},
    )
    row = _query_one(
        """
        SELECT status
        FROM tasks
        WHERE id::text = :task_id
          AND family_id::text = :family_id
        LIMIT 1
        """,
        {"task_id": task_id, "family_id": payload.family_id},
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Task not found")
    _log_sync_event(payload.family_id, "PANEL_TO_TELEGRAM", "TASK_DONE", {"task_id": task_id})
    return {"status": str(row["status"])}


@app.post("/api/tasks/{task_id}/undo")
def task_undo(task_id: str, payload: TaskActionRequest) -> dict[str, str]:
    _execute(
        """
        UPDATE tasks
        SET status = 'TODO',
            completed_at = NULL
        WHERE id::text = :task_id
          AND family_id::text = :family_id
        """,
        {"task_id": task_id, "family_id": payload.family_id},
    )
    row = _query_one(
        """
        SELECT status
        FROM tasks
        WHERE id::text = :task_id
          AND family_id::text = :family_id
        LIMIT 1
        """,
        {"task_id": task_id, "family_id": payload.family_id},
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Task not found")
    _log_sync_event(payload.family_id, "PANEL_TO_TELEGRAM", "TASK_UNDO", {"task_id": task_id})
    return {"status": str(row["status"])}


@app.get("/api/kids/today")
def kids_today(_token: str = Depends(require_kids_token)) -> dict[str, list[str]]:
    row = _query_one(
        """
        SELECT items_json
        FROM kids_templates
        WHERE is_default = true
          AND is_active = true
        ORDER BY updated_at DESC
        LIMIT 1
        """,
        {},
    )
    raw_items = None if row is None else row.get("items_json")
    if not isinstance(raw_items, list):
        return {"items": ["Dis fircala", "Cantani hazirla", "10 dk kitap oku"]}
    items = [str(item) for item in raw_items]
    return {"items": items}


@app.post("/api/kids/today/items/{item_id}/done")
def kids_done(item_id: str, payload: KidsDoneRequest, _token: str = Depends(require_kids_token)) -> dict[str, object]:
    member_id = payload.member_id
    if not member_id:
        return {"status": "done", "item_id": item_id}

    points = 10 if payload.points is None else max(1, payload.points)
    item_title = payload.item_title or f"Item {item_id}"
    today_str = date.today().isoformat()
    gamify = _update_kids_gamification(
        family_id=payload.family_id,
        member_id=member_id,
        item_key=item_id,
        item_title=item_title,
        points=points,
        today_str=today_str,
    )

    _log_sync_event(
        payload.family_id,
        "PANEL_TO_TELEGRAM",
        "KIDS_ITEM_DONE",
        {
            "member_id": member_id,
            "item_id": item_id,
            "item_title": item_title,
            "points_gain": gamify["points_gain"],
            "current_streak": gamify["current_streak"],
        },
    )

    return {
        "status": "done",
        "item_id": item_id,
        "member_id": member_id,
        "points_gain": gamify["points_gain"],
        "total_points": gamify["total_points"],
        "current_streak": gamify["current_streak"],
        "best_streak": gamify["best_streak"],
        "completed_day": gamify["completed_day"],
    }


@app.get("/api/kids/gamification/summary")
def kids_gamification_summary(
    family_id: str,
    member_id: str,
    session: dict[str, str] = Depends(require_parent_auth),
) -> dict[str, object]:
    _assert_session_family_scope(session, family_id)
    member_family = _resolve_member_family_id(member_id)
    if member_family != family_id:
        raise HTTPException(status_code=404, detail="Member not found")

    streak_row = _query_one(
        """
        SELECT current_streak, best_streak, total_points, last_completed_date::text AS last_completed_date
        FROM kids_streaks
        WHERE member_id::text = :member_id
        LIMIT 1
        """,
        {"member_id": member_id},
    )
    badges = _query_all(
        """
        SELECT badge_key, awarded_at
        FROM kids_badges
        WHERE member_id::text = :member_id
        ORDER BY awarded_at DESC
        """,
        {"member_id": member_id},
    )
    rewards = _query_all(
        """
        SELECT id::text AS id, reward_key, status, created_at, redeemed_at
        FROM parent_rewards
        WHERE family_id::text = :family_id
          AND member_id::text = :member_id
        ORDER BY created_at DESC
        """,
        {"family_id": family_id, "member_id": member_id},
    )
    return {
        "member_id": member_id,
        "current_streak": 0 if streak_row is None else int(streak_row["current_streak"]),
        "best_streak": 0 if streak_row is None else int(streak_row["best_streak"]),
        "total_points": 0 if streak_row is None else int(streak_row["total_points"]),
        "last_completed_date": None if streak_row is None else streak_row["last_completed_date"],
        "badges": badges,
        "rewards": rewards,
    }


@app.post("/api/parent/rewards/{reward_id}/redeem")
def redeem_parent_reward(
    reward_id: str,
    family_id: str,
    session: dict[str, str] = Depends(require_parent_auth),
) -> dict[str, str]:
    _assert_session_family_scope(session, family_id)
    _execute(
        """
        UPDATE parent_rewards
        SET status = 'REDEEMED',
            redeemed_at = NOW()
        WHERE id::text = :reward_id
          AND family_id::text = :family_id
          AND status = 'PENDING'
        """,
        {"reward_id": reward_id, "family_id": family_id},
    )
    row = _query_one(
        """
        SELECT status
        FROM parent_rewards
        WHERE id::text = :reward_id
          AND family_id::text = :family_id
        LIMIT 1
        """,
        {"reward_id": reward_id, "family_id": family_id},
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Reward not found")
    _log_sync_event(family_id, "PANEL_TO_TELEGRAM", "PARENT_REWARD_REDEEMED", {"reward_id": reward_id})
    return {"status": str(row["status"])}


@app.post("/api/nudges/generate")
def nudge_generate(payload: NudgeGenerateRequest) -> dict[str, str]:
    sensitivity = payload.sensitivity.lower()
    if sensitivity not in {"safe", "romantic", "adult"}:
        raise HTTPException(status_code=400, detail="Invalid sensitivity")

    channel_row = _query_one(
        """
        SELECT type
        FROM channels
        WHERE family_id::text = :family_id
          AND is_active = true
          AND (member_id::text = :member_id OR member_id IS NULL)
        ORDER BY CASE WHEN type = 'PARENT_PRIVATE' THEN 0 ELSE 1 END, created_at DESC
        LIMIT 1
        """,
        {"family_id": payload.family_id, "member_id": payload.member_id},
    )
    enforce_private_for_sensitive = _is_rule_enabled(payload.family_id, "SENSITIVE_ONLY_PRIVATE_CHANNEL", default=True)
    if enforce_private_for_sensitive and channel_row is not None and str(channel_row["type"]) != "PARENT_PRIVATE" and sensitivity != "safe":
        raise HTTPException(status_code=400, detail="Sensitive content can only be sent to private channels")

    block_child_adult = _is_rule_enabled(payload.family_id, "CHILD_ADULT_CONTENT_BLOCK", default=True)
    if block_child_adult and sensitivity == "adult":
        member_row = _query_one(
            """
            SELECT role
            FROM members
            WHERE id::text = :member_id
              AND family_id::text = :family_id
            LIMIT 1
            """,
            {"member_id": payload.member_id, "family_id": payload.family_id},
        )
        if member_row is not None and str(member_row["role"]) == "CHILD":
            raise HTTPException(status_code=400, detail="Adult content cannot be generated for child members")

    require_adult_opt_in = _is_rule_enabled(payload.family_id, "ADULT_CONTENT_REQUIRES_OPT_IN", default=True)
    if sensitivity == "adult" and require_adult_opt_in:
        pref = _query_one(
            """
            SELECT adult_opt_in
            FROM nudge_preferences
            WHERE member_id::text = :member_id
            ORDER BY id
            LIMIT 1
            """,
            {"member_id": payload.member_id},
        )
        if pref is None or not bool(pref["adult_opt_in"]):
            raise HTTPException(status_code=400, detail="Adult opt-in is required")
    _log_sync_event(
        payload.family_id,
        "PANEL_TO_TELEGRAM",
        "NUDGE_GENERATED",
        {"member_id": payload.member_id, "sensitivity": sensitivity},
    )
    return {"status": "generated"}


@app.post("/api/calendar/snapshots/upload")
def snapshot_upload(payload: SnapshotUploadRequest) -> dict[str, object]:
    channel = _query_one(
        """
        SELECT type, member_id::text AS member_id
        FROM channels
        WHERE telegram_chat_id = :telegram_chat_id
          AND family_id::text = :family_id
          AND is_active = true
        LIMIT 1
        """,
        {"telegram_chat_id": payload.telegram_chat_id, "family_id": payload.family_id},
    )
    if channel is None or str(channel["type"]) != "PARENT_PRIVATE" or str(channel["member_id"]) != payload.member_id:
        raise HTTPException(status_code=400, detail="Snapshots are only accepted from linked parent private channels")

    snapshot_id = str(uuid4())
    _execute(
        """
        INSERT INTO calendar_snapshots (
            id,
            family_id,
            member_id,
            date,
            source,
            image_storage_key,
            extracted_busy_intervals_json,
            confidence,
            status,
            created_at,
            confirmed_at
        )
        VALUES (
            CAST(:id AS uuid),
            CAST(:family_id AS uuid),
            CAST(:member_id AS uuid),
            CAST(:date_hint AS date),
            'SCREENSHOT',
            :image_storage_key,
            CAST(:intervals_json AS jsonb),
            :confidence,
            'EXTRACTED',
            NOW(),
            NULL
        )
        """,
        {
            "id": snapshot_id,
            "family_id": payload.family_id,
            "member_id": payload.member_id,
            "date_hint": payload.date_hint.isoformat(),
            "image_storage_key": f"snapshot/{snapshot_id}",
            "intervals_json": json.dumps(payload.intervals),
            "confidence": 0.8,
        },
    )

    return {
        "snapshot_id": snapshot_id,
        "extracted_intervals": payload.intervals,
        "confidence": 0.8,
    }


@app.post("/api/calendar/snapshots/{snapshot_id}/confirm")
def snapshot_confirm(snapshot_id: str, payload: SnapshotConfirmRequest) -> dict[str, str]:
    action = payload.action.upper()
    if action == "CONFIRM":
        intervals = payload.override_intervals
        if intervals is not None:
            _execute(
                """
                UPDATE calendar_snapshots
                SET extracted_busy_intervals_json = CAST(:intervals_json AS jsonb),
                    status = 'CONFIRMED',
                    confirmed_at = NOW()
                WHERE id::text = :snapshot_id
                """,
                {"snapshot_id": snapshot_id, "intervals_json": json.dumps(intervals)},
            )
        else:
            _execute(
                """
                UPDATE calendar_snapshots
                SET status = 'CONFIRMED',
                    confirmed_at = NOW()
                WHERE id::text = :snapshot_id
                """,
                {"snapshot_id": snapshot_id},
            )
    elif action == "REJECT":
        _execute(
            """
            UPDATE calendar_snapshots
            SET status = 'REJECTED'
            WHERE id::text = :snapshot_id
            """,
            {"snapshot_id": snapshot_id},
        )
    else:
        raise HTTPException(status_code=400, detail="Invalid action")

    row = _query_one(
        """
        SELECT id::text AS id, status
        FROM calendar_snapshots
        WHERE id::text = :snapshot_id
        LIMIT 1
        """,
        {"snapshot_id": snapshot_id},
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Snapshot not found")
    return {"snapshot_id": str(row["id"]), "status": str(row["status"])}


@app.get("/api/calendar/today")
def calendar_today(member_id: str, session: dict[str, str] = Depends(require_parent_auth)) -> dict[str, object]:
    member_family_id = _resolve_member_family_id(member_id)
    if member_family_id is None:
        raise HTTPException(status_code=404, detail="Member not found")
    _assert_session_family_scope(session, member_family_id)

    row = _query_one(
        """
        SELECT extracted_busy_intervals_json
        FROM calendar_snapshots
        WHERE member_id::text = :member_id
          AND date = CURRENT_DATE
          AND status = 'CONFIRMED'
        ORDER BY confirmed_at DESC NULLS LAST, created_at DESC
        LIMIT 1
        """,
        {"member_id": member_id},
    )
    if row is None or not isinstance(row.get("extracted_busy_intervals_json"), list):
        return {"member_id": member_id, "intervals": []}
    return {"member_id": member_id, "intervals": row["extracted_busy_intervals_json"]}
