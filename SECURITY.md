# Security

## Reporting a vulnerability
Please **do not open a public issue**. Use GitHub's private
[security advisory form](https://github.com/razzyrip/mystash/security/advisories/new).
You will get an answer within 7 days.

## Security model in short
- Local mode (default) binds to `127.0.0.1`; `/mcp` checks `Host`/`Origin` against DNS-rebinding attacks.
- Network mode (`--server`) requires tokens (`tokens.yaml`, mode 600, constant-time comparison). Without tokens the
  hub warns loudly. Use HTTPS (reverse proxy) outside a trusted LAN.
- Every write is validated: no path traversal, no hidden folders, content that looks like a secret is rejected.
- Everything is logged (`log.md`) and versioned (`history.git`).
- The installer only edits the `mystash` entry of AI-client configs and backs every file up first.
- Treat the stash as readable by every AI assistant you connect: do not store secrets in it.
