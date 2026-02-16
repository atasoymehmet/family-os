from __future__ import annotations

import importlib.util
from pathlib import Path


UTIL_PATH = Path(__file__).resolve().parents[1] / "apps" / "core_api" / "app" / "dinner_telegram.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("dinner_telegram", UTIL_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("Could not load dinner_telegram module")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_vote_callback_roundtrip() -> None:
    module = _load_module()
    data = module.build_vote_callback_data(plan_id="plan-1", member_id="p1", vote="APPROVE")
    parsed = module.parse_vote_callback_data(data)
    assert parsed["plan_id"] == "plan-1"
    assert parsed["member_id"] == "p1"
    assert parsed["vote"] == "APPROVE"


def test_vote_callback_invalid_prefix_returns_none() -> None:
    module = _load_module()
    assert module.parse_vote_callback_data("foo:bar") is None
