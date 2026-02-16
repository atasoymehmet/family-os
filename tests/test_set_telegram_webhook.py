from __future__ import annotations

import importlib.util
from pathlib import Path


SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "deploy" / "set_telegram_webhook.py"
_SPEC = importlib.util.spec_from_file_location("set_telegram_webhook", SCRIPT_PATH)
if _SPEC is None or _SPEC.loader is None:
    raise RuntimeError("Could not load webhook script module")

module = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(module)


def test_build_payload_includes_secret_token() -> None:
    payload = module.build_payload("https://bot.demo.example/webhook/telegram", "abc")
    assert payload["url"].endswith("/webhook/telegram")
    assert payload["secret_token"] == "abc"
