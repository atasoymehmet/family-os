# Demo Deployment Design (Family OS)

Date: 2026-02-16
Status: Approved

## Goals

- Deploy the full Family OS stack to a shareable demo environment.
- Validate end-to-end behavior via Telegram and web panel (desktop + mobile browser).
- Capture gaps and prioritize follow-up improvements after live testing.

## Scope

In scope for demo:

- Core API (FastAPI)
- Bot service (Telegram webhook adapter)
- Worker + beat (Celery)
- Postgres + Redis
- Web panel (Next.js)

Out of scope for this phase:

- Firebase usage
- Native mobile app deployment (mobile validation will be via responsive web)

## Deployment Architecture

Recommended platform: Render (equivalent options: Railway or Fly.io).

Services:

- `core_api` as an HTTP web service
- `bot_service` as an HTTP web service (Telegram webhook target)
- `worker` as a background worker service
- `beat` as a scheduled/background service
- Managed Postgres
- Managed Redis
- `web` (Next.js) as a web service

Suggested demo domains:

- `api.demo.<domain>` -> Core API
- `bot.demo.<domain>` -> Bot service webhook endpoint
- `demo.<domain>` -> Web panel

Environment strategy:

- Isolated `demo` environment with separate data stores and secrets.
- Production rollout later reuses the same topology with hardened controls.

## Data Flow and Runtime Model

Telegram flow:

1. User sends message to Telegram bot.
2. Telegram sends webhook request to `bot_service`.
3. `bot_service` calls `core_api` for business logic and persistence.
4. `core_api` writes to Postgres and uses Redis-backed workflows as needed.

Scheduled/event flow:

1. `beat` schedules tasks.
2. `worker` consumes and executes tasks.
3. Outputs/state updates are persisted via `core_api`/DB domain logic.

Web flow:

- Web panel calls `core_api` endpoints only.
- No direct web-to-database access.

Runtime principles:

- `core_api` remains stateless.
- `worker` and `beat` scale independently from HTTP services.
- Startup migration behavior stays explicit via env config.

## Security Baseline (Demo)

- Store all secrets in the deployment platform secret manager.
- Required secrets include at minimum:
  - `DATABASE_URL`
  - `REDIS_URL`
  - `TELEGRAM_BOT_TOKEN`
  - `S3_ENDPOINT`, `S3_BUCKET`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`
- Enforce Telegram webhook verification (secret/header/token checks).
- Restrict CORS to the demo web origin.
- Keep demo data isolated from any production environments.

## Deployment Process

1. Provision managed Postgres and Redis.
2. Deploy `core_api`, `bot_service`, `worker`, `beat`, and `web` services.
3. Configure environment variables per service from a single source-of-truth set.
4. Run/verify database migrations.
5. Configure Telegram webhook to `bot_service` public HTTPS endpoint.
6. Verify health endpoints and service logs.

## Verification and Test Checklist

Post-deploy validation:

1. API health and critical endpoint smoke checks.
2. Telegram webhook registration and message round-trip checks.
3. Worker/beat task execution with observable successful logs.
4. Web panel checks for `/kids/today` and `/parent` on desktop and mobile browser.
5. Cross-channel data consistency checks (Telegram action reflected in web, and vice versa where applicable).

## Success Criteria

- A Telegram interaction is processed and persisted correctly.
- The same state is visible in the web panel.
- At least one scheduled task is executed successfully by worker/beat.
- Demo is stable enough for stakeholder walkthrough and backlog extraction.

## Risks and Mitigations

- Risk: Webhook misconfiguration
  - Mitigation: scripted webhook set/check step and startup validation logs.
- Risk: Env drift across services
  - Mitigation: shared env matrix and deployment checklist.
- Risk: Demo instability under restart
  - Mitigation: health checks, restart policies, and quick rollback to last stable release.

## Next Step

Create an implementation plan that breaks this design into executable phases (infrastructure setup, service deployment, Telegram integration, end-to-end testing, and backlog capture).
