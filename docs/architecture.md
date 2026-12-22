# Architecture

Module-level view. For a plain-language tour start with [how-it-works.md](how-it-works.md).

```
 AI assistants ──MCP──► `mystash mcp` (stdio bridge, starts the hub on demand) ──REST──┐
 Clients with HTTP MCP ─────────────────────────────────────────────────── /mcp ───────┤
 Scripts, CI ─────────────────────────────────────────────────────────────── /api ─────┤
                                                                                       ▼
                 hub :8800  FastAPI + MCP (one process – the only writer)
                 │  validation · duplicate guard · secret filter · change log · versions · tokens · metrics
                 ├─► content/        Markdown + YAML frontmatter + images   ← source of truth
                 ├─► history.git     hidden git repo with snapshots (undo)
                 ├─► qmd :8181       optional hybrid search (BM25 + vectors, local models)
                 └─► Quartz build    optional static site → public/
                 web :8080  serves public/ + /graph (force-graph) + status/metrics widgets
```

## Components

| Module | Responsibility |
|---|---|
| `store.py` | safe file storage: path checks, frontmatter, secret filter, optimistic locking (`version`), `log.md` |
| `catalog.py` | in-memory page catalogue: titles, aliases, links, backlinks, duplicate detection; refreshes on file changes |
| `search.py` | exact-name match → qmd (HTTP, then CLI) → built-in search; status weighting; compact results |
| `hub.py` | shared logic for MCP and REST: rules for new pages, guide, catalog pages, bench |
| `rules.py` | per-stash rules from `.mystash/config.yaml` (page types, blocked paths) |
| `history.py` | snapshots and restore in `history.git` |
| `rebuild.py` | debounced post-write work: catalog pages → snapshot → qmd update/embed → Quartz build |
| `mcp_tools.py` / `main.py` | MCP tools, REST API, auth middleware, DNS-rebinding protection |
| `web.py` + `static/` | web viewer, graph, "new in stash", rebuild countdown, usage monitor |
| `service.py` | autostart (launchd / systemd --user / Windows Startup) and start-on-demand |
| `clients.py` / `installer.py` / `i18n.py` | AI client configuration, guided setup, doctor, uninstall |
| `mystash-mcp.py` | stand-alone stdio bridge (standard library only) |

## Design choices

- **Files, not a database.** Knowledge stays readable, diffable and portable; Obsidian works on the same folder.
  Edits made directly in the files are picked up (catalogue refresh + periodic snapshots).
- **One writer.** All AI clients go through one hub process, so validation, logging and versioning are consistent.
  That is why `mystash mcp` bridges to the hub instead of opening the files itself.
- **Token-efficient for AI.** Search results carry summary + section + snippet, big pages come back as an outline,
  sections can be read separately – agents rarely need whole pages.
- **Safe by default.** Loopback bind, strict Host/Origin check on `/mcp` in local mode, tokens for network mode,
  secret filter on every write, every change undoable.

## Limits (rough)

The web build and duplicate guard are designed for up to ~2,500 pages per stash and ~5,000 per project;
qmd handles ~100k chunks. The home page monitor shows how close you are.
