# Configuration

## Environment / `mystash.env`

Settings come from environment variables. `mystash install` and `mystash setup` store them in
`<stash>/mystash.env` (`KEY=value` lines), which is read on every start; real environment variables win.

| Variable | Default | Meaning |
|---|---|---|
| `MYSTASH_HOME` | `~/myStash` | stash folder (content, history, state, logs) |
| `MYSTASH_HOST` | `127.0.0.1` | bind address; `0.0.0.0` = network (use tokens!) |
| `MYSTASH_PORT` | `8800` | hub: MCP `/mcp`, REST `/api`, `/docs` |
| `MYSTASH_WEB_PORT` | `8080` | web viewer and graph |
| `MYSTASH_ALLOWED_HOSTS` | – | extra `Host` names accepted by `/mcp` in local mode (comma separated) |
| `MYSTASH_QMD_BIN` | `qmd` | qmd executable |
| `MYSTASH_QMD_PORT` / `MYSTASH_QMD_URL` | `8181` / `http://localhost:8181` (qmd may listen on IPv6 `::1` only) | qmd server started by `mystash up` |
| `MYSTASH_QMD_COLLECTION` | `mystash` | qmd collection name |
| `MYSTASH_QUARTZ_BUILD_CMD` | set by `mystash setup --web` | command that builds the website |
| `MYSTASH_REBUILD_DELAY` | `15` | seconds to batch writes before re-index + web build |
| `MYSTASH_SNAPSHOT_INTERVAL` | `900` | periodic history snapshot (seconds) |
| `MYSTASH_MAX_ASSET_MB` | `10` | max image size |
| `MYSTASH_LANG` | system | `en` / `cs` for the installer |

Client side (`mystash mcp` / the bridge): `MYSTASH_URL`, `MYSTASH_TOKEN`, `MYSTASH_TIMEOUT` (s, default 120).

## Stash rules – `content/.mystash/config.yaml`

Controls what the hub accepts. Re-read automatically when it changes.

```yaml
# replace the default page types…
page_types:
  overview: overview of an area
  runbook: operational procedure
# …or just add to them
extra_page_types:
  api: REST endpoint description
# refuse new pages in these folders / with these types (e.g. raw CI run reports)
blocked_dirs: [runs]
blocked_types: [test-run]
blocked_hint: Keep run reports in CI; update the scenario status page instead.
```

Default page types: `overview`, `domain`, `concept`, `component`, `flow`, `howto`, `reference`,
`convention`, `decision`, `finding`, `incident`.

## Search quality – `content/.mystash/bench.yaml`

A list of `{query, expect, project?}`; `expect` is the end of the path of the page that should rank first.
`mystash bench` prints hit@1, hit@3, MRR and latency – run it after changing content structure.

## Optional extras

```sh
mystash setup --search   # qmd: hybrid BM25 + vector search (Node.js 20+, downloads small local models)
mystash setup --web      # Quartz website (git + Node.js 20+)
```
Without them myStash uses its built-in keyword search and serves the graph only.
