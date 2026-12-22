# MCP tools

All tools are available over MCP (`mystash mcp` stdio, or HTTP `/mcp`) and mirrored by the REST API.
Write tools record the author (token name, or `author` argument when tokens are off) and a `reason` in `log.md`.

| Tool | Arguments (`?` = optional) | What it does |
|---|---|---|
| `wiki_guide` | `project?` | Rules of the stash (`AGENTS.md` + project `AGENTS.md`), tool hints, allowed page types, project list. **Call first.** |
| `wiki_search` | `query, project?, limit?, type?, status?, deep?` | Exact name/alias first, then keyword + semantic search. Returns `path, title, type, status, summary, section, snippet`. `deep=true` = slower re-ranking. `obsolete` pages hidden unless asked. |
| `wiki_read` | `path, section?, full?` | A page or one section (by heading). Big pages (> 8000 chars) return an outline unless `full=true`. Always returns `version`, `links`, `backlinks`. `path` may be just a page name. |
| `wiki_list` | `project?, type?, status?, prefix?, limit?` | Catalogue of pages with summaries. |
| `wiki_write_page` | `path, content, reason, expected_version?, author?, allow_duplicate_reason?` | Create or replace a page. New pages need `type`, `summary`, `source` and at least one `[[link]]`; similar existing pages are reported instead of creating a duplicate. Use `expected_version` from `wiki_read` when updating. |
| `wiki_append_section` | `path, heading, text, reason, author?` | Append to a section (creates it if missing). Lines already present are skipped. Max 4000 chars. **Preferred way to add knowledge.** |
| `wiki_upload_asset` | `name, data_base64, description, page?, author?` | Store an image; returns `![[…]]` to embed. For big files use `POST /api/assets`. |
| `wiki_get_asset` | `path` | Returns the image so the model can see it. |
| `wiki_list_assets` | `project?, query?, limit?` | Images with descriptions. |
| `wiki_history` | `path?, limit?` | Snapshots of the stash or one page. |
| `wiki_restore` | `path, snapshot, author?` | Restore a page from a snapshot. |
| `wiki_lint` | `project?` | Health report: broken links, orphans, missing metadata, unknown types, duplicates, stale drafts, big pages, links to obsolete pages, possible secrets, unused images. |

## Guard rails enforced by the hub

- **Paths**: no `..`, no hidden folders, nothing outside `content/`.
- **Secrets**: content that looks like a password, API key, token or private key is rejected.
- **Conflicts**: `expected_version` mismatch → HTTP 409 / tool error; re-read and merge.
- **Quality**: see [content-model.md](content-model.md).
- Assistants are instructed (and the skills repeat it) to **show the proposed change and write only after the user agrees**.
