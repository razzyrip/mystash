---
type: howto
status: verified
summary: Sharing one stash in a team – hosting, joining, and the options for creating, using and revoking access tokens.
aliases: [team, tokens, access token, add-token, team stash, authentication, join]
tags: [mystash, docs, team]
source: myStash documentation (managed – refreshed by `mystash update`)
---
# Team stash and access tokens

Part of [[shared/mystash/index|myStash docs]]. By default myStash listens only on `127.0.0.1` and needs no
token. For a team, one always-on machine hosts the stash and everyone connects their assistants to it.

## Host

```sh
mystash install --server     # network mode (MYSTASH_HOST=0.0.0.0), tokens on, prints YOUR admin token
```

## Options for creating tokens

| How | When |
|---|---|
| `mystash add-token "Alice Smith"` | the usual way – one token per person; prints it once |
| `mystash install --server` | creates the first (admin) token automatically |
| edit `~/myStash/tokens.yaml` by hand | bulk setup or your own token format – any long random string works, e.g. `python3 -c "import secrets; print(secrets.token_urlsafe(24))"` |

`tokens.yaml` (file mode 600, reloaded automatically – no restart):

```yaml
tokens:
  <random-token-for-alice>: Alice Smith
  <random-token-for-bob>: Bob Jones
```

- The **name** is the author in `log.md` and `updated_by` – that is why every person gets their own token.
- As soon as `tokens.yaml` exists, authentication is on – also on a local-only stash.
- **Revoke**: delete the line. **Rotate**: add a new token, hand it over, delete the old one.
- Never put tokens into pages – the stash rejects content that looks like a secret.

## Teammates

```sh
mystash install --join https://stash.example.com:8800 --token <their-token>
```

No local server runs; the assistants talk to the team hub through `mystash mcp`
(`MYSTASH_URL` + `MYSTASH_TOKEN` in the client entry – see [[shared/mystash/connect-mcp]]).
HTTP clients send `Authorization: Bearer <token>`.

## Network

| Port | What | Expose? |
|---|---|---|
| 8800 | hub: MCP, REST API, `/docs` | yes – to the team |
| 8080 | this web view + graph (read-only) | optional |
| 8181 | qmd search | no – localhost only |

Outside a trusted LAN put a reverse proxy with TLS (e.g. Caddy) in front. Without tokens a network-bound
hub accepts anyone – `mystash doctor` warns about it.
