# Team setup

myStash is local-only by default (`127.0.0.1`). For a team, one machine hosts the stash and everybody
connects their assistants to it.

## 1. Host

On an always-on machine (a small server, a VM, a spare Mac mini):

```sh
curl -LsSf https://raw.githubusercontent.com/razzyrip/mystash/main/install.sh | sh -s -- --server
```

This does everything the personal setup does, plus:

- binds the hub and web to the network (`MYSTASH_HOST=0.0.0.0` in `~/myStash/mystash.env`),
- turns authentication on and prints **your admin token** (stored in `~/myStash/tokens.yaml`, mode 600).

Create one token per person – the name appears in the change log (`log.md`) and in `updated_by`:

```sh
mystash add-token "Alice Smith"
```

Revoke a token by deleting its line from `tokens.yaml` (the hub reloads it automatically).

> ⚠️ Without `tokens.yaml` a network-bound hub accepts anyone. `mystash` logs a warning on start and
> `mystash doctor` reports it.

## 2. Teammates

```sh
curl -LsSf https://raw.githubusercontent.com/razzyrip/mystash/main/install.sh \
  | sh -s -- --join http://stash.example.com:8800 --token <their-token>
```

(Windows: run `install.ps1` the same way, then `mystash install --join … --token …`.)
No local server runs; the assistants talk to the team hub through `mystash mcp`.

## 3. Network and HTTPS

| Port | What | Expose? |
|---|---|---|
| 8800 | hub: MCP, REST API, `/docs` | yes – to the team |
| 8080 | web viewer + graph (read-only) | optional |
| 8181 | qmd search | **no** – localhost only |

Inside a trusted LAN plain HTTP works. Anywhere else put a reverse proxy with TLS in front (Caddy example):

```
stash.example.com {
    reverse_proxy /api/* 127.0.0.1:8800
    reverse_proxy /mcp* 127.0.0.1:8800
    reverse_proxy /client/* 127.0.0.1:8800
    reverse_proxy /health 127.0.0.1:8800
    reverse_proxy 127.0.0.1:8080
}
```

## 4. Backups

Everything worth keeping is in the stash folder:

- `content/` – the knowledge (plain files; any backup tool works),
- `history.git` – snapshots of `content/` after every write and every 15 minutes,
- `tokens.yaml`, `mystash.env` – access and configuration.

A simple off-site backup: push `content/` to a private Git repository on a schedule, or include the
folder in your normal machine backup. Restore = copy the files back and run `mystash rebuild`.
