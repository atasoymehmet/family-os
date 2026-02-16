from __future__ import annotations

import importlib.util
from datetime import date, timedelta
from pathlib import Path


DINNER_AI_PATH = Path(__file__).resolve().parents[1] / "apps" / "core_api" / "app" / "dinner_ai.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("dinner_ai", DINNER_AI_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("Could not load dinner_ai module")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_build_context_limits_history_to_30_days() -> None:
    module = _load_module()
    today = date(2026, 2, 17)
    history = [
        {"served_date": (today - timedelta(days=5)).isoformat(), "meal_name": "Menemen"},
        {"served_date": (today - timedelta(days=35)).isoformat(), "meal_name": "Kuru Fasulye"},
    ]
    context = module.build_dinner_context(
        family_id="f1",
        plan_date=today,
        diet_profiles=[{"member_id": "m1", "diet_type": "KETO"}],
        dinner_history=history,
    )
    recent_meals = [item["meal_name"] for item in context["recent_history"]]
    assert "Menemen" in recent_meals
    assert "Kuru Fasulye" not in recent_meals


def test_choose_dinner_returns_selected_candidate_and_shopping_items() -> None:
    module = _load_module()
    today = date(2026, 2, 17)
    context = module.build_dinner_context(
        family_id="f1",
        plan_date=today,
        diet_profiles=[{"member_id": "m1", "diet_type": "BODYBUILDING"}],
        dinner_history=[{"served_date": "2026-02-16", "meal_name": "Tavuklu Pilav"}],
    )
    result = module.choose_dinner_with_ai(context)
    assert result["chosen_meal_name"]
    assert isinstance(result["candidates"], list)
    assert any(candidate.get("is_selected") for candidate in result["candidates"])
    assert isinstance(result["shopping_items"], list)
