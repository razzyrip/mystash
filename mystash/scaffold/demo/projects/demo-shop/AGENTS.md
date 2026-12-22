# demo-shop – project rules in myStash

## About the project
Fictional example project created by `mystash init --demo`: a small online shop
(web front end + `shop-api` backend in TypeScript, PostgreSQL, Stripe-like payment provider "PayCo").
Delete `projects/demo-shop/` once you have your own projects.

## Folders
| Folder | What it contains | Maintained by |
|---|---|---|
| `domains/` | business areas – terms and rules (`domain`) | product + dev team |
| `components/` | services and modules of `shop-api` (`component`) | dev team |
| `flows/` | processes across services (`flow`) | dev team |
| `howto/` | step-by-step guides (`howto`) | anyone |
| `decisions/` | architecture decision records, numbered `NNNN-title.md` (`decision`) | tech lead |
| `incidents/` | solved production problems, named `YYYY-MM-title.md` (`incident`) | on-call |

## Workflow
- `verified` only when checked against the code or a running app in the current session; cite the file in `source`.
- Business rules must cite the product spec or ticket in `source`.
- Every incident links the component that caused it and the flow it affected.
