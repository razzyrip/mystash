---
type: reference
status: verified
summary: What myStash is built on – Python hub, MCP SDK, Markdown files, git history, optional qmd search and Quartz web.
aliases: [stack, architecture, technology, built on, components]
tags: [mystash, docs]
source: myStash documentation (managed – refreshed by `mystash update`)
---
# What myStash is built on

Part of [[shared/mystash/index|myStash docs]].

| Layer | Technology | Role |
|---|---|---|
| Storage | Markdown + YAML frontmatter in `content/` | the source of truth – plain files, Obsidian-compatible |
| History | git (hidden repo `history.git`) | a snapshot after every write and every 15 min; undo any change |
| Hub | Python 3.10+, FastAPI, Uvicorn | REST API, validation, change log, tokens, metrics – the only writer |
| MCP | official MCP Python SDK (Streamable HTTP) + stdio bridge `mystash mcp` | the `stash_*` tools for AI assistants – see [[shared/mystash/mcp-tools]] |
| Search | built-in keyword search; optional [qmd](https://github.com/tobi/qmd) (BM25 + vectors, local models) | finds pages by name, alias, words and meaning – nothing leaves the computer |
| Web | optional [Quartz](https://quartz.jzhao.xyz) static site + force-graph | this web view, full-text search, the interactive graph |
| Install | [uv](https://docs.astral.sh/uv/) (brings its own Python) | `install.sh` / `install.ps1`, `mystash update` |
| Autostart | macOS LaunchAgent · Linux `systemd --user` · Windows Startup folder | starts with the computer, restarts after a crash |
| Skills | Agent Skills (`SKILL.md`) | teach assistants when and how to use the stash |

## Design choices

- **Files, not a database** – readable, diffable, portable; edits made directly in the files are picked up.
- **One writer** – all assistants go through one hub, so rules, logging and versions are consistent.
- **Token-efficient** – search returns summary + snippet, big pages come back as an outline.
- **Safe by default** – loopback bind, Host/Origin check on `/mcp`, tokens for network mode, secret filter, undo.
- **Limits (rough)** – web and duplicate guard designed for ~2,500 pages per stash; qmd ~100k chunks.
  The home page monitor shows how close you are.
