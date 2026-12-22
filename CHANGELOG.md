# Changelog

## 0.1.0 – unreleased
First public release.
- Markdown knowledge base with MCP (12 `stash_*` tools) and REST API; write validation, duplicate guard,
  secret filter, change log, snapshots and restore.
- Guided installer (`install.sh` / `install.ps1` → `mystash install`) in English and Czech: autostart service
  (macOS, Linux, Windows), start on demand, automatic setup of Claude Code, Claude Desktop, GitHub Copilot (CLI,
  VS Code, JetBrains), Gemini CLI, Antigravity, Cursor, Windsurf, OpenCode and Codex; skills; `doctor`, `uninstall`.
- Support page with GitHub Sponsors and bank-transfer QR codes (CZK, EUR); graph screenshot in the README.
- `mystash update` (download + refresh skills, rules and service), `mystash --version` with the git commit.
- Team mode: `--server`, `--join`, per-person tokens.
- Optional qmd hybrid search and Quartz website with an interactive graph.
