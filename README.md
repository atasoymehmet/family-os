# Family OS (MVP1)

This repository contains a practical MVP1 scaffold for Family OS:

- Core API (FastAPI)
- Bot Service (Telegram webhook adapter)
- Worker (Celery + Redis cron/event tasks)
- Policy guards for privacy/safety
- Calendar snapshot upload/confirm flow (busy intervals)
- Kids token and parent session scope checks
- Next.js web panel (`/kids/today` and `/parent`)
- Postgres-ready SQLAlchemy models + Alembic migration

## Run

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .[dev]
pytest
```

Run full stack with Docker:

```bash
docker compose up
```

Services:

- Core API: `http://localhost:8000`
- Bot service: `http://localhost:8001`
- Web panel: `http://localhost:3000`

Core API startup runs Alembic migrations automatically and verifies default seed data.
You can control this behavior with env vars:

- `AUTO_MIGRATE_ON_STARTUP=true|false` (default: `true`)
- `AUTO_MIGRATE_STRICT=true|false` (default: `false`)
- `PARENT_SESSION_TTL_DAYS=<int>` (default: `30`)
- `SESSION_SLIDING_TTL=true|false` (default: `true`)
- `SINGLE_PARENT_SESSION_PER_FAMILY=true|false` (default: `false`)

Optional DB integration tests (requires Alembic/SQLAlchemy deps and a running Postgres):

```bash
RUN_CORE_DB_TESTS=1 pytest --no-cov -q tests/test_core_api_db_integration.py
```

Migration command (from `apps/core_api`):

```bash
alembic upgrade head
```

## Notes

- Timezone baseline is Europe/Istanbul in the product spec.
- Sensitive content guard is enforced at app level.
- Adult content requires explicit per-parent opt-in.

## Demo Deployment (Render)

Use this run order for demo rollout:

1. Provision services from `render.yaml`.
2. Set secrets (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_WEBHOOK_SECRET`, `NEXT_PUBLIC_API_BASE`, and optional `S3_*`).
3. Run webhook registration script (`python scripts/deploy/set_telegram_webhook.py`).
4. Run smoke script (`python scripts/deploy/demo_smoke.py --api-base <demo-api> --web-base <demo-web>`).
5. Execute manual Telegram + web checks from `docs/testing/demo-e2e-checklist.md`.
6. Record issues in `docs/testing/demo-bug-backlog-template.md`.

Runbook references:

- `docs/deploy/render-demo.md`
- `docs/deploy/telegram-webhook.md`
