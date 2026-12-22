---
type: flow
status: draft
summary: Steps from "Place order" to a confirmed order – cart reservation, payment, order creation and e-mail.
aliases: [order flow, place order, purchase flow]
tags: [demo, orders]
source: shop-api code walkthrough (fictional), 2026-12-01
---
# Order flow

| # | Step | Where |
|---|---|---|
| 1 | User clicks *Place order* | web front end |
| 2 | Reserve stock for 15 min | [[CartService]] `reserve()` |
| 3 | Authorise payment at PayCo | `PaymentClient` |
| 4 | Create order, release reservation | `OrderService` |
| 5 | Send confirmation e-mail | `MailQueue` |

- Payment failure → reservation stays until it expires; user can retry (rules in [[checkout]]).
- Known problem with slow payments: [[2026-11-payment-timeout]].

## Open questions
- Is step 5 retried when the mail queue is down?
