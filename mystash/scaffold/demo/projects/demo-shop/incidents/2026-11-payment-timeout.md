---
type: incident
status: verified
summary: Orders failed during the November sale because PayCo responses took longer than the 5 s client timeout.
aliases: [payment timeout, PayCo timeout, checkout failures]
tags: [demo, incident, payments]
source: incident review (fictional), 2026-11-29
---
# 2026-11 – payment timeout

| | |
|---|---|
| Symptom | ~8 % of orders failed with "Payment failed" during the sale (2026-11-28, 18:00–19:30) |
| Cause | PayCo latency rose to 6–9 s; `PaymentClient` timeout was 5 s, so authorised payments were reported as failed |
| Fix | timeout raised to 10 s + idempotency key on retry, so a retry never charges twice |
| Affected | step 3 of [[order-flow]]; client used by [[CartService]] |

## Lessons
- Alert on PayCo p95 latency > 3 s.
- Never retry a payment without the idempotency key.
