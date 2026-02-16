# Telegram Webhook Setup

Use `scripts/deploy/set_telegram_webhook.py` after bot service is publicly reachable.

## Required environment variables

- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_WEBHOOK_URL` (example: `https://bot.demo.example/webhook/telegram`)
- `TELEGRAM_WEBHOOK_SECRET`

## Dry run

```bash
python scripts/deploy/set_telegram_webhook.py --dry-run
```

## Apply webhook

```bash
python scripts/deploy/set_telegram_webhook.py
```

Optional overrides:

```bash
python scripts/deploy/set_telegram_webhook.py \
  --bot-token "$TELEGRAM_BOT_TOKEN" \
  --webhook-url "https://bot.demo.example/webhook/telegram" \
  --webhook-secret "$TELEGRAM_WEBHOOK_SECRET"
```
