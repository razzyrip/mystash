from mystash.admin import fix_embeds, import_notes
from mystash.lint import lint
from mystash.store import StashStore


def _write(root, rel, text):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text) if isinstance(text, str) else p.write_bytes(text)


def test_lint_finds_problems(tmp_path):
    _write(tmp_path, "index.md", "[[A]] [[missing-page]] [[MissingScreen]] `[[InCode]]`\n| [[projects/p/B\\|alias]] |\n")
    _write(tmp_path, "projects/p/A.md", "---\ntype: x\n---\n[[B]] ![[shot.png]]\n")
    _write(tmp_path, "projects/p/B.md", "# no frontmatter\n")
    _write(tmp_path, "projects/p/Orphan.md", "---\nstatus: draft\n---\npassword: Secret123\n")
    _write(tmp_path, "projects/p/attachments/shot.png", b"x")
    _write(tmp_path, "projects/p/attachments/unused.png", b"x")
    r = lint(StashStore(tmp_path))
    assert [b["link"] for b in r["broken_links"]] == ["missing-page"]
    assert [b["link"] for b in r["unmapped_links"]] == ["MissingScreen"]
    assert r["orphans"] == ["projects/p/Orphan.md"]
    assert [m["path"] for m in r["missing_frontmatter"]] == ["projects/p/B.md"]
    assert r["missing_type"] == ["projects/p/Orphan.md"]
    assert r["secrets"][0]["path"] == "projects/p/Orphan.md"
    assert r["unused_assets"] == ["projects/p/attachments/unused.png"]


def test_fix_embeds_rewrites_only_ambiguous(tmp_path):
    _write(tmp_path, "projects/p/games/a/a.md", "![[02-main.png|300]] ![[unique.png]]\n")
    _write(tmp_path, "projects/p/games/a/02-main.png", b"x")
    _write(tmp_path, "projects/p/games/b/02-main.png", b"x")
    _write(tmp_path, "projects/p/games/a/unique.png", b"x")
    changes = fix_embeds(StashStore(tmp_path))
    assert len(changes) == 1
    text = (tmp_path / "projects/p/games/a/a.md").read_text()
    assert text == "![[projects/p/games/a/02-main.png|300]] ![[unique.png]]\n"


def test_import_skips_obsidian_workspace(tmp_path):
    src = tmp_path / "src"
    _write(src, "index.md", "# i\n")
    _write(src, ".obsidian/app.json", "{}")
    _write(src, ".obsidian/workspace.json", "{}")
    dest = import_notes(src, tmp_path / "content", "shop")
    assert (dest / "index.md").exists() and (dest / ".obsidian/app.json").exists()
    assert not (dest / ".obsidian/workspace.json").exists()


def test_lint_ignores_links_from_generated_pages(tmp_path):
    _write(tmp_path, "projects/p/log.md", "[[projects/p/ga/runs/old-run]] [[GoneScreen]]\n")
    _write(tmp_path, "projects/p/A.md", "---\ntype: x\n---\n[[projects/p/log]]\n")
    r = lint(StashStore(tmp_path))
    assert r["broken_links"] == [] and r["unmapped_links"] == []
