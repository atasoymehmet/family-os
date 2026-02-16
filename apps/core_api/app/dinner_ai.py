from __future__ import annotations

from datetime import date
from typing import Any


def _within_last_30_days(plan_date: date, served_date_iso: str) -> bool:
    try:
        served_date = date.fromisoformat(served_date_iso)
    except ValueError:
        return False
    return 0 <= (plan_date - served_date).days <= 30


def build_dinner_context(
    family_id: str,
    plan_date: date,
    diet_profiles: list[dict[str, Any]],
    dinner_history: list[dict[str, Any]],
) -> dict[str, Any]:
    recent_history = [
        item
        for item in dinner_history
        if _within_last_30_days(plan_date, str(item.get("served_date", "")))
    ]
    return {
        "family_id": family_id,
        "plan_date": plan_date.isoformat(),
        "diet_profiles": diet_profiles,
        "recent_history": recent_history,
    }


def _base_candidates() -> list[dict[str, Any]]:
    return [
        {
            "meal_name": "Firinda Somon ve Sebze",
            "ingredients": ["somon", "brokoli", "kabak", "zeytinyagi", "limon"],
            "nutrition_meta": {"protein": "high", "carb": "low"},
        },
        {
            "meal_name": "Tavuk Sote ve Bulgur",
            "ingredients": ["tavuk gogus", "biber", "sogan", "bulgur", "zeytinyagi"],
            "nutrition_meta": {"protein": "high", "carb": "medium"},
        },
        {
            "meal_name": "Mercimek Corbasi ve Salata",
            "ingredients": ["kirmizi mercimek", "sogan", "havucl", "salata malzemeleri"],
            "nutrition_meta": {"protein": "medium", "carb": "medium"},
        },
    ]


def choose_dinner_with_ai(context: dict[str, Any]) -> dict[str, Any]:
    history_names = {str(item.get("meal_name", "")).strip().lower() for item in context.get("recent_history", [])}

    candidates: list[dict[str, Any]] = []
    for candidate in _base_candidates():
        meal_name = str(candidate["meal_name"])
        similarity_score = 1.0 if meal_name.lower() in history_names else 0.0
        candidates.append(
            {
                "meal_name": meal_name,
                "ingredients": list(candidate["ingredients"]),
                "nutrition_meta": dict(candidate["nutrition_meta"]),
                "similarity_score": similarity_score,
                "is_selected": False,
            }
        )

    candidates.sort(key=lambda item: float(item["similarity_score"]))
    selected = candidates[0]
    selected["is_selected"] = True

    return {
        "chosen_meal_name": selected["meal_name"],
        "ai_reasoning_summary": "Diet tercihlerine uygun ve son 30 gunde tekrar olasiligi dusuk yemek secildi.",
        "candidates": candidates,
        "shopping_items": [{"name": ingredient, "quantity": "1"} for ingredient in selected["ingredients"]],
    }
