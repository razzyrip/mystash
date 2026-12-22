---
type: component
status: verified
summary: Backend service in shop-api that stores shopping carts and computes totals, discounts and shipping.
aliases: [cart service, basket, cart]
tags: [demo, backend]
source: shop-api/src/cart/CartService.ts (fictional), 2026-12-01
---
# CartService

## Facts
- Module `shop-api/src/cart/`; carts stored in PostgreSQL table `carts` (see [[0001-use-postgres]]).
- `getTotals(cartId)` → `{subtotal, discount, shipping, total}`; applies the limits from [[checkout]].
- `reserve(cartId)` locks stock for 15 min; called at the start of [[order-flow]].
- Calls PayCo only through `PaymentClient` (timeout 10 s – see [[2026-11-payment-timeout]]).

## Related
- [[checkout]] · [[order-flow]]
