from __future__ import annotations


def build_vote_callback_data(plan_id: str, member_id: str, vote: str) -> str:
    normalized_vote = vote.strip().upper()
    return f"DINNER_VOTE|{plan_id}|{member_id}|{normalized_vote}"


def parse_vote_callback_data(data: str) -> dict[str, str] | None:
    parts = data.split("|")
    if len(parts) != 4:
        return None
    if parts[0] != "DINNER_VOTE":
        return None
    plan_id, member_id, vote = parts[1], parts[2], parts[3].upper()
    if vote not in {"APPROVE", "REJECT"}:
        return None
    return {"plan_id": plan_id, "member_id": member_id, "vote": vote}
