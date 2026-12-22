---
type: domain
status: verified
summary: Checkout rules of the demo shop – who can order, totals, shipping and payment options.
aliases: [checkout, payment step, order placement]
tags: [demo, orders]
source: product spec "Checkout v2" (fictional), 2026-11
---
# Checkout

## Rules
| Rule | Value |
|---|---|
| Guest checkout | allowed; e-mail is required |
| Minimum order | 10.00 EUR (after discounts) |
| Free shipping | from 50.00 EUR |
| Payment methods | card (via PayCo), bank transfer |
| Cart reservation | items are reserved for 15 min after checkout starts |

## Terms
- **Cart** – items + quantities kept by [[CartService]].
- **Order** – created when payment is authorised, see [[order-flow]].

## Open questions
- Do we keep the 15 min reservation for bank transfers?
