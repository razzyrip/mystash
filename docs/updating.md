# Updating myStash

## The short version

```sh
mystash update
```

Then reload the tools in your AI assistants (the command lists how for each one – e.g. Antigravity:
*Manage MCP servers → Refresh*, Claude Code / Codex / OpenCode: restart).

`mystash --version` shows the installed version and, for installs from GitHub, the commit (`0.1.0 (abc1234)`).

## What `mystash update` does

1. **Downloads the latest myStash** with `uv tool upgrade mystash --reinstall` – from the same place it was
   installed from (GitHub, PyPI or your local clone). Behind a corporate proxy it retries with the system
   certificate store.
2. **Continues in the new version**, which then:
   - refreshes the skills of every connected assistant (`mystash-capture`, `mystash-lookup`, `mystash-gardener`),
   - adds new starter files to your stash (never overwrites your pages),
   - migrates the rule pages (`AGENTS.md`, `shared/glossary.md`) when tool names change,
   - rewrites the autostart definition and restarts the hub on the new code,
   - prints `myStash updated: old → new` and how to reload the tools.

Your notes, history, settings, tokens and the MCP entries in your assistants stay as they are.

Only refresh skills, rules and the service (no download): `mystash update --no-upgrade`.

## Special cases

| Situation | What to do |
|---|---|
| `mystash update` says *unknown command* (very first versions) | run the install command from the README again – it updates and keeps your stash: `curl -LsSf https://raw.githubusercontent.com/razzyrip/mystash/main/install.sh \| sh -s -- --yes --clients <your assistants>` |
| Installed from a local clone | `git -C <clone> pull`, then `mystash update` (it reinstalls from the clone) |
| Windows | `mystash update` stops the hub and finishes in a new PowerShell window, because Windows cannot replace a running program. Close your AI apps first. |
| Team stash | update the **host** first (`mystash update` there), then each teammate runs `mystash update` – their bridge is tiny, but the skills come with it |
| Something broke after an update | go back to a known commit: `uv tool install --reinstall git+https://github.com/razzyrip/mystash@<commit>` then `mystash update --no-upgrade` |

## For AI agents: how to update myStash for the user

1. Run `mystash update` (not interactive, safe to run). If the command is unknown, run the README install command
   with `--yes --clients <the assistants listed by mystash doctor>`.
2. Run `mystash doctor` – the hub must be running and the assistants connected; `mystash --version` shows the commit.
3. Tell the user to reload the tools (you cannot do it for yourself): Antigravity *Manage MCP servers → Refresh*,
   other assistants: restart. After reloading, the tools are named `stash_*`.
