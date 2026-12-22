---
type: howto
status: verified
summary: Updating myStash, its skills, these docs and the MCP connection with one command, plus rollback.
aliases: [update, upgrade, mystash update, new version]
tags: [mystash, docs]
source: myStash documentation (managed – refreshed by `mystash update`)
---
# Updating myStash

Part of [[shared/mystash/index|myStash docs]].

```sh
mystash update      # download the latest version and refresh everything
mystash --version   # version + git commit
```

What it does:

1. downloads the latest myStash (`uv tool upgrade mystash`) from where it was installed (GitHub, PyPI, local clone),
2. refreshes the skills of every connected assistant,
3. refreshes these docs (`shared/mystash/`) and adds new starter pages – your own pages are never overwritten,
4. migrates the rule pages when tool names change,
5. restarts the hub on the new code and rebuilds the web view,
6. tells you how to reload the tools in each assistant (Antigravity: *Manage MCP servers → Refresh*, others: restart).

The MCP entries in your assistants stay the same (`mystash mcp`), so nothing has to be reconnected.

| Situation | What to do |
|---|---|
| `update` is an unknown command (first versions) | run the install command from the README again |
| installed from a local clone | `git pull` in the clone, then `mystash update` |
| Windows | finishes in a new PowerShell window – close your AI apps first |
| team stash | update the host first, then every teammate |
| something broke | `uv tool install --reinstall git+https://github.com/razzyrip/mystash@<commit>` then `mystash update --no-upgrade` |
