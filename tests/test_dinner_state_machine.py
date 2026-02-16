from __future__ import annotations

import importlib.util
from datetime import datetime
from pathlib import Path


STATE_MACHINE_PATH = Path(__file__).resolve().parents[1] / "apps" / "core_api" / "app" / "dinner_state_machine.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("dinner_state_machine", STATE_MACHINE_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("Could not load dinner_state_machine module")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_finalize_when_both_approve() -> None:
    module = _load_module()
    decision = module.evaluate_decision(
        votes=[{"member_id": "p1", "vote": "APPROVE"}, {"member_id": "p2", "vote": "APPROVE"}],
        response_deadline_at=datetime(2026, 2, 17, 9, 30),
        now=datetime(2026, 2, 17, 9, 10),
        cutoff_at=datetime(2026, 2, 17, 11, 0),
        attempt_no=1,
        max_attempts=3,
    )
    assert decision["status"] == "APPROVED_BOTH"


def test_single_response_after_deadline_finalizes() -> None:
    module = _load_module()
    decision = module.evaluate_decision(
        votes=[{"member_id": "p1", "vote": "APPROVE"}],
        response_deadline_at=datetime(2026, 2, 17, 9, 30),
        now=datetime(2026, 2, 17, 9, 31),
        cutoff_at=datetime(2026, 2, 17, 11, 0),
        attempt_no=1,
        max_attempts=3,
    )
    assert decision["status"] == "APPROVED_SINGLE_RESPONSE"


def test_both_silent_after_deadline_defaults_to_ai() -> None:
    module = _load_module()
    decision = module.evaluate_decision(
        votes=[],
        response_deadline_at=datetime(2026, 2, 17, 9, 30),
        now=datetime(2026, 2, 17, 9, 35),
        cutoff_at=datetime(2026, 2, 17, 11, 0),
        attempt_no=1,
        max_attempts=3,
    )
    assert decision["status"] == "APPROVED_AI_TIMEOUT"


def test_conflict_triggers_retry_until_max_attempts() -> None:
    module = _load_module()
    decision = module.evaluate_decision(
        votes=[{"member_id": "p1", "vote": "APPROVE"}, {"member_id": "p2", "vote": "REJECT"}],
        response_deadline_at=datetime(2026, 2, 17, 9, 30),
        now=datetime(2026, 2, 17, 9, 31),
        cutoff_at=datetime(2026, 2, 17, 11, 0),
        attempt_no=2,
        max_attempts=3,
    )
    assert decision["status"] == "RETRY"
    assert decision["next_attempt_no"] == 3


def test_conflict_at_max_attempt_defaults_to_ai() -> None:
    module = _load_module()
    decision = module.evaluate_decision(
        votes=[{"member_id": "p1", "vote": "REJECT"}, {"member_id": "p2", "vote": "APPROVE"}],
        response_deadline_at=datetime(2026, 2, 17, 9, 30),
        now=datetime(2026, 2, 17, 9, 45),
        cutoff_at=datetime(2026, 2, 17, 11, 0),
        attempt_no=3,
        max_attempts=3,
    )
    assert decision["status"] == "APPROVED_AI_MAX_ATTEMPTS"


def test_cutoff_forces_finalize() -> None:
    module = _load_module()
    decision = module.evaluate_decision(
        votes=[{"member_id": "p1", "vote": "REJECT"}],
        response_deadline_at=datetime(2026, 2, 17, 10, 50),
        now=datetime(2026, 2, 17, 11, 1),
        cutoff_at=datetime(2026, 2, 17, 11, 0),
        attempt_no=1,
        max_attempts=3,
    )
    assert decision["status"] == "APPROVED_CUTOFF"
