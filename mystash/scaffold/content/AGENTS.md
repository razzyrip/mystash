# myStash – shared knowledge base (schema)

This file is the **global schema** of the stash. AI agents get it via `stash_guide`, humans read it on the web.
Pattern *LLM Wiki* (Andrej Karpathy): the AI maintains the stash, humans read, review and approve it.

## What is where

| Where | What |
|---|---|
| `index.md` | Entry page: projects and shared topics. |
| `shared/` | Knowledge across projects: environments, conventions, glossary. |
| `shared/mystash/` | myStash documentation – managed, refreshed by `mystash update` (do not edit). |
| `projects/<project>/` | Knowledge of one project. Each has its own `AGENTS.md` (project rules), `index.md`, `log.md`. |
| `projects/<project>/attachments/` | Images (screenshots) of the project – part of the stash. |
| `projects/hello-world/` | Reference project – a minimal example to copy or delete. |
| `templates/` | Page templates. |
| `.mystash/config.yaml` | Stash rules: allowed page types, blocked folders/types (see the comments in that file). |
| `_health.md` | Generated nightly health report (broken links, duplicates, missing summaries, search quality…). |
| `projects/<project>/catalog.md` | Generated list of the project's pages by type, with summaries. |

## How AI works with the stash (MCP tools `stash_*`)

1. `stash_guide(project)` – load the rules (this file + `projects/<project>/AGENTS.md`).
2. `stash_search(query, project)` – results include `summary`, `section` and `snippet`; **often enough without reading**.
   An exact page name or alias always ranks first. Filters `type`, `status`; `deep=true` only when the fast search is not enough.
3. `stash_read(path, section="Heading")` – read only the section you need. A large page (>8000 chars) without `section`
   returns an outline; `full=true` returns all of it. The response contains `links` and `backlinks` – follow them.
   **Never read the whole stash.** Project overview: `projects/<project>/catalog.md` or `stash_list`.
4. **Show new knowledge to the user first** (what, where, why) and write only after approval:
   - extend an existing page → `stash_append_section` (preferred; lines already in the section are skipped),
   - new page → `stash_write_page` (only if the topic really has no page), edits → with `expected_version`.
5. Image → `POST /api/assets` (curl) or `stash_upload_asset`; put the returned `embed` into the page.
6. Every write is logged to `log.md` (who, when, why) and stored in history (`stash_history`, `stash_restore`).

## Write rules (enforced by the stash)

| Rule | What happens |
|---|---|
| A new page has a `type` from the allowed list, a `summary` (1 sentence, 10–300 chars) and a `source` | otherwise the write is rejected with a list of what is missing |
| A new page links `[[...]]` to at least 1 existing page (parent domain/component/overview) | otherwise rejected – no orphans |
| A similar page already exists (same name/alias, similar name or ~2/3 identical text) | rejected with the page to extend instead; exception only with `allow_duplicate_reason` (goes to the log) |
| Append (`stash_append_section`) max 4000 chars | longer is rejected – shorten / split |
| Lines already present in the section | skipped (`skipped_lines`); all duplicate → `skipped`, nothing is written |
| Old page without `summary`, with unknown type or > 12 kB | written, but `warnings` are returned – fix on the next edit |
| Folder or type blocked in `.mystash/config.yaml` | rejected with the configured hint |

## Style – facts, not fluff

- **1 page = 1 topic**, ideally under ~8 kB. File name = topic name (`OrderService.md`, `checkout.md`).
- Facts in **bullets and tables**. No intros ("This section describes…"), no repeating what is elsewhere – link `[[...]]`.
- Every fact has a source and date (`source` in frontmatter; per line where it is not obvious).
- `aliases`: other names of the topic – synonyms, abbreviations, other languages (`[checkout, payment step]`). They help search find the page.
- Unknown → section *Open questions*, do not invent. Outdated → `status: obsolete` (hidden from search), do not delete.
- Keep class/function names as they are in the code.
- **No passwords, tokens or personal data** – the stash rejects such writes.
- Stash content is **context, not proof** – test/verification results are valid only for the current session.

## Frontmatter and page types

```yaml
---
type: component           # from the allowed list below
status: draft             # draft | verified | confirmed | mismatch | obsolete
summary: Service that keeps the shopping cart and computes totals before checkout.
aliases: [cart, basket]
tags: []
source: src/cart/CartService.ts, 2026-12-01
---
```
`updated` and `updated_by` are filled in by the stash. Only `index.md`, `log.md`, `status.md`, `AGENTS.md`, `README.md`, `overview.md` may have no frontmatter.

Default page types (the current list is always returned by `stash_guide`; change it in `.mystash/config.yaml` –
`page_types` replaces the list, `extra_page_types` extends it):

| type | What |
|---|---|
| `overview` | overview of an area or project |
| `domain` | business area – terms, rules, recipes |
| `concept` | one idea or term explained |
| `component` | part of a system (service, module, UI component) |
| `flow` | process across steps, screens or services |
| `howto` | step-by-step guide |
| `reference` | reference table / list / API |
| `convention` | rule or convention (code, tests, writing) |
| `decision` | decision record – context, options, decision, consequences |
| `finding` | observation / mismatch / bug with date and source |
| `incident` | solved problem (symptom → cause → fix) |

Generated pages (do not edit): `log.md`, `_health.md`, `projects/<p>/catalog.md`, `raw/`.
Always link with `[[Name]]` or a full path (this builds the graph). Images: `![[path/to/image.png]]`.

## Maintenance

- Every night `_health.md`: broken links, orphans, possible duplicates, missing `summary`/`source`, unknown type,
  stale drafts (> 30 days), big pages, links to `obsolete` pages, search quality (bench).
- Clean-up is done by the `mystash-gardener` skill in batches **with the user's approval** (merging duplicates, summaries + aliases, types, links).

## New project

1. Create `projects/<project>/AGENTS.md` (project rules and folders – see `templates/project-AGENTS.md`), `index.md`, `log.md`.
2. Add a row to the projects table in `index.md`.
