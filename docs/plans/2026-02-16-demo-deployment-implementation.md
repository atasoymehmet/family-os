# Demo Deployment and E2E Validation Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Deploy the full Family OS stack to a live demo environment (Render-first), verify Telegram + web end-to-end flows, and produce a prioritized improvement backlog.

**Architecture:** Keep the existing service decomposition (core_api, bot_service, worker, beat, web) and externalize stateful dependencies to managed Postgres/Redis. Add deployment descriptors, webhook security, and scripted post-deploy validation so demo setup is reproducible and low-risk.

**Tech Stack:** FastAPI, Celery, Redis, Postgres, Next.js, Render Blueprint (`render.yaml`), pytest, Python scripts for operational checks.

---

### Task 1: Add Deployment Blueprint and Environment Contract

**Files:**
- Create: `render.yaml`
- Modify: `.env.example`
- Create: `docs/deploy/render-demo.md`
- Test: `tests/test_core_api_smoke.py`

**Step 1: Write the failing test**

```python
from pathlib import Path


def test_render_blueprint_exists():
    assert Path("render.yaml").exists()


def test_env_example_contains_webhook_secret():
    env_text = Path(".env.example").read_text(encoding="utf-8")
    assert "TELEGRAM_WEBHOOK_SECRET=" in env_text
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_core_api_smoke.py::test_render_blueprint_exists tests/test_core_api_smoke.py::test_env_example_contains_webhook_secret -v`
Expected: FAIL because `render.yaml` and/or env key do not exist yet.

**Step 3: Write minimal implementation**

```yaml
# render.yaml (service stubs)
services:
  - type: web
    name: family-os-core-api
    runtime: python
    rootDir: .
    startCommand: uvicorn apps.core_api.app.main:app --host 0.0.0.0 --port $PORT
  - type: web
    name: family-os-bot-service
    runtime: python
    rootDir: .
    startCommand: uvicorn apps.bot_service.main:app --host 0.0.0.0 --port $PORT
```

```dotenv
# .env.example
TELEGRAM_WEBHOOK_SECRET=replace_me
NEXT_PUBLIC_API_BASE=http://localhost:8000
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_core_api_smoke.py::test_render_blueprint_exists tests/test_core_api_smoke.py::test_env_example_contains_webhook_secret -v`
Expected: PASS.

**Step 5: Commit**

```bash
git add render.yaml .env.example docs/deploy/render-demo.md tests/test_core_api_smoke.py
git commit -m "chore: add render blueprint and demo env contract"
```

### Task 2: Secure Bot Webhook Entry Point

**Files:**
- Modify: `apps/bot_service/main.py`
- Create: `tests/test_bot_service_webhook_security.py`
- Modify: `.env.example`

**Step 1: Write the failing test**

```python
from fastapi.testclient import TestClient
from apps.bot_service.main import app


def test_webhook_rejects_wrong_secret(monkeypatch):
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", "demo-secret")
    client = TestClient(app)
    res = client.post("/webhook/telegram", json={"message": {}}, headers={"X-Telegram-Bot-Api-Secret-Token": "bad"})
    assert res.status_code == 401
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_bot_service_webhook_security.py::test_webhook_rejects_wrong_secret -v`
Expected: FAIL because webhook currently accepts all requests.

**Step 3: Write minimal implementation**

```python
# apps/bot_service/main.py
import os
from fastapi import Header, HTTPException


def _validate_secret(token: str | None) -> None:
    expected = os.getenv("TELEGRAM_WEBHOOK_SECRET", "")
    if expected and token != expected:
        raise HTTPException(status_code=401, detail="Invalid webhook secret")
```

Add `x_telegram_bot_api_secret_token: str | None = Header(default=None, alias="X-Telegram-Bot-Api-Secret-Token")` to webhook endpoint and call `_validate_secret(...)`.

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_bot_service_webhook_security.py -v`
Expected: PASS, including one test for success path with correct secret.

**Step 5: Commit**

```bash
git add apps/bot_service/main.py tests/test_bot_service_webhook_security.py .env.example
git commit -m "fix: enforce telegram webhook secret validation"
```

### Task 3: Make Web API Base Explicit for Demo/Prod

**Files:**
- Modify: `apps/web/next.config.mjs`
- Modify: `apps/web/app/kids/today/KidsTodayClient.tsx`
- Modify: `apps/web/app/parent/page.tsx`
- Create: `apps/web/.env.example`
- Test: `apps/web/app/kids/today/KidsTodayClient.tsx` (component-level behavior via existing test pattern or lightweight unit if present)

**Step 1: Write the failing test**

```ts
// If web tests exist, add a simple assertion that API constant is derived from env-driven rewrite path.
expect(API).toBe("/backend/api");
```

If no web test harness exists yet, create a smoke assertion in docs and treat this as manual verification gate in Step 4.

**Step 2: Run test to verify it fails**

Run: `npm run lint --prefix apps/web`
Expected: FAIL if new env usage/imports are incomplete.

**Step 3: Write minimal implementation**

```js
// apps/web/next.config.mjs
const apiBase = process.env.NEXT_PUBLIC_API_BASE;
if (!apiBase) {
  throw new Error("NEXT_PUBLIC_API_BASE is required");
}
```

Create `apps/web/.env.example`:

```dotenv
NEXT_PUBLIC_API_BASE=http://localhost:8000
```

**Step 4: Run test to verify it passes**

Run: `npm run lint --prefix apps/web && npm run build --prefix apps/web`
Expected: PASS with successful Next.js build.

**Step 5: Commit**

```bash
git add apps/web/next.config.mjs apps/web/app/kids/today/KidsTodayClient.tsx apps/web/app/parent/page.tsx apps/web/.env.example
git commit -m "chore: harden web api base configuration for hosted environments"
```

### Task 4: Add Telegram Webhook Registration Utility

**Files:**
- Create: `scripts/deploy/set_telegram_webhook.py`
- Create: `tests/test_set_telegram_webhook.py`
- Create: `docs/deploy/telegram-webhook.md`

**Step 1: Write the failing test**

```python
from scripts.deploy.set_telegram_webhook import build_payload


def test_build_payload_includes_secret_token():
    payload = build_payload("https://bot.demo.example/webhook/telegram", "abc")
    assert payload["url"].endswith("/webhook/telegram")
    assert payload["secret_token"] == "abc"
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_set_telegram_webhook.py::test_build_payload_includes_secret_token -v`
Expected: FAIL because script/module does not exist yet.

**Step 3: Write minimal implementation**

```python
def build_payload(webhook_url: str, secret: str) -> dict[str, str]:
    return {"url": webhook_url, "secret_token": secret}
```

Implement CLI script that reads `TELEGRAM_BOT_TOKEN`, `TELEGRAM_WEBHOOK_URL`, `TELEGRAM_WEBHOOK_SECRET`, calls Telegram `setWebhook`, and exits non-zero on failure.

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_set_telegram_webhook.py -v`
Expected: PASS.

**Step 5: Commit**

```bash
git add scripts/deploy/set_telegram_webhook.py tests/test_set_telegram_webhook.py docs/deploy/telegram-webhook.md
git commit -m "feat: add reproducible telegram webhook registration script"
```

### Task 5: Add Demo End-to-End Smoke Script and Checklist

**Files:**
- Create: `scripts/deploy/demo_smoke.py`
- Create: `tests/test_demo_smoke.py`
- Create: `docs/testing/demo-e2e-checklist.md`

**Step 1: Write the failing test**

```python
from scripts.deploy.demo_smoke import checklist


def test_checklist_has_required_steps():
    steps = checklist()
    assert "api_health" in steps
    assert "telegram_webhook" in steps
    assert "web_parent_page" in steps
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_demo_smoke.py::test_checklist_has_required_steps -v`
Expected: FAIL because script does not exist yet.

**Step 3: Write minimal implementation**

```python
def checklist() -> list[str]:
    return [
        "api_health",
        "telegram_webhook",
        "worker_beat",
        "web_kids_page",
        "web_parent_page",
    ]
```

Implement runtime checks with `httpx` against demo URLs and clear pass/fail summary output.

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_demo_smoke.py -v`
Expected: PASS.

Then run live smoke check:

Run: `python scripts/deploy/demo_smoke.py --api-base https://api.demo.<domain> --web-base https://demo.<domain>`
Expected: PASS summary for all checks, or explicit failed step names.

**Step 5: Commit**

```bash
git add scripts/deploy/demo_smoke.py tests/test_demo_smoke.py docs/testing/demo-e2e-checklist.md
git commit -m "test: add demo e2e smoke checks and validation checklist"
```

### Task 6: Run Full Verification and Capture Backlog Template

**Files:**
- Create: `docs/testing/demo-bug-backlog-template.md`
- Modify: `README.md`

**Step 1: Write the failing test**

```python
from pathlib import Path


def test_readme_references_demo_runbook():
    readme = Path("README.md").read_text(encoding="utf-8")
    assert "docs/deploy/render-demo.md" in readme
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_core_api_smoke.py::test_readme_references_demo_runbook -v`
Expected: FAIL before README update.

**Step 3: Write minimal implementation**

Add README section with exact demo run order:

1. Provision services from `render.yaml`
2. Set secrets
3. Run webhook registration script
4. Run smoke script
5. Execute manual Telegram + web checklist
6. Fill backlog template

Backlog template columns: `id`, `channel`, `severity`, `repro_steps`, `expected`, `actual`, `owner`, `target_release`.

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_core_api_smoke.py::test_readme_references_demo_runbook -v`
Expected: PASS.

Run full verification:

Run: `pytest -q`
Expected: PASS (or only pre-existing known failures unrelated to this scope, documented explicitly).

**Step 5: Commit**

```bash
git add README.md docs/testing/demo-bug-backlog-template.md tests/test_core_api_smoke.py
git commit -m "docs: add demo rollout guide and backlog workflow"
```

## Final Validation Gate (Do Not Skip)

Run in order:

1. `pytest -q`
2. `npm run lint --prefix apps/web`
3. `npm run build --prefix apps/web`
4. `python scripts/deploy/set_telegram_webhook.py --dry-run`
5. `python scripts/deploy/demo_smoke.py --api-base <demo-api> --web-base <demo-web>`

Expected: all checks pass, or failures documented in backlog template with mitigation and owner.
