import json
import pytest
from fastapi.testclient import TestClient

from mystash.config import Settings
from mystash.main import create_app

PAGE = "---\ntype: domain\nstatus: draft\nsummary: Rules of the online shop checkout.\nsource: test\n---\n# Checkout\n\nPaying for the shopping cart.\n"


def _settings(tmp_path):
    s = Settings()
    s.home = tmp_path
    s.qmd_bin = "qmd-missing"
    s.qmd_url = "http://127.0.0.1:9"  # unreachable → fallback to built-in search
    s.rebuild_delay_s = 3600
    s.host = "0.0.0.0"  # TestClient sends Host: testserver; loopback protection is tested separately
    return s


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(_settings(tmp_path))) as c:
        yield c


def test_rest_roundtrip(client):
    r = client.put("/api/pages/projects/shop/domains/checkout.md",
                   json={"content": PAGE, "reason": "test", "author": "Bob"})
    assert r.status_code == 200, r.text
    v = client.get("/api/pages/checkout").json()["version"]
    r = client.patch("/api/pages/checkout", json={"heading": "Rules", "text": "- R1", "reason": "t"})
    assert r.status_code == 200
    stale = client.put("/api/pages/projects/shop/domains/checkout.md",
                       json={"content": PAGE, "reason": "t", "expected_version": v})
    assert stale.status_code == 409
    hits = client.post("/api/search", json={"query": "shopping cart", "project": "shop"}).json()
    assert hits[0]["path"] == "projects/shop/domains/checkout.md"
    assert client.put("/api/pages/../x.md", json={"content": PAGE, "reason": "t"}).status_code in (400, 404)
    up = client.post("/api/assets", files={"file": ("s.png", b"\x89PNG", "image/png")},
                     data={"description": "checkout screenshot", "page": "projects/shop/domains/checkout.md"})
    assert up.json()["path"] == "projects/shop/attachments/s.png"
    assert client.get("/api/assets/s.png").content == b"\x89PNG"


def test_mcp_endpoint_lists_tools(client):
    headers = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
    r = client.post("/mcp", headers=headers, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}})
    if r.status_code in (307, 308):
        r = client.post("/mcp/", headers=headers,
                        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}})
    assert r.status_code == 200, r.text
    names = {t["name"] for t in r.json()["result"]["tools"]}
    assert {"stash_guide", "stash_search", "stash_read", "stash_write_page", "stash_append_section"} <= names


def test_auth_with_tokens(tmp_path):
    s = _settings(tmp_path)
    (tmp_path / "tokens.yaml").write_text("tokens:\n  secret-token-1: Alice\n")
    with TestClient(create_app(s)) as c:
        assert c.get("/health").status_code == 200
        assert c.get("/api/pages").status_code == 401
        ok = c.put("/api/pages/projects/shop/a.md", headers={"Authorization": "Bearer secret-token-1"},
                   json={"content": PAGE, "reason": "t", "author": "impostor"})
        assert ok.status_code == 200
        page = c.get("/api/pages/projects/shop/a.md", headers={"Authorization": "Bearer secret-token-1"}).json()
        assert page["frontmatter"]["updated_by"] == "Alice"


def _load_bridge():
    import importlib.util
    from mystash.main import BRIDGE_FILE
    spec = importlib.util.spec_from_file_location("mystash_bridge", BRIDGE_FILE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_stdio_bridge_over_rest(client, monkeypatch):
    assert client.get("/client/mystash-mcp.py").text.startswith("#!/usr/bin/env python3")
    bridge = _load_bridge()

    def fake_http(method, path, body=None, retry=True):
        r = client.request(method, path, json=body)
        assert r.status_code == 200, r.text
        return r.json()

    monkeypatch.setattr(bridge, "_http", fake_http)
    init = bridge._handle({"method": "initialize", "params": {"protocolVersion": "2025-06-18"}})
    assert init["protocolVersion"] == "2025-06-18" and "stash_guide" in init["instructions"]
    names = {t["name"] for t in bridge._handle({"method": "tools/list"})["tools"]}
    assert {"stash_search", "stash_write_page"} <= names
    w = bridge._handle({"method": "tools/call", "params": {"name": "stash_write_page", "arguments": {
        "path": "projects/shop/domains/checkout.md", "content": PAGE, "reason": "bridge"}}})
    assert not w["isError"], w
    hits = bridge._handle({"method": "tools/call", "params": {
        "name": "stash_search", "arguments": {"query": "shopping cart", "project": "shop"}}})
    assert "checkout.md" in json.dumps(hits)
    bad = bridge._handle({"method": "tools/call", "params": {"name": "stash_read", "arguments": {"path": "nope"}}})
    assert bad["isError"]


def test_client_catalog_and_downloads(client):
    import base64
    cat = client.get("/client/").json()
    names = {s["name"]: s for s in cat["skills"]}
    assert {"mystash-capture", "mystash-lookup", "mystash-gardener"} <= set(names)
    assert names["mystash-lookup"]["files"] == ["skills/mystash-lookup/SKILL.md"] and names["mystash-lookup"]["description"]
    assert cat["agents"] == [] and cat["mcp"] == "/mcp"
    f = cat["skills"][0]["files"][0]
    assert base64.b64decode(client.get(f"/client/files/{f}?b64=1").text).startswith(b"---")
    assert client.get("/client/files/mystash/config.py").status_code == 400
    assert client.get("/client/files/skills/../config.py").status_code in (400, 404)


def test_mcp_rejects_foreign_host_when_local_only(tmp_path):
    s = _settings(tmp_path)
    s.host = "127.0.0.1"
    headers = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
    with TestClient(create_app(s), base_url="http://127.0.0.1:8800") as c:
        assert c.post("/mcp/", headers=headers, json=body).status_code == 200
        evil = c.post("/mcp/", headers={**headers, "Host": "evil.example:8800"}, json=body)
        assert evil.status_code == 421


def test_metrics_count_calls_by_kind_and_persist(tmp_path):
    from mystash.state import read_state
    app = create_app(_settings(tmp_path))
    hub = app.hub
    with TestClient(app) as c:
        c.put("/api/pages/projects/shop/domains/checkout.md", json={"content": PAGE, "reason": "t"})
        c.post("/api/search", json={"query": "checkout"})
        c.get("/api/pages/checkout")
        c.get("/api/pages/missing-page")
        hub.rebuilder.on_done(12.5)
        snap = hub.metrics.snapshot()
    # sum all buckets – the calls may straddle a 5-minute bucket boundary
    total = lambda buckets, k: sum(x.get(k, 0) for x in buckets)  # noqa: E731
    b = snap["buckets"]
    assert tuple(total(b, k) for k in ("write", "search", "read", "errors")) == (1, 1, 2, 1)
    assert (total(b, "rebuilds"), total(b, "rebuild_s")) == (1, 12.5)
    assert total(read_state(tmp_path / "state", "metrics")["buckets"], "read") == 2  # flushed on shutdown


def test_bridge_speaks_utf8_over_stdio(tmp_path):
    """Non-ASCII content must survive the stdio bridge on every OS (Windows pipes default to cp1252)."""
    import os
    import subprocess
    import sys
    from mystash.main import BRIDGE_FILE
    env = {**os.environ, "MYSTASH_URL": "http://127.0.0.1:9", "PYTHONIOENCODING": "cp1252"}
    msg = '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"Łódź-ř"}}\n'
    out = subprocess.run([sys.executable, str(BRIDGE_FILE)], input=msg.encode("utf-8"), capture_output=True,
                         env=env, timeout=30).stdout.decode("utf-8")
    assert json.loads(out)["result"]["protocolVersion"] == "Łódź-ř"
