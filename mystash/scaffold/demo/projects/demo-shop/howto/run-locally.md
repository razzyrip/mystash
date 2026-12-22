---
type: howto
status: verified
summary: How to run the demo shop (shop-api + PostgreSQL + web front end) on a developer machine.
aliases: [local setup, run locally, dev environment]
tags: [demo, setup]
source: shop-api/README.md (fictional), 2026-12-01
---
# Run the demo shop locally

1. Start the database: `docker compose up -d postgres` (PostgreSQL 16, see [[0001-use-postgres]]).
2. Apply migrations: `npm run db:migrate`.
3. Start the API: `npm run dev` → http://localhost:3000.
4. Start the front end: `npm run web` → http://localhost:5173.
5. Payments use the PayCo sandbox – set `PAYCO_KEY` in `.env` (ask the team, never commit it).

## Related
- [[CartService]] – first service to check when totals look wrong.
