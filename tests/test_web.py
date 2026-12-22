from starlette.testclient import TestClient

from mystash.config import Settings
from mystash.web import create_web


def test_graph_page_attachments_and_sidebar_link(tmp_path):
    s = Settings()
    s.home = tmp_path
    (tmp_path / "public").mkdir()
    (tmp_path / "public" / "index.html").write_text("<html><body><p>stash</p></body></html>")
    page = tmp_path / "content" / "projects" / "shop" / "gallery.md"
    page.parent.mkdir(parents=True)
    page.write_text("![[projects/shop/attachments/a.png]]\n![caption](img/b.webp)\n![[a.png|200]]\n![x](https://x/c.png)\n[[Link]]\n")
    c = TestClient(create_web(s))

    assert "ForceGraph" in c.get("/graph").text
    assert c.get("/graph/force-graph.min.js").status_code == 200
    assert c.get("/graph/attachments.json").json() == {
        "projects/shop/gallery.md": ["a.png", "img/b.webp", "projects/shop/attachments/a.png"]}
    assert "mystash-graph-embed" in c.get("/").text
    assert "/graph/refresh.js" in c.get("/").text
    assert "Reload" in c.get("/graph/refresh.js").text


def test_recent_changes_merges_logs_newest_first(tmp_path):
    from mystash.web import recent_changes
    c = tmp_path / "content"
    (c / "projects" / "shop").mkdir(parents=True)
    (c / "log.md").write_text("# Log\n\n## [2026-11-30] update | [[shared/guide]]\n- typo (Dave (via Claude))\n")
    (c / "projects" / "shop" / "log.md").write_text(
        "## [2026-12-01] append | [[projects/shop/domains/checkout]]\n- rule R1 (Bob)\n"
        "\n## [2026-12-01 14:45] create | [[projects/shop/ga/_index]]\n- new hub page (Carol)\n")
    items = recent_changes(c)
    assert [(i["title"], i["time"], i["author"]) for i in items] == [
        ("_index", "14:45", "Carol"), ("checkout", "", "Bob"), ("guide", "", "Dave (via Claude)")]
    assert items[2]["text"] == "typo" and items[0]["page"] == "projects/shop/ga/_index"


def test_status_reports_rebuild_countdown_and_snapshot(tmp_path):
    import time
    from mystash.history import History
    from mystash.rebuild import Rebuilder
    from mystash.state import write_state
    s = Settings()
    s.home = tmp_path
    (tmp_path / "public").mkdir()
    (tmp_path / "public" / "index.html").write_text("<html><body></body></html>")
    (tmp_path / "content").mkdir()
    rb = Rebuilder(History(tmp_path / "h.git", tmp_path / "content"), "missing-qmd", "", 60, s.state_dir)
    rb.schedule("update x")
    write_state(s.state_dir, "snapshot", {"last_at": time.time() - 100, "interval_s": 900})
    c = TestClient(create_web(s))
    j = c.get("/graph/status.json").json()
    assert j["rebuild"]["phase"] == "waiting" and j["rebuild"]["due_at"] > j["now"]
    assert j["snapshot"]["interval_s"] == 900
    rb._timer.cancel()
    rb.run()
    j = c.get("/graph/status.json").json()
    assert j["rebuild"]["phase"] == "idle" and j["rebuild"]["finished_at"] and j["rebuild"]["due_at"] is None
    assert "__mystashStatus" in c.get("/graph/status.js").text
    assert "/graph/status.js" in c.get("/").text


def test_metrics_endpoint_capacity_and_monitor_on_index(tmp_path):
    from mystash.metrics import parse_qmd_status
    from mystash.state import write_state
    s = Settings()
    s.home = tmp_path
    (tmp_path / "public").mkdir()
    (tmp_path / "public" / "index.html").write_text("<html><body></body></html>")
    for rel in ("projects/a/x.md", "projects/a/y.md", "projects/b/z.md", "shared/s.md", ".obsidian/n.md"):
        (tmp_path / "content" / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / "content" / rel).write_text("# x\n")
    qmd = parse_qmd_status("Documents\n  Total:    277 files indexed\n  Vectors:  885 embedded\n")
    assert qmd == {"docs": 277, "vectors": 885}
    write_state(s.state_dir, "rebuild", {"last_duration_s": 36, "qmd": qmd})
    write_state(s.state_dir, "metrics", {"bucket_s": 300, "buckets": [{"t": 0, "search": 3}]})
    c = TestClient(create_web(s))
    j = c.get("/graph/metrics.json").json()
    cap = {x["key"]: x for x in j["capacity"]}
    assert cap["pages"]["value"] == 4 and cap["project_pages"]["value"] == 2 and cap["project_pages"]["detail"] == "a"
    assert cap["qmd_chunks"]["pct"] == 0.9 and cap["rebuild_s"]["pct"] == 20.0
    assert j["buckets"] == [{"t": 0, "search": 3}]
    assert "/graph/monitor.js" in c.get("/").text
    assert "__mystashMonitor" in c.get("/graph/monitor.js").text
