# REST API

Base URL `http://127.0.0.1:8800`. Interactive docs: `/docs` (Swagger), `/openapi.json`.
When tokens are enabled send `Authorization: Bearer <token>` (all routes except `/health` and `/client/*`).

| Method & path | Purpose |
|---|---|
| `GET /health` | status: page count, projects, auth on/off, last rebuild |
| `GET /api/guide?project=` | rules (Markdown) |
| `POST /api/search` | `{query, project?, limit?, type?, status?, deep?}` |
| `GET /api/pages?project=&type=&status=&prefix=&limit=` | list pages |
| `GET /api/pages/{path}?section=&full=` | read a page |
| `PUT /api/pages/{path}` | `{content, reason, expected_version?, author?, allow_duplicate_reason?}` create/replace |
| `PATCH /api/pages/{path}` | `{heading, text, reason, author?}` append to a section |
| `POST /api/assets` | multipart: `file`, `description`, `page?`, `path?` |
| `GET /api/assets?project=&query=` · `GET /api/assets/{path}` | list / download images |
| `GET /api/history?path=&limit=` · `POST /api/restore` | history / restore `{path, snapshot}` |
| `GET /api/lint?project=` | health report (JSON) |
| `POST /api/rebuild` | catalog pages + snapshot + search index + website now |
| `GET /api/mcp/tools` · `POST /api/mcp/call` | MCP tools over plain REST (used by the stdio bridge) |
| `GET /client/` · `/client/mystash-mcp.py` · `/client/files/{path}` | bridge and skills for clients |

## Examples

```sh
export MYSTASH_URL=http://127.0.0.1:8800 MYSTASH_TOKEN=   # token only when auth is on
auth() { [ -n "$MYSTASH_TOKEN" ] && echo "Authorization: Bearer $MYSTASH_TOKEN" || echo "X-None: 1"; }

curl -s -H "$(auth)" -H 'Content-Type: application/json' -X POST "$MYSTASH_URL/api/search" \
  -d '{"query":"payment timeout","limit":5}'

curl -s -H "$(auth)" -H 'Content-Type: application/json' -X PATCH \
  "$MYSTASH_URL/api/pages/projects/demo-shop/domains/checkout.md" \
  -d '{"heading":"Rules","text":"- Orders over 500 EUR need a manual review.","reason":"from the support call"}'

curl -s -H "$(auth)" -F file=@screen.png -F description="Checkout – error dialog" \
  -F page=projects/demo-shop/domains/checkout.md "$MYSTASH_URL/api/assets"
```

Python (CI jobs, scripts):
```python
import httpx
hub = httpx.Client(base_url="http://127.0.0.1:8800", headers={"Authorization": "Bearer …"})
hits = hub.post("/api/search", json={"query": "checkout rules"}).json()
page = hub.get(f"/api/pages/{hits[0]['path']}", params={"section": "Rules"}).json()
```
