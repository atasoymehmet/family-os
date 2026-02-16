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
    ]


def _check_url(client: httpx.Client, name: str, url: str) -> tuple[str, bool, str]:
    try:
        response = client.get(url)
    except Exception as exc:
        return name, False, f"request_failed: {exc}"

    if 200 <= response.status_code < 400:
        return name, True, f"status={response.status_code}"
    return name, False, f"status={response.status_code}"


def run_checks(api_base: str, web_base: str) -> dict[str, tuple[bool, str]]:
    api_base = api_base.rstrip("/")
    web_base = web_base.rstrip("/")

    checks: list[tuple[str, Callable[[httpx.Client], tuple[str, bool, str]]]] = [
        ("api_health", lambda c: _check_url(c, "api_health", f"{api_base}/api/family?family_id=4fa67dc2-a16f-4c5e-bd9e-a4f5cf8f3b12")),
        ("telegram_webhook", lambda c: _check_url(c, "telegram_webhook", f"{api_base}/api/telegram/ingest")),
        ("worker_beat", lambda c: _check_url(c, "worker_beat", f"{api_base}/api/tasks?family_id=4fa67dc2-a16f-4c5e-bd9e-a4f5cf8f3b12&date_query=2026-02-16")),
        ("web_kids_page", lambda c: _check_url(c, "web_kids_page", f"{web_base}/kids/today?token=kids-token")),
        ("web_parent_page", lambda c: _check_url(c, "web_parent_page", f"{web_base}/parent")),
    ]

    out: dict[str, tuple[bool, str]] = {}
    with httpx.Client(timeout=20.0, follow_redirects=True) as client:
        for name, check in checks:
            _, ok, detail = check(client)
            out[name] = (ok, detail)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Family OS demo smoke checks")
    parser.add_argument("--api-base", required=True, help="Core API base URL")
    parser.add_argument("--web-base", required=True, help="Web app base URL")
    args = parser.parse_args(argv)

    results = run_checks(args.api_base, args.web_base)
    summary = {
        "results": {name: {"ok": ok, "detail": detail} for name, (ok, detail) in results.items()},
        "failed": [name for name, (ok, _) in results.items() if not ok],
    }
    print(json.dumps(summary, ensure_ascii=True))
    return 0 if not summary["failed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
