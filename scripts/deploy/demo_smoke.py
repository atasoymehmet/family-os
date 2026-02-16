from __future__ import annotations

import argparse
import json
from typing import Callable

import httpx


def checklist() -> list[str]:
    return [
        "api_health",
        "telegram_webhook",
        "worker_beat",
        "web_kids_page",
        "web_parent_page",
        "dinner_plan_today",
        "dinner_history",
    ]


def _check_url(client: httpx.Client, name: str, url: str) -> tuple[str, bool, str]:
    try:
        response = client.get(url)
    except Exception as exc:
        return name, False, f"request_failed: {exc}"

    if 200 <= response.status_code < 400:
        return name, True, f"status={response.status_code}"
    return name, False, f"status={response.status_code}"


def run_checks(api_base: str, web_base: str, family_id: str, parent_session: str | None = None) -> dict[str, tuple[bool, str]]:
    api_base = api_base.rstrip("/")
    web_base = web_base.rstrip("/")

    checks: list[tuple[str, Callable[[httpx.Client], tuple[str, bool, str]]]] = [
        ("api_health", lambda c: _check_url(c, "api_health", f"{api_base}/api/family?family_id={family_id}")),
        ("telegram_webhook", lambda c: _check_url(c, "telegram_webhook", f"{api_base}/api/telegram/ingest")),
        ("worker_beat", lambda c: _check_url(c, "worker_beat", f"{api_base}/api/tasks?family_id={family_id}&date_query=2026-02-16")),
        ("web_kids_page", lambda c: _check_url(c, "web_kids_page", f"{web_base}/kids/today?token=kids-token")),
        ("web_parent_page", lambda c: _check_url(c, "web_parent_page", f"{web_base}/parent")),
    ]

    out: dict[str, tuple[bool, str]] = {}
    with httpx.Client(timeout=20.0, follow_redirects=True) as client:
        for name, check in checks:
            _, ok, detail = check(client)
            out[name] = (ok, detail)

        if parent_session:
            headers = {"x-parent-session": parent_session}
            dinner_today = client.get(f"{api_base}/api/planning/dinner/today?family_id={family_id}", headers=headers)
            out["dinner_plan_today"] = (
                200 <= dinner_today.status_code < 400,
                f"status={dinner_today.status_code}",
            )

            dinner_history = client.get(
                f"{api_base}/api/planning/dinner/history?family_id={family_id}&days=30",
                headers=headers,
            )
            out["dinner_history"] = (
                200 <= dinner_history.status_code < 400,
                f"status={dinner_history.status_code}",
            )
        else:
            out["dinner_plan_today"] = (True, "skipped(no parent session)")
            out["dinner_history"] = (True, "skipped(no parent session)")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Family OS demo smoke checks")
    parser.add_argument("--api-base", required=True, help="Core API base URL")
    parser.add_argument("--web-base", required=True, help="Web app base URL")
    parser.add_argument("--family-id", default="4fa67dc2-a16f-4c5e-bd9e-a4f5cf8f3b12", help="Family ID used for smoke checks")
    parser.add_argument("--parent-session", default=None, help="Parent session token for authenticated dinner checks")
    args = parser.parse_args(argv)

    results = run_checks(args.api_base, args.web_base, args.family_id, args.parent_session)
    summary = {
        "results": {name: {"ok": ok, "detail": detail} for name, (ok, detail) in results.items()},
        "failed": [name for name, (ok, _) in results.items() if not ok],
    }
    print(json.dumps(summary, ensure_ascii=True))
    return 0 if not summary["failed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
