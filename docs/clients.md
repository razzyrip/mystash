# Connecting AI assistants

`mystash install` detects installed assistants and configures them for you. This page explains what it writes,
so you can check it or configure a client by hand (`mystash connect <client>` prints the exact snippet).

## How the connection works

Every client gets the same **stdio** MCP server:

```json
{ "command": "/Users/you/.local/bin/mystash", "args": ["mcp"], "env": { "MYSTASH_HOME": "/Users/you/myStash" } }
```

`mystash mcp` checks that the local hub answers on `127.0.0.1:8800`, **starts it if needed** (through the
autostart service, or as a background process) and then forwards the MCP messages to it. For a team stash the
entry contains `MYSTASH_URL` and `MYSTASH_TOKEN` instead and talks to the remote hub.

Clients that support Streamable HTTP can also connect directly to `http://127.0.0.1:8800/mcp`
(`mystash connect http`) – but then the hub must already be running.

## Per client

| Client | File written | Key | Notes |
|---|---|---|---|
| Claude Code | via `claude mcp add-json -s user` (falls back to `~/.claude.json`) | `mcpServers` | `/mcp` shows the status |
| Claude Desktop | macOS `~/Library/Application Support/Claude/claude_desktop_config.json`, Windows `%APPDATA%\Claude\…`, Linux `~/.config/Claude/…` | `mcpServers` | quit and reopen the app |
| GitHub Copilot CLI | `~/.copilot/mcp-config.json` (`$COPILOT_HOME`) | `mcpServers` (`type: local`) | `/mcp` |
| VS Code (Copilot Chat) | user `mcp.json` (macOS `~/Library/Application Support/Code/User/`, Windows `%APPDATA%\Code\User\`, Linux `~/.config/Code/User/`) | `servers` (`type: stdio`) | Agent mode → Tools |
| JetBrains IDEs (Copilot) | `~/.config/github-copilot/intellij/mcp.json` (Windows `%LOCALAPPDATA%\github-copilot\intellij\`) | `servers` | restart the IDE |
| Gemini CLI | `~/.gemini/settings.json` | `mcpServers` | `/mcp` |
| Google Antigravity | `~/.gemini/config/mcp_config.json` (shared by app, IDE and CLI) | `mcpServers` | Manage MCP servers → Refresh |
| Cursor | `~/.cursor/mcp.json` | `mcpServers` | Settings → MCP |
| Windsurf | `~/.codeium/windsurf/mcp_config.json` | `mcpServers` | MCP → Refresh |
| OpenCode | `~/.config/opencode/opencode.json` | `mcp` (`type: local`, `command` array) | |
| OpenAI Codex CLI | `~/.codex/config.toml` (`$CODEX_HOME`) | `[mcp_servers.mystash]` | |

- Before any change the original file is copied to `<file>.bak-mystash-<timestamp>`.
- JSON files with comments (VS Code, OpenCode) are read correctly, but comments are not preserved when the
  file is rewritten – the backup keeps them.
- Only the `mystash` entry is added or removed; other servers and settings stay untouched.

## Skills

Skills are short instructions that teach an assistant *when* and *how* to use the stash:

| Skill | Triggers on |
|---|---|
| `mystash-lookup` | "what do we know about…", "check my stash" – search before work |
| `mystash-capture` | "save this to my stash", "remember this" – propose a change, write after approval |
| `mystash-gardener` | "tidy up the stash" – lint and fix in small batches |

They are copied to `~/.claude/skills`, `~/.copilot/skills` and the cross-tool `~/.agents/skills`
(read by Gemini CLI, Antigravity, Codex, OpenCode…). A folder with the same name that you created yourself is
never overwritten. `mystash uninstall` removes only the copies it installed (marked with `.installed-by-mystash`).

## Anything else

```sh
mystash connect stdio     # generic stdio entry
mystash connect http      # URL + headers for HTTP-capable clients
```
The stand-alone bridge (standard-library Python, no install) is also served by every hub:
`curl -s http://<hub>:8800/client/mystash-mcp.py > mystash-mcp.py`.
