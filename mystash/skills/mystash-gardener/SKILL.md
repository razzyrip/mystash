---
name: mystash-gardener
description: Maintain and clean up the shared myStash knowledge base – broken links, orphans, missing frontmatter, duplicates, stale drafts, unused images. Use when the user says "clean up the stash", "check the stash", "lint the knowledge base", or for regular weekly maintenance.
---

# mystash-gardener – myStash maintenance

Works with any agent that supports Agent Skills. Uses the MCP server `mystash` (tools `stash_*`).

1. `stash_lint(project)` (or the page `_health.md` – the nightly report incl. search quality).
2. Group the problems and propose fixes **in batches (~20 pages)**, ordered by impact on AI usage:
   | lint key | fix |
   |---|---|
   | `duplicates` | merge: content into one page, the other gets `status: obsolete` + a link to the replacement |
   | `missing_summary` | add `summary` (1 sentence: what the AI finds on the page) + `aliases` (names people actually use) |
   | `unknown_type` | map to the allowed page types from `stash_guide` |
   | `missing_frontmatter` | add the header according to `templates/page.md` |
   | `no_source` | add `source` (where the facts come from + date); unknown → ask the user |
   | `broken_links` | find the right target with `stash_search` / fix the typo / remove the link |
   | `orphans` | link from a related page |
   | `obsolete_linked` | point the link to the replacement |
   | `big_pages` (> 12 kB) | propose splitting by topic |
   | `stale_drafts` (> 30 days) | list for the user to verify (never mark `verified` yourself) |
   | `unused_assets` | report only (do not delete) |
   When rewriting, cut the filler: intros, repetition, generic talk → facts in bullets/tables.
3. 🙋 Show each batch to the user (table page → change); after approval use `stash_write_page` with `expected_version`
   or `stash_append_section`, `reason: "gardener: <what>"`.
4. Never delete pages or images; when in doubt set `status: obsolete` + a link to the replacement.
5. After each batch verify: `stash_lint` (counts went down) and optionally the admin command `mystash bench`
   (search did not get worse).
6. Finish with a short summary (fixed / waiting for the user).
