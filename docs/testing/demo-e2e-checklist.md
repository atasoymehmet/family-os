# Demo E2E Checklist

Run after deployment is complete and webhook is configured.

## Automated smoke checks

```bash
python scripts/deploy/demo_smoke.py \
  --api-base https://api.demo.example \
  --web-base https://demo.example \
  --family-id <family-id> \
  --parent-session <parent-session-optional>
```

## Manual checks

1. Telegram bot receives and responds to a test message.
2. Parent panel login works with demo family and PIN.
3. `kids/today` renders and can send `done` updates.
4. Created tasks appear in parent panel and can be toggled.
5. Worker/beat logs show recurring job execution.
6. Planlamalar -> AI dinner plan uretilir, 30dk pencere ve finalize akisi dogrulanir.
7. Dinner onayi sonrasi market listesi Telegram veya panelde gorunur.

## Evidence to capture

- API and web URLs used in run
- Smoke JSON output
- Telegram message timestamp and response
- Any failures with exact step and screenshot/log reference
