# How myStash works

A plain-language tour: what gets installed, what runs, and what happens when your AI writes or reads.
For the module-level view see [architecture.md](architecture.md).

## The pieces

| Piece | What it is | Where |
|---|---|---|
| **The `mystash` program** | one Python package installed with `uv` (it brings its own Python) | `~/.local/bin/mystash` (Windows `%USERPROFILE%\.local\bin\mystash.exe`) |
| **Your stash** | plain Markdown files – one page per topic, linked with `[[links]]` | `~/myStash/content/` |
| **The hub** | a small background server (~60 MB RAM) – the only thing that writes to your stash | `http://127.0.0.1:8800` (API docs at `/docs`) |
| **The web view** | read-only pages, search and the knowledge graph | `http://127.0.0.1:8080` |
| **History** | every change as a snapshot in a hidden git repo – any change can be undone | `~/myStash/history.git` |
| **Autostart** | starts the hub with your computer and restarts it after a crash | macOS LaunchAgent `io.mystash.hub` · Linux `systemd --user` `mystash.service` · Windows `Startup\myStash.vbs` |
| **MCP connection** | an entry `mystash` in each AI assistant's config: command `mystash mcp` | see [clients.md](clients.md) |
| **Skills** | short instructions that teach the assistant *when* and *how* to use the stash | `~/.claude/skills`, `~/.copilot/skills`, `~/.agents/skills` (`mystash-capture`, `mystash-lookup`, `mystash-gardener`) |
| **Settings** | ports, language, tokens (all optional) | `~/myStash/mystash.env`, `~/myStash/content/.mystash/config.yaml` |
| **Logs** | what the hub did | `~/myStash/logs/mystash.log` (`mystash logs`) |

Optional extras (`mystash setup --search --web`, need Node.js 20+):
**qmd** – smarter search that also understands meaning, not just words (runs locally, no cloud);
**Quartz** – a nicer web view with full-text search. Without them myStash uses its built-in search and a simple viewer.

## What happens when…

**…your AI starts.** It launches `mystash mcp` (a tiny bridge). The bridge checks the hub on `127.0.0.1:8800`;
if it is not running, it starts it (about 2 s) and passes the stash tools (`stash_search`, `stash_read`,
`stash_append_section`, …) to the assistant. See [mcp-tools.md](mcp-tools.md).

**…you say "write this to myStash".**
1. The `mystash-capture` skill makes the assistant load the rules (`stash_guide`) and search for an existing page.
2. It shows you the proposed change and waits for your OK.
3. The hub checks the write: allowed page type, summary and source on new pages, no duplicate topic,
   nothing that looks like a password or key, and no conflict with someone else's edit.
4. The page is saved as Markdown, the change is logged in `log.md` (who, when, why) and a snapshot goes to history.
5. A few seconds later the catalogue, search index and web view refresh.

**…you ask "what do we know about X?".** The `mystash-lookup` skill makes the assistant call `stash_search`.
Results already contain a summary and the matching snippet, so the assistant usually reads only one section
of one page (`stash_read`) – it never loads the whole stash into the chat.

**…something goes wrong.** Ask the assistant to undo it (`stash_history` + `stash_restore`), or run
`mystash doctor`, which checks every piece above and says how to fix what is broken.

## Privacy in one paragraph

Your stash lives only on your computer (or on your team's server). myStash itself sends nothing anywhere.
When your assistant *reads* a page, that text becomes part of the chat and goes to your AI provider like
any other message – so keep passwords and very sensitive personal data out (myStash rejects obvious secrets).

## Keeping it up to date

`mystash update` – see [updating.md](updating.md).
