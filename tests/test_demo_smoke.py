from __future__ import annotations

import importlib.util
from pathlib import Path


SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "deploy" / "demo_smoke.py"


def _load_module():
    assert SCRIPT_PATH.exists()
    spec = importlib.util.spec_from_file_location("demo_smoke", SCRIPT_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("Could not load demo smoke module")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_checklist_has_required_steps() -> None:
    module = _load_module()
    steps = module.checklist()
    assert "api_health" in steps
    assert "telegram_webhook" in steps
    assert "web_parent_page" in steps
