---
type: reference
status: verified
summary: Reference of all 12 myStash MCP tools (stash_*) – arguments, behaviour and the recommended order of use.
aliases: [mcp tools, stash tools, stash_search, stash_read, stash_write_page, stash_append_section, tools]
tags: [mystash, docs, mcp]
source: myStash documentation (managed – refreshed by `mystash update`)
---
# MCP tools

Part of [[shared/mystash/index|myStash docs]]. All tools are available over MCP (`mystash mcp` stdio or HTTP
`/mcp`) and mirrored by the REST API (`http://127.0.0.1:8800/docs`). Every write records the author
(token name, or the `author` argument when tokens are off) and a `reason` in `log.md`.

## Recommended order

1. `stash_guide(project)` – once per session: the rules.
2. `stash_search(query, project)` – summary + snippet are often enough.
3. `stash_read(path, section)` – only the section you need.
4. Show the change to the user → `stash_append_section` (preferred) or `stash_write_page`.

## Reading

| Tool | Arguments (`?` = optional) | What it does |
|---|---|---|
| `stash_guide` | `project?` | Rules of the stash ([[AGENTS]] + `projects/<project>/AGENTS.md`), tool hints, allowed page types, project list. **Call first.** |
| `stash_search` | `query, project?, limit?, type?, status?, deep?` | Exact name or alias first, then keyword + semantic search. Returns `path, title, type, status, summary, section, snippet`. `deep=true` = slower re-ranking. `obsolete` pages are hidden unless asked for. |
| `stash_read` | `path, section?, full?` | A page or one section (by heading). Pages over 8000 chars return an outline unless `full=true`. Always returns `version`, `links`, `backlinks`. `path` may be just a page name. |
| `stash_list` | `project?, type?, status?, prefix?, limit?` | Catalogue of pages with summaries. |
| `stash_get_asset` | `path` | Returns an image so the model can see it. |
| `stash_list_assets` | `project?, query?, limit?` | Images with their descriptions. |

## Writing (only after the user agrees)

| Tool | Arguments | What it does |
|---|---|---|
| `stash_append_section` | `path, heading, text, reason, author?` | Appends to a section (creates it if missing). Lines already present are skipped. Max 4000 chars. **Preferred way to add knowledge.** |
| `stash_write_page` | `path, content, reason, expected_version?, author?, allow_duplicate_reason?` | Creates or replaces a page. New pages need `type`, `summary`, `source` and at least one `[[link]]`; a similar existing page is reported instead of creating a duplicate. Pass `expected_version` from `stash_read` when updating. |
| `stash_upload_asset` | `name, data_base64, description, page?, author?` | Stores an image and returns `![[…]]` to embed. Big files: `POST /api/assets`. |

## History and health

| Tool | Arguments | What it does |
|---|---|---|
| `stash_history` | `path?, limit?` | Snapshots of the whole stash or one page. |
| `stash_restore` | `path, snapshot, author?` | Restores a page from a snapshot (after the user agrees). |
| `stash_lint` | `project?` | Health report: broken links, orphans, missing metadata, unknown types, duplicates, stale drafts, big pages, links to obsolete pages, possible secrets, unused images. |

## Guard rails (enforced by the hub)

- Paths: no `..`, no hidden folders, nothing outside `content/`.
- Secrets: content that looks like a password, API key, token or private key is rejected.
- Conflicts: `expected_version` mismatch → error; re-read and merge.
- Quality rules for new pages: see [[AGENTS]].
