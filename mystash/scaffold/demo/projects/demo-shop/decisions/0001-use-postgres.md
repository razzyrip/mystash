---
type: decision
status: verified
summary: Decision to store carts and orders in PostgreSQL instead of a document database.
aliases: [ADR 0001, database choice, postgres]
tags: [demo, adr, database]
source: architecture meeting notes (fictional), 2026-10-14
---
# ADR 0001 – Use PostgreSQL

## Context
Carts and orders need transactions across several tables (stock reservation + order creation in [[order-flow]]).

## Options
| Option | Pros | Cons |
|---|---|---|
| PostgreSQL | transactions, mature tooling, team knows it | schema migrations needed |
| Document DB | flexible schema | multi-document transactions are harder |

## Decision
PostgreSQL 16 for all `shop-api` data.

## Consequences
- [[CartService]] and `OrderService` share one database; migrations in `shop-api/migrations/`.
- Local setup needs a database container – see [[run-locally]].
