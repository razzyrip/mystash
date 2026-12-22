"""Data quality: search (exact match, meta pages), reading by section, write rules, duplicates, lint."""
import pytest

from mystash.config import Settings
from mystash.hub import Hub
from mystash.store import StashError

FILLER = " ".join(f"line{i} locator button view" for i in range(400))


def page(type_="screen", title="X", summary="Main app screen after login.", aliases="", body="",
         status="verified"):
    al = f"aliases: [{aliases}]\n" if aliases else ""
    return (f"---\ntype: {type_}\nstatus: {status}\nsummary: {summary}\nsource: test 2026-12-01\n{al}---\n"
            f"# {title}\n\n{body}\n")


@pytest.fixture
def hub(tmp_path):
    s = Settings()
    s.home = tmp_path
    s.qmd_bin = "qmd-missing"
    s.qmd_url = "http://127.0.0.1:9"
    s.rebuild_delay_s = 3600
    (s.content / ".mystash").mkdir(parents=True)
    (s.content / ".mystash" / "config.yaml").write_text("extra_page_types:\n  screen: app screen\n")
    h = Hub(s)
    h.catalog.ttl_s = 0  # tests also write directly via the store
    w = h.store.write
    w("projects/shop/screens/HomeScreen.md",
      page(title="HomeScreen", body="## Elements\n\n- button Buy\n\n## Navigation\n\n- [[SignupScreen]]"),
      "t", "t")
    w("projects/shop/screens/SignupScreen.md",
      page(title="SignupScreen", aliases="signup, Registration",
           summary="Signup form for a new customer.", body="Form. [[HomeScreen]]"), "t", "t")
    w("projects/shop/findings/home-old.md",
      page("finding", "Old finding HomeScreen", status="obsolete", body="HomeScreen previously [[HomeScreen]]"),
      "t", "t")
    (s.content / "projects/shop/log.md").write_text("# log\nHomeScreen HomeScreen HomeScreen signup\n")
    return h


def test_search_exact_name_and_alias_first_meta_hidden(hub):
    res = hub.search("HomeScreen", "shop")
    assert res[0]["path"].endswith("HomeScreen.md")
    assert res[0]["summary"] and res[0]["type"] == "screen"
    paths = [r["path"] for r in res]
    assert not any(p.endswith("log.md") or "home-old" in p for p in paths)
    assert hub.search("signup", "shop")[0]["path"].endswith("SignupScreen.md")
    assert hub.search("HomeScreen", "shop", status="obsolete")[0]["path"].endswith("home-old.md")
    assert all(r["type"] == "finding" for r in hub.search("HomeScreen", "shop", type="finding"))


def test_read_section_outline_and_backlinks(hub):
    r = hub.read("HomeScreen", section="Elements")
    assert r["content"].startswith("## Elements") and "Navigation" not in r["content"]
    assert {b["path"] for b in r["backlinks"]} >= {"projects/shop/screens/SignupScreen.md"}
    assert r["links"][0]["path"].endswith("SignupScreen.md")
    with pytest.raises(StashError, match="Section"):
        hub.read("HomeScreen", section="Missing")
    hub.store.write("projects/shop/screens/Big.md", page(title="Big", body=f"## A\n\n{FILLER}\n\n## B\n\nend"),
                    "t", "t")
    small = hub.read("Big", full=False)
    assert small["content"] is None and [o["heading"] for o in small["outline"]] == ["Big", "A", "B"]
    assert hub.read("Big")["content"]  # REST default is full=True


def test_new_page_rules_and_duplicate_guard(hub):
    with pytest.raises(StashError) as e:
        hub.write("projects/shop/x/New.md", "---\ntype: something\n---\n# New\n", "t")
    msg = str(e.value)
    assert "`type`" in msg and "summary" in msg and "source" in msg and "link" in msg
    with pytest.raises(StashError, match="similar page"):
        hub.write("projects/shop/findings/Signup.md",
                  page("finding", "Signup", summary="Notes on customer signup.", body="[[HomeScreen]]"), "t")
    ok = hub.write("projects/shop/findings/Signup.md",
                   page("finding", "Signup", summary="Notes on customer signup.", body="[[HomeScreen]]"),
                   "t", allow_duplicate_reason="finding, not a screen")
    assert ok["created"]
    legacy = hub.write("projects/shop/screens/HomeScreen.md", "---\ntype: widget\n---\n# HomeScreen\n", "t")
    assert any("summary" in w for w in legacy["warnings"]) and any("widget" in w for w in legacy["warnings"])


def test_append_skips_duplicate_lines_and_limits_size(hub):
    r = hub.append("HomeScreen", "Elements", "- button Buy\n- button Checkout", "t")
    assert r["skipped_lines"] == 1
    assert hub.append("HomeScreen", "Elements", "* Button  Buy", "t")["skipped"]
    assert hub.read("HomeScreen")["content"].count("Buy") == 1
    with pytest.raises(StashError, match="max"):
        hub.append("HomeScreen", "Elements", "x" * 5000, "t")


def test_lint_quality_checks_and_catalog_page(hub):
    hub.store.write("projects/shop/findings/a.md", page("finding", "A", body=FILLER + " [[HomeScreen]]"), "t", "t")
    hub.store.write("projects/shop/findings/b.md",
                    page("finding", "B", status="draft", body=FILLER + " [[findings/home-old]]"), "t", "t")
    (hub.settings.content / "projects/shop/legacy.md").write_text("---\ntype: widget\nstatus: draft\n"
                                                                "updated: 2020-01-01\n---\n# L\n")
    r = hub.lint("shop")
    assert {"a": "projects/shop/findings/a.md", "b": "projects/shop/findings/b.md"}.items() <= \
        next(d for d in r["duplicates"] if d["a"].endswith("a.md")).items()
    assert "projects/shop/legacy.md" in r["missing_summary"]
    assert r["unknown_type"] == [{"path": "projects/shop/legacy.md", "type": "widget"}]
    assert r["stale_drafts"][0]["path"] == "projects/shop/legacy.md"
    assert any(o["path"].endswith("b.md") for o in r["obsolete_linked"])
    assert hub.write_catalog_pages() == ["projects/shop/catalog.md"]
    cat = (hub.settings.content / "projects/shop/catalog.md").read_text(encoding="utf-8")
    assert "[[projects/shop/screens/HomeScreen|HomeScreen]] `verified` – Main app screen" in cat
    assert hub.write_catalog_pages() == []  # unchanged → not rewritten
    assert "projects/shop/legacy.md" in hub.lint("shop")["orphans"]  # the catalog does not count as an incoming link
