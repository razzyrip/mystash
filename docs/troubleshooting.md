# Troubleshooting

Start with:
```sh
mystash doctor
```
It checks Python, the stash folder, the hub, autostart, connected assistants and optional extras, and tells you
the fix for each problem.

| Problem | Fix |
|---|---|
| Assistant says the `mystash` server failed / disconnected | `mystash doctor`; then `mystash logs`. Restart the assistant after installing. |
| `mystash: command not found` | open a new terminal (the installer added `~/.local/bin` to PATH) or run `uv tool update-shell` |
| Port 8800/8080 already used | the installer picks a free port automatically; otherwise set `MYSTASH_PORT` / `MYSTASH_WEB_PORT` in `~/myStash/mystash.env`, then `mystash restart` (assistants read the port from the same file) |
| Install fails with a certificate error (company network) | the installer retries with your system certificates; if it still fails set `SSL_CERT_FILE` to your company CA bundle |
| `401 Missing or invalid token` | tokens are on – use `mystash install --join <url> --token <token>` or ask the admin for a token |
| `421 Invalid Host header` on `/mcp` | local mode accepts only `127.0.0.1`/`localhost`; add other names to `MYSTASH_ALLOWED_HOSTS` |
| Write rejected: "similar page already exists" | extend the suggested page (`stash_append_section`) or pass `allow_duplicate_reason` |
| Website shows "not generated yet" | `mystash setup --web` (needs Node.js 20+) |
| Search finds only exact words | `mystash setup --search` installs qmd semantic search |
| A change went wrong | ask the assistant: *"restore checkout.md to yesterday's version"* (`stash_history` + `stash_restore`) |

## Service commands

| | macOS | Linux | Windows |
|---|---|---|---|
| service | `~/Library/LaunchAgents/io.mystash.hub.plist` | `~/.config/systemd/user/mystash.service` | `Startup\myStash.vbs` |
| log | `~/myStash/logs/mystash.log` | `journalctl --user -u mystash` + log file | `~/myStash/logs/mystash.log` |

On Linux the user service starts at login. To keep it running without a login session (server):
`loginctl enable-linger $USER`.

## Start over

```sh
mystash uninstall          # assistants disconnected, autostart removed – knowledge kept
uv tool uninstall mystash  # remove the program
rm -rf ~/myStash           # ONLY if you also want to delete your knowledge
```
