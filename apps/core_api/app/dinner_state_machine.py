from __future__ import annotations

from datetime import datetime
from typing import Any


def _has_vote(votes: list[dict[str, Any]], vote_type: str) -> bool:
    return any(str(item.get("vote", "")).upper() == vote_type for item in votes)


def evaluate_decision(
    votes: list[dict[str, Any]],
    response_deadline_at: datetime,
    now: datetime,
    cutoff_at: datetime,
    attempt_no: int,
    max_attempts: int,
) -> dict[str, Any]:
    normalized_votes = [
        {"member_id": str(item.get("member_id", "")), "vote": str(item.get("vote", "")).upper()}
        for item in votes
    ]

    if now >= cutoff_at:
        return {"status": "APPROVED_CUTOFF", "finalized": True}

    approve_count = sum(1 for item in normalized_votes if item["vote"] == "APPROVE")
    reject_count = sum(1 for item in normalized_votes if item["vote"] == "REJECT")

    if approve_count >= 2 and reject_count == 0:
        return {"status": "APPROVED_BOTH", "finalized": True}

    if now < response_deadline_at:
        return {"status": "WAITING", "finalized": False}

    if len(normalized_votes) == 0:
        return {"status": "APPROVED_AI_TIMEOUT", "finalized": True}

    if len(normalized_votes) == 1:
        return {"status": "APPROVED_SINGLE_RESPONSE", "finalized": True}

    if _has_vote(normalized_votes, "REJECT") and _has_vote(normalized_votes, "APPROVE"):
        if attempt_no < max_attempts:
            return {
                "status": "RETRY",
                "finalized": False,
                "next_attempt_no": attempt_no + 1,
            }
        return {"status": "APPROVED_AI_MAX_ATTEMPTS", "finalized": True}

    if reject_count >= 2:
        if attempt_no < max_attempts:
            return {
                "status": "RETRY",
                "finalized": False,
                "next_attempt_no": attempt_no + 1,
            }
        return {"status": "APPROVED_AI_MAX_ATTEMPTS", "finalized": True}

    return {"status": "APPROVED_BOTH", "finalized": True}
