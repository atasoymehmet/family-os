from __future__ import annotations

from pathlib import Path


def test_render_blueprint_exists() -> None:
    assert Path("render.yaml").exists()


def test_env_example_contains_webhook_secret() -> None:
    env_text = Path(".env.example").read_text(encoding="utf-8")
    assert "TELEGRAM_WEBHOOK_SECRET=" in env_text


def test_readme_references_demo_runbook() -> None:
    readme = Path("README.md").read_text(encoding="utf-8")
    assert "docs/deploy/render-demo.md" in readme
