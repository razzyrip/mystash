#!/usr/bin/env python3
"""mystash-mcp – stdio MCP bridge to a myStash hub.

AI clients start this as a local (stdio) MCP server; it forwards the `stash_*` tools to the hub's REST
endpoints `/api/mcp/*`. Useful for clients that only speak stdio (e.g. Claude Desktop), for reaching a
remote team hub through proxies that break streaming HTTP, and – via `mystash mcp` – for starting the
local hub automatically when it is not running.

Standard library only (Python 3.9+), so the file also works stand-alone:
  curl -s http://<hub>:8800/client/mystash-mcp.py > mystash-mcp.py
Variables: MYSTASH_URL (default http://127.0.0.1:8800), MYSTASH_TOKEN (optional Bearer token)
Test:      python3 mystash-mcp.py --check
"""
import json
import os
import sys
import urllib.error
import urllib.request

URL = os.environ.get("MYSTASH_URL", "http://127.0.0.1:8800").rstrip("/")
TOKEN = os.environ.get("MYSTASH_TOKEN", "").strip()
TIMEOUT = float(os.environ.get("MYSTASH_TIMEOUT", "120"))
DEFAULT_PROTOCOL = "2025-03-26"
# Optional hook set by `mystash mcp`: called once when the hub is unreachable, should (re)start it.
ON_DOWN = globals().get("ON_DOWN")
# Local hub → never go through an HTTP proxy. Remote hub → respect the system proxy settings.
_LOCAL = any(h in URL for h in ("://127.0.0.1", "://localhost", "://[::1]"))
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({})) if _LOCAL else urllib.request.build_opener()
_tools_cache = None


def _http(method, path, body=None, retry=True):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(URL + path, data=data, method=method)
    req.add_header("Accept", "application/json")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    if TOKEN:
        req.add_header("Authorization", "Bearer " + TOKEN)
    try:
        with _OPENER.open(req, timeout=TIMEOUT) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:500]
        raise RuntimeError("myStash %s %s -> HTTP %s: %s" % (method, path, e.code, detail))
    except (urllib.error.URLError, ConnectionError, TimeoutError) as e:
        if retry and ON_DOWN and ON_DOWN():
            return _http(method, path, body, retry=False)
        reason = getattr(e, "reason", e)
        raise RuntimeError("myStash is not reachable at %s (%s). Start it with `mystash up` "
                           "or check it with `mystash doctor`." % (URL, reason))


def _tools():
    global _tools_cache
    if _tools_cache is None:
        _tools_cache = _http("GET", "/api/mcp/tools")
    return _tools_cache


def _handle(msg):
    method = msg.get("method")
    params = msg.get("params") or {}
    if method == "initialize":
        try:
            instructions = _tools().get("instructions", "")
        except RuntimeError as e:
            instructions = str(e)
        return {
            "protocolVersion": params.get("protocolVersion") or DEFAULT_PROTOCOL,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "mystash", "version": "bridge-1"},
            "instructions": instructions,
        }
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": _tools()["tools"]}
    if method == "tools/call":
        try:
            return _http("POST", "/api/mcp/call",
                         {"name": params.get("name"), "arguments": params.get("arguments") or {}})
        except RuntimeError as e:
            return {"content": [{"type": "text", "text": str(e)}], "isError": True}
    if method in ("resources/list", "resources/templates/list"):
        return {"resources": [], "resourceTemplates": []}
    if method == "prompts/list":
        return {"prompts": []}
    raise LookupError(method)


def _send(obj):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _utf8_stdio():
    """MCP stdio is UTF-8 by spec; Windows pipes default to the ANSI code page otherwise."""
    for stream in (sys.stdin, sys.stdout):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def serve():
    _utf8_stdio()
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            _send({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}})
            continue
        if "id" not in msg:  # notifications (initialized, cancelled…)
            continue
        try:
            _send({"jsonrpc": "2.0", "id": msg["id"], "result": _handle(msg)})
        except LookupError:
            _send({"jsonrpc": "2.0", "id": msg["id"],
                   "error": {"code": -32601, "message": "Method not found: %s" % msg.get("method")}})
        except Exception as e:  # noqa: BLE001 – report to the client, the bridge must not die
            _send({"jsonrpc": "2.0", "id": msg["id"], "error": {"code": -32603, "message": str(e)}})


def check():
    health = _http("GET", "/health")
    names = [t["name"] for t in _tools()["tools"]]
    print("OK %s – %s pages, auth=%s" % (URL, health.get("pages"), health.get("auth")))
    print("tools: " + ", ".join(names))
    return 0


if __name__ == "__main__":
    if "--check" in sys.argv[1:]:
        try:
            sys.exit(check())
        except RuntimeError as e:
            print("ERROR: %s" % e, file=sys.stderr)
            sys.exit(1)
    serve()
