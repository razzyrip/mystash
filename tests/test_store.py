import shutil

import pytest

from mystash.store import ConflictError, StashError, StashStore

PAGE = "---\ntype: domain\nstatus: draft\n---\n# Checkout\n\n## Rules\n- A\n\n## Open questions\n- Q1\n"


@pytest.fixture
def store(tmp_path):
    (tmp_path / "projects" / "shop").mkdir(parents=True)
    (tmp_path / "projects" / "shop" / "log.md").write_text("# log\n")
    (tmp_path / "log.md").write_text("# log\n")
    return StashStore(tmp_path)


def test_write_read_and_log(store):
    res = store.write("projects/shop/domains/checkout.md", PAGE, "Bob", "new domain")
    assert res["created"]
    page = store.read("checkout")
    assert page["path"] == "projects/shop/domains/checkout.md"
    assert page["frontmatter"]["updated_by"] == "Bob"
    log = (store.root / "projects/shop/log.md").read_text()
    assert "create | [[projects/shop/domains/checkout]]" in log and "new domain (Bob)" in log


@pytest.mark.parametrize("bad", ["../x.md", "/../etc/passwd", "a/../../x.md", ".obsidian/app.md"])
def test_rejects_unsafe_paths(store, bad):
    with pytest.raises(StashError):
        store.write(bad, PAGE, "x", "y")


def test_new_page_requires_type(store):
    with pytest.raises(StashError, match="frontmatter"):
        store.write("projects/shop/x.md", "# no frontmatter\n", "x", "y")
    with pytest.raises(StashError, match="type"):
        store.write("projects/shop/x.md", "---\nstatus: draft\n---\n# x\n", "x", "y")


def test_rejects_secrets(store):
    with pytest.raises(StashError, match="sensitive"):
        store.write("projects/shop/x.md", PAGE + "\npassword: Secret123\n", "x", "y")
    store.write("projects/shop/loc.md", PAGE + "\n| `password`: `//*[@resource-id='pwd']` |\n", "x", "y")


def test_optimistic_lock(store):
    store.write("projects/shop/c.md", PAGE, "a", "r")
    v = store.read("projects/shop/c.md")["version"]
    store.write("projects/shop/c.md", PAGE.replace("- A", "- B"), "b", "r", expected_version=v)
    with pytest.raises(ConflictError):
        store.write("projects/shop/c.md", PAGE, "a", "r", expected_version=v)


def test_append_section_existing_and_new(store):
    store.write("projects/shop/c.md", PAGE, "a", "r")
    store.append_section("projects/shop/c.md", "Rules", "- B", "a", "r")
    store.append_section("projects/shop/c.md", "Sources", "- tester 2026-12-01", "a", "r")
    text = store.read("projects/shop/c.md")["content"]
    assert text.index("- A") < text.index("- B") < text.index("## Open questions")
    assert text.rstrip().endswith("## Sources\n\n- tester 2026-12-01")


def test_assets_default_folder_and_ambiguity(store):
    store.write("projects/shop/screens/Home.md", PAGE, "a", "r")
    res = store.save_asset("home.png", b"\x89PNG", "a", "Home screen", page="projects/shop/screens/Home.md")
    assert res["path"] == "projects/shop/attachments/home.png"
    assert res["embed"] == "![[projects/shop/attachments/home.png]]"
    assert store.get_asset("home.png")[1] == b"\x89PNG"
    assert store.list_assets(query="home screen")[0]["description"] == "Home screen"
    store.save_asset("projects/shop/other/home.png", b"x", "a", "other")
    with pytest.raises(StashError, match="ambiguous"):
        store.get_asset("home.png")
    with pytest.raises(StashError, match="description"):
        store.save_asset("x.png", b"x", "a", " ")
    with pytest.raises(StashError, match="Unsupported"):
        store.save_asset("x.exe", b"x", "a", "d")


@pytest.mark.skipif(not shutil.which("git"), reason="git is not available")
def test_history_snapshot_and_restore(tmp_path, store):
    from mystash.history import History

    h = History(tmp_path.parent / (tmp_path.name + "-hist.git"), store.root)
    store.write("projects/shop/c.md", PAGE, "a", "r")
    first = h.snapshot("v1")
    store.write("projects/shop/c.md", PAGE.replace("- A", "- CHANGED"), "a", "r")
    h.snapshot("v2")
    assert h.snapshot("nothing") is None
    assert [e["message"] for e in h.log("projects/shop/c.md")] == ["v2", "v1"]
    h.restore(store, "projects/shop/c.md", first, "admin")
    assert "- A" in store.read("projects/shop/c.md")["content"]


def test_default_rules_block_nothing(store):
    store.write("projects/shop/runs/r1.md", PAGE, "x", "y")


@pytest.mark.parametrize("path,content", [
    ("projects/shop/ga/runs/view_screen/2026-12-18-android.md", PAGE),
    ("projects/shop/ga/reviews/detail/forum.md", PAGE),
    ("projects/shop/ga/report.md", PAGE.replace("type: domain", "type: test-run")),
])
def test_config_blocks_paths_and_types(store, path, content):
    (store.root / ".mystash").mkdir(parents=True, exist_ok=True)
    (store.root / ".mystash" / "config.yaml").write_text(
        "blocked_dirs: [runs, reviews]\nblocked_types: [test-run]\nblocked_hint: Keep reports in CI.\n")
    with pytest.raises(StashError, match="Keep reports in CI"):
        store.write(path, content, "x", "y")


def test_existing_run_report_can_still_be_updated(store):
    (store.root / ".mystash").mkdir(parents=True, exist_ok=True)
    (store.root / ".mystash" / "config.yaml").write_text("blocked_dirs: [runs]\n")
    p = store.root / "projects/shop/ga/runs/old.md"
    p.parent.mkdir(parents=True)
    p.write_text(PAGE)
    store.write("projects/shop/ga/runs/old.md", PAGE + "\n- added\n", "x", "y")
