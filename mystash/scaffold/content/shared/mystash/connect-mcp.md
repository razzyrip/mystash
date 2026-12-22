---
type: howto
status: verified
summary: How AI assistants connect to myStash over MCP and how to set the connection up by hand – stdio, HTTP or REST.
aliases: [connect mcp, manual setup, mcp config, mcp connection, mystash connect]
tags: [mystash, docs, mcp]
source: myStash documentation (managed – refreshed by `mystash update`)
---
# Connecting an AI assistant by hand

Part of [[shared/mystash/index|myStash docs]]. `mystash install` configures detected assistants for you
(and backs up their config first). Use this page when you want to check it or do it yourself.

## Option 1 – stdio (recommended)

The assistant starts `mystash mcp`; it checks the hub on `127.0.0.1:8800`, **starts it if needed** and
forwards the MCP messages. Print the exact snippet for a client:

```sh
mystash connect claude-code      # or: claude-desktop, copilot-cli, vscode, jetbrains, gemini-cli,
                                 #     antigravity, cursor, windsurf, opencode, codex, stdio, http
```

Generic entry (most clients use the key `mcpServers`):

```json
{ "mcpServers": { "mystash": {
    "command": "/Users/you/.local/bin/mystash", "args": ["mcp"],
    "env": { "MYSTASH_HOME": "/Users/you/myStash" } } } }
```

Use the absolute path from `which mystash` (Windows: `where mystash`). For a **team stash** replace
`MYSTASH_HOME` with `"MYSTASH_URL": "https://stash.example.com:8800", "MYSTASH_TOKEN": "<your token>"` –
see [[shared/mystash/team-tokens]].

## Option 2 – Streamable HTTP

For clients that speak MCP over HTTP: URL `http://127.0.0.1:8800/mcp`; with tokens add the header
`Authorization: Bearer <token>`. The hub must already be running (autostart or `mystash start`).
`mystash connect http` prints it.

## Option 3 – no install on the client

Every hub serves a stand-alone bridge (standard-library Python only):

```sh
curl -s http://<hub>:8800/client/mystash-mcp.py > mystash-mcp.py
# entry: "command": "python3", "args": ["/path/mystash-mcp.py"], "env": {"MYSTASH_URL": "...", "MYSTASH_TOKEN": "..."}
```

## Where the configs live

| Client | File | Reload |
|---|---|---|
| Claude Code | `claude mcp add-json -s user` (or `~/.claude.json`) | `/mcp` |
| Claude Desktop | `claude_desktop_config.json` in the app's config folder | restart the app |
| GitHub Copilot CLI | `~/.copilot/mcp-config.json` | `/mcp` |
| VS Code (Copilot) | user `mcp.json`, key `servers` | Agent mode → Tools |
| JetBrains (Copilot) | `github-copilot/intellij/mcp.json` | restart the IDE |
| Gemini CLI | `~/.gemini/settings.json` | `/mcp` |
| Antigravity | `~/.gemini/config/mcp_config.json` | Manage MCP servers → Refresh |
| Cursor · Windsurf | `~/.cursor/mcp.json` · `~/.codeium/windsurf/mcp_config.json` | Settings → MCP |
| OpenCode | `~/.config/opencode/opencode.json`, key `mcp` | restart |
| Codex CLI | `~/.codex/config.toml`, `[mcp_servers.mystash]` | restart |

## Check

`mystash mcp --check` lists the tools the assistant will get; `mystash doctor` checks every connected client.
