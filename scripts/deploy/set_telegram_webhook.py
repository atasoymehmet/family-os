from __future__ import annotations

import argparse
import json
import os
import sys

import httpx


def build_payload(webhook_url: str, secret: str) -> dict[str, str]:
    return {"url": webhook_url, "secret_token": secret}


def _read_config(args: argparse.Namespace) -> tuple[str, str, str]:
    bot_token = args.bot_token or os.getenv("TELEGRAM_BOT_TOKEN", "")
    webhook_url = args.webhook_url or os.getenv("TELEGRAM_WEBHOOK_URL", "")
    webhook_secret = args.webhook_secret or os.getenv("TELEGRAM_WEBHOOK_SECRET", "")
    return bot_token, webhook_url, webhook_secret


def _validate_required(bot_token: str, webhook_url: str, webhook_secret: str) -> None:
    missing: list[str] = []
    if not bot_token:
        missing.append("TELEGRAM_BOT_TOKEN")
    if not webhook_url:
        missing.append("TELEGRAM_WEBHOOK_URL")
    if not webhook_secret:
        missing.append("TELEGRAM_WEBHOOK_SECRET")
    if missing:
        raise ValueError(f"Missing required values: {', '.join(missing)}")


def _set_webhook(bot_token: str, payload: dict[str, str], timeout_seconds: float = 20.0) -> dict[str, object]:
    url = f"https://api.telegram.org/bot{bot_token}/setWebhook"
    with httpx.Client(timeout=timeout_seconds) as client:
        response = client.post(url, json=payload)
    response.raise_for_status()
    data = response.json()
    if not data.get("ok", False):
        raise RuntimeError(f"Telegram setWebhook failed: {data}")
    return data


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Set Telegram webhook with secret token")
    parser.add_argument("--bot-token", default=None, help="Telegram bot token (defaults to TELEGRAM_BOT_TOKEN)")
    parser.add_argument("--webhook-url", default=None, help="Webhook URL (defaults to TELEGRAM_WEBHOOK_URL)")
    parser.add_argument("--webhook-secret", default=None, help="Webhook secret (defaults to TELEGRAM_WEBHOOK_SECRET)")
    parser.add_argument("--dry-run", action="store_true", help="Print payload without calling Telegram")
    args = parser.parse_args(argv)

    bot_token, webhook_url, webhook_secret = _read_config(args)
    payload = build_payload(webhook_url, webhook_secret)

    if args.dry_run:
        print(json.dumps({"dry_run": True, "payload": payload}, ensure_ascii=True))
        return 0

    try:
        _validate_required(bot_token, webhook_url, webhook_secret)
        result = _set_webhook(bot_token, payload)
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        return 1

    print(json.dumps({"ok": True, "result": result}, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
