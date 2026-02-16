from __future__ import annotations

from sqlalchemy import BIGINT, JSON, UUID, Boolean, Date, DateTime, Enum, Float, ForeignKey, Integer, String, Text, Time, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


class Family(Base):
    __tablename__ = "families"
    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    timezone: Mapped[str] = mapped_column(Text, nullable=False, default="Europe/Istanbul")
    created_at: Mapped[str] = mapped_column(DateTime(timezone=False), nullable=False)


class FamilyAuthPin(Base):
    __tablename__ = "family_auth_pins"
    __table_args__ = (UniqueConstraint("family_id", name="uq_family_auth_pin_family"),)
    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True)
    family_id: Mapped[str] = mapped_column(ForeignKey("families.id"), nullable=False)
    pin: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[str] = mapped_column(DateTime(timezone=False), nullable=False)
    updated_at: Mapped[str] = mapped_column(DateTime(timezone=False), nullable=False)


class ParentSession(Base):
    __tablename__ = "parent_sessions"
    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True)
    family_id: Mapped[str] = mapped_column(ForeignKey("families.id"), nullable=False)
    token: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    expires_at: Mapped[str] = mapped_column(DateTime(timezone=False), nullable=False)
    created_at: Mapped[str] = mapped_column(DateTime(timezone=False), nullable=False)


class Member(Base):
    __tablename__ = "members"
    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True)
    family_id: Mapped[str] = mapped_column(ForeignKey("families.id"), nullable=False)
    role: Mapped[str] = mapped_column(Enum("PARENT_ADMIN", "PARENT", "CHILD", name="member_role"), nullable=False)
    display_name: Mapped[str] = mapped_column(Text, nullable=False)
    birth_date: Mapped[str | None] = mapped_column(Date, nullable=True)
    birth_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[str] = mapped_column(DateTime(timezone=False), nullable=False)


class FamilySetting(Base):
    __tablename__ = "family_settings"
    __table_args__ = (UniqueConstraint("family_id", name="uq_family_settings_family"),)
    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True)
    family_id: Mapped[str] = mapped_column(ForeignKey("families.id"), nullable=False)
    language: Mapped[str] = mapped_column(String(32), nullable=False, default="tr")
    week_starts_on: Mapped[str] = mapped_column(String(16), nullable=False, default="MONDAY")
    quiet_hours_start: Mapped[str] = mapped_column(Time, nullable=False)
    quiet_hours_end: Mapped[str] = mapped_column(Time, nullable=False)
    created_at: Mapped[str] = mapped_column(DateTime(timezone=False), nullable=False)
    updated_at: Mapped[str] = mapped_column(DateTime(timezone=False), nullable=False)


class FamilyRule(Base):
    __tablename__ = "family_rules"
    __table_args__ = (UniqueConstraint("family_id", "rule_key", name="uq_family_rule_key"),)
    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True)
    family_id: Mapped[str] = mapped_column(ForeignKey("families.id"), nullable=False)
    rule_key: Mapped[str] = mapped_column(String(128), nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    config_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[str] = mapped_column(DateTime(timezone=False), nullable=False)
    updated_at: Mapped[str] = mapped_column(DateTime(timezone=False), nullable=False)


class KidsTemplate(Base):
    __tablename__ = "kids_templates"
    __table_args__ = (UniqueConstraint("family_id", "name", name="uq_kids_template_name"),)
    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True)
    family_id: Mapped[str] = mapped_column(ForeignKey("families.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    items_json: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[str] = mapped_column(DateTime(timezone=False), nullable=False)
    updated_at: Mapped[str] = mapped_column(DateTime(timezone=False), nullable=False)


class TelegramIdentity(Base):
    __tablename__ = "telegram_identities"
    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True)
    member_id: Mapped[str | None] = mapped_column(ForeignKey("members.id"), nullable=True)
    telegram_user_id: Mapped[int] = mapped_column(BIGINT, unique=True, nullable=False)
    username: Mapped[str | None] = mapped_column(Text, nullable=True)
    linked_at: Mapped[str] = mapped_column(DateTime(timezone=False), nullable=False)


class Channel(Base):
    __tablename__ = "channels"
    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True)
    family_id: Mapped[str] = mapped_column(ForeignKey("families.id"), nullable=False)
    type: Mapped[str] = mapped_column(Enum("FAMILY_GROUP", "PARENT_PRIVATE", name="channel_type"), nullable=False)
    telegram_chat_id: Mapped[int] = mapped_column(BIGINT, unique=True, nullable=False)
    member_id: Mapped[str | None] = mapped_column(ForeignKey("members.id"), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[str] = mapped_column(DateTime(timezone=False), nullable=False)


class DailyPlan(Base):
    __tablename__ = "daily_plans"
    __table_args__ = (UniqueConstraint("family_id", "date", name="uq_family_date_plan"),)
    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True)
    family_id: Mapped[str] = mapped_column(ForeignKey("families.id"), nullable=False)
    date: Mapped[str] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(Enum("DRAFT", "APPROVED", name="daily_plan_status"), nullable=False)
    summary_text: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[str] = mapped_column(DateTime(timezone=False), nullable=False)
    approved_at: Mapped[str | None] = mapped_column(DateTime(timezone=False), nullable=True)


class Task(Base):
    __tablename__ = "tasks"
    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True)
    family_id: Mapped[str] = mapped_column(ForeignKey("families.id"), nullable=False)
    date: Mapped[str] = mapped_column(Date, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(Enum("CHORES", "KIDS", "MEAL", "ADMIN", "SCHOOL", name="task_category"), nullable=False)
    assigned_to_member_id: Mapped[str | None] = mapped_column(ForeignKey("members.id"), nullable=True)
    status: Mapped[str] = mapped_column(Enum("TODO", "DONE", "SKIPPED", name="task_status"), nullable=False, default="TODO")
    source: Mapped[str] = mapped_column(Enum("TEMPLATE", "MANUAL", "ORCHESTRATOR", name="task_source"), nullable=False)
    created_at: Mapped[str] = mapped_column(DateTime(timezone=False), nullable=False)
    completed_at: Mapped[str | None] = mapped_column(DateTime(timezone=False), nullable=True)


class NudgePreference(Base):
    __tablename__ = "nudge_preferences"
    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True)
    member_id: Mapped[str] = mapped_column(ForeignKey("members.id"), nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    style: Mapped[str] = mapped_column(Enum("ROMANTIC", "WARM", "PLAYFUL", "MINIMAL", name="nudge_style"), nullable=False, default="WARM")
    send_time_local: Mapped[str] = mapped_column(Time, nullable=False)
    quiet_hours_start: Mapped[str] = mapped_column(Time, nullable=False)
    quiet_hours_end: Mapped[str] = mapped_column(Time, nullable=False)
    adult_opt_in: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    adult_level: Mapped[str | None] = mapped_column(Enum("FLIRTY", "ROMANTIC", "BOLDER", name="adult_level"), nullable=True)


class CalendarSnapshot(Base):
    __tablename__ = "calendar_snapshots"
    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True)
    family_id: Mapped[str] = mapped_column(ForeignKey("families.id"), nullable=False)
    member_id: Mapped[str] = mapped_column(ForeignKey("members.id"), nullable=False)
    date: Mapped[str] = mapped_column(Date, nullable=False)
    source: Mapped[str] = mapped_column(Enum("SCREENSHOT", name="snapshot_source"), nullable=False)
    image_storage_key: Mapped[str] = mapped_column(Text, nullable=False)
    extracted_busy_intervals_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[str] = mapped_column(Enum("EXTRACTED", "CONFIRMED", "REJECTED", name="snapshot_status"), nullable=False)
    created_at: Mapped[str] = mapped_column(DateTime(timezone=False), nullable=False)
    confirmed_at: Mapped[str | None] = mapped_column(DateTime(timezone=False), nullable=True)


class ConversationState(Base):
    __tablename__ = "conversation_states"
    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True)
    family_id: Mapped[str] = mapped_column(ForeignKey("families.id"), nullable=False)
    channel_id: Mapped[str] = mapped_column(ForeignKey("channels.id"), nullable=False)
    state_key: Mapped[str] = mapped_column(String(128), nullable=False)
    state_payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    updated_at: Mapped[str] = mapped_column(DateTime(timezone=False), nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True)
    family_id: Mapped[str] = mapped_column(ForeignKey("families.id"), nullable=False)
    actor_member_id: Mapped[str | None] = mapped_column(ForeignKey("members.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(128), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(128), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(UUID(as_uuid=False), nullable=True)
    metadata_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[str] = mapped_column(DateTime(timezone=False), nullable=False)


class MemberDietProfile(Base):
    __tablename__ = "member_diet_profiles"
    __table_args__ = (UniqueConstraint("member_id", name="uq_member_diet_profile_member"),)
    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True)
    family_id: Mapped[str] = mapped_column(ForeignKey("families.id"), nullable=False)
    member_id: Mapped[str] = mapped_column(ForeignKey("members.id"), nullable=False)
    diet_type: Mapped[str] = mapped_column(String(32), nullable=False, default="NONE")
    allergens_json: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    restrictions_json: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    macro_targets_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[str] = mapped_column(DateTime(timezone=False), nullable=False)
    updated_at: Mapped[str] = mapped_column(DateTime(timezone=False), nullable=False)


class DinnerPlan(Base):
    __tablename__ = "dinner_plans"
    __table_args__ = (UniqueConstraint("family_id", "plan_date", "attempt_no", name="uq_dinner_plan_family_date_attempt"),)
    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True)
    family_id: Mapped[str] = mapped_column(ForeignKey("families.id"), nullable=False)
    plan_date: Mapped[str] = mapped_column(Date, nullable=False)
    attempt_no: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    chosen_meal_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_reasoning_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    response_deadline_at: Mapped[str] = mapped_column(DateTime(timezone=False), nullable=False)
    cutoff_at: Mapped[str] = mapped_column(DateTime(timezone=False), nullable=False)
    decision_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    finalized_at: Mapped[str | None] = mapped_column(DateTime(timezone=False), nullable=True)
    created_at: Mapped[str] = mapped_column(DateTime(timezone=False), nullable=False)
    updated_at: Mapped[str] = mapped_column(DateTime(timezone=False), nullable=False)


class DinnerPlanCandidate(Base):
    __tablename__ = "dinner_plan_candidates"
    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True)
    dinner_plan_id: Mapped[str] = mapped_column(ForeignKey("dinner_plans.id"), nullable=False)
    meal_name: Mapped[str] = mapped_column(Text, nullable=False)
    ingredients_json: Mapped[list[dict]] = mapped_column(JSON, nullable=False)
    nutrition_meta_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    similarity_score: Mapped[float] = mapped_column(Float, nullable=False)
    is_selected: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[str] = mapped_column(DateTime(timezone=False), nullable=False)


class DinnerApprovalVote(Base):
    __tablename__ = "dinner_approval_votes"
    __table_args__ = (UniqueConstraint("dinner_plan_id", "member_id", name="uq_dinner_approval_vote_plan_member"),)
    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True)
    dinner_plan_id: Mapped[str] = mapped_column(ForeignKey("dinner_plans.id"), nullable=False)
    family_id: Mapped[str] = mapped_column(ForeignKey("families.id"), nullable=False)
    member_id: Mapped[str] = mapped_column(ForeignKey("members.id"), nullable=False)
    vote: Mapped[str] = mapped_column(String(16), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    voted_at: Mapped[str] = mapped_column(DateTime(timezone=False), nullable=False)


class DinnerHistory(Base):
    __tablename__ = "dinner_history"
    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True)
    family_id: Mapped[str] = mapped_column(ForeignKey("families.id"), nullable=False)
    source_plan_id: Mapped[str | None] = mapped_column(ForeignKey("dinner_plans.id"), nullable=True)
    served_date: Mapped[str] = mapped_column(Date, nullable=False)
    meal_name: Mapped[str] = mapped_column(Text, nullable=False)
    ingredients_json: Mapped[list[dict]] = mapped_column(JSON, nullable=False)
    diet_fit_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[str] = mapped_column(DateTime(timezone=False), nullable=False)


class ShoppingList(Base):
    __tablename__ = "shopping_lists"
    __table_args__ = (UniqueConstraint("dinner_plan_id", name="uq_shopping_list_plan"),)
    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True)
    family_id: Mapped[str] = mapped_column(ForeignKey("families.id"), nullable=False)
    dinner_plan_id: Mapped[str] = mapped_column(ForeignKey("dinner_plans.id"), nullable=False)
    items_json: Mapped[list[dict]] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    sent_to_telegram_at: Mapped[str | None] = mapped_column(DateTime(timezone=False), nullable=True)
    created_at: Mapped[str] = mapped_column(DateTime(timezone=False), nullable=False)
    updated_at: Mapped[str] = mapped_column(DateTime(timezone=False), nullable=False)
