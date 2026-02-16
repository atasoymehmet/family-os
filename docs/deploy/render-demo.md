# Render Demo Deployment Runbook

## 1) Prerequisites

- A Render account with access to create Blueprint services
- Telegram bot token
- Demo domain or Render default domains

## 2) Bootstrap from Blueprint

1. Open Render -> New -> Blueprint
2. Connect this repository
3. Select `render.yaml`
4. Create all services

Expected services:

- `family-os-core-api` (web)
- `family-os-bot-service` (web)
- `family-os-worker` (worker)
- `family-os-beat` (worker)
- `family-os-web` (web)
- `family-os-postgres` (database)
- `family-os-redis` (redis)

## 3) Configure Environment Variables

Set required secrets on Render:

- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_WEBHOOK_SECRET`
- `NEXT_PUBLIC_API_BASE` (set to the public URL of `family-os-core-api`)

Optional object storage keys (if related flows are used):

- `S3_ENDPOINT`
- `S3_BUCKET`
- `S3_ACCESS_KEY`
- `S3_SECRET_KEY`

Dinner planning worker jobs (optional but recommended for milestone):

- `CORE_API_BASE` (worker tarafinda core API base URL)
- `DINNER_JOB_FAMILY_IDS` (virgulle ayrilmis family id listesi)

## 4) Deploy Order

1. Deploy `family-os-core-api` and confirm migration logs are successful
2. Deploy `family-os-bot-service`
3. Deploy `family-os-worker` and `family-os-beat`
4. Deploy `family-os-web`

## 5) Post-Deploy Checks

1. Open web panel and verify `/`, `/parent`, `/kids/today`
2. Verify core API health endpoint or basic API call
3. Register Telegram webhook to bot service URL
4. Send a test Telegram message and verify bot response/logs
5. Verify worker and beat logs show task scheduling/execution
6. Verify `Planlamalar` bolumunde dinner attempt, vote ve finalize durumlari gorunuyor

## 6) Troubleshooting

- If web cannot reach API, verify `NEXT_PUBLIC_API_BASE`.
- If bot does not receive updates, verify webhook URL and secret token.
- If tasks are not processed, verify `REDIS_URL` is injected into worker and beat.
