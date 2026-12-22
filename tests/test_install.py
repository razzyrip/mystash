"""Installer building blocks: AI client configs, skills, OS service files, i18n."""
import json

import pytest

from mystash import clients as cl
from mystash import i18n, service
from mystash.config import Settings


@pytest.fixture
def home(tmp_path, monkeypatch):
    """Fake home dir – never touch the real client configs."""
    monkeypatch.setattr(cl, "HOME", tmp_path)
    monkeypatch.setattr(cl.shutil, "which", lambda *_: None)
    for var in ("COPILOT_HOME", "CODEX_HOME", "XDG_CONFIG_HOME"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("APPDATA", str(tmp_path / "AppData"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "Local"))
    return tmp_path


ENTRY = cl.Entry("/usr/local/bin/mystash", ["mcp"], {"MYSTASH_HOME": "/x/myStash"})


@pytest.mark.parametrize("key", [c.key for c in cl.CLIENTS])
def test_register_and_unregister_every_client(home, key):
    c = cl.BY_KEY[key]
    path = c.config()
    if key != "codex":
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({c.section: {"other": {"command": "x"}}, "keep": 1}))
    cl.register(c, ENTRY)
    assert cl.is_registered(c)
    if key != "codex":
        data = json.loads(path.read_text())
        assert data["keep"] == 1 and "other" in data[c.section]
        assert "mystash" in json.dumps(data[c.section]["mystash"])
        assert list(path.parent.glob(path.name + ".bak-mystash-*"))
    assert cl.unregister(c) and not cl.is_registered(c)
    assert not cl.unregister(c)


def test_jsonc_comments_and_trailing_commas(home):
    c = cl.BY_KEY["vscode"]
    p = c.config()
    p.parent.mkdir(parents=True)
    p.write_text('{\n  // my servers\n  "servers": {"a": {"url": "http://x/y"},},\n  /* block */ "inputs": []\n}')
    cl.register(c, ENTRY)
    data = json.loads(p.read_text())
    assert data["servers"]["a"]["url"] == "http://x/y" and data["servers"]["mystash"]["type"] == "stdio"


def test_codex_toml_keeps_other_tables(home):
    c = cl.BY_KEY["codex"]
    p = c.config()
    p.parent.mkdir(parents=True)
    p.write_text('model = "o4"\n\n[mcp_servers.other]\ncommand = "x"\n')
    cl.register(c, ENTRY)
    cl.register(c, ENTRY)  # idempotent
    text = p.read_text()
    assert text.count("[mcp_servers.mystash]") == 1 and '[mcp_servers.other]' in text and 'model = "o4"' in text
    assert 'args = ["mcp"]' in text and 'MYSTASH_HOME = "/x/myStash"' in text
    cl.unregister(c)
    assert "mystash" not in p.read_text() and "[mcp_servers.other]" in p.read_text()


def test_skills_installed_once_per_dir_and_user_skill_untouched(home):
    own = home / ".agents" / "skills" / "mystash-lookup"
    own.mkdir(parents=True)
    (own / "SKILL.md").write_text("mine")
    done = cl.install_skills([cl.BY_KEY["gemini-cli"], cl.BY_KEY["antigravity"], cl.BY_KEY["claude-code"]])
    assert (own / "SKILL.md").read_text() == "mine"
    assert (home / ".claude" / "skills" / "mystash-lookup" / "SKILL.md").exists()
    assert len([d for d in done if d.parent == home / ".agents" / "skills"]) == 2  # capture + gardener
    removed = cl.remove_skills()
    assert own.exists() and not (home / ".claude" / "skills" / "mystash-capture").exists() and removed


def test_detect_finds_clients_by_folder(home):
    (home / ".gemini" / "config").mkdir(parents=True)
    assert "antigravity" in {c.key for c in cl.detected()}


def test_service_definitions_run_mystash_up(tmp_path):
    s = Settings()
    s.home = tmp_path / "my stash"
    cmd = ["/opt/bin/mystash"]
    plist = service._plist(s, cmd)
    assert "<string>up</string>" in plist and "SuccessfulExit" in plist and str(s.home) in plist
    unit = service._unit(s, cmd)
    assert "ExecStart=/opt/bin/mystash up" in unit and "Restart=on-failure" in unit
    vbs = service._vbs(s, cmd)
    assert '""up""' in vbs and "Loop" in vbs


def test_ensure_running_does_nothing_when_healthy(tmp_path, monkeypatch):
    s = Settings()
    s.home = tmp_path
    monkeypatch.setattr(service, "health", lambda *_a, **_k: {"ok": True})
    monkeypatch.setattr(service, "start", lambda *_: pytest.fail("must not start"))
    assert service.ensure_running(s)


def test_ensure_running_starts_once(tmp_path, monkeypatch):
    s = Settings()
    s.home = tmp_path
    state = {"up": False, "starts": 0}

    def start(_s):
        state["starts"] += 1
        state["up"] = True

    monkeypatch.setattr(service, "health", lambda *_a, **_k: {"ok": True} if state["up"] else None)
    monkeypatch.setattr(service, "port_busy", lambda *_: False)
    monkeypatch.setattr(service, "start", start)
    assert service.ensure_running(s, timeout=2) and state["starts"] == 1
    assert not (s.state_dir / "starting.lock").exists()


def test_i18n_follows_system_language(monkeypatch):
    monkeypatch.delenv("MYSTASH_LANG", raising=False)
    for var in ("LC_ALL", "LC_MESSAGES", "LANGUAGE"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("LANG", "cs_CZ.UTF-8")
    assert i18n.t("yes") == "ano"
    monkeypatch.setenv("LANG", "de_DE.UTF-8")
    assert i18n.t("yes") == "yes"
    monkeypatch.setenv("MYSTASH_LANG", "cs")
    assert i18n.t("step", n=1, total=5) == "Krok 1/5"
    assert set(i18n.MESSAGES) == {k for k, v in i18n.MESSAGES.items() if {"en", "cs"} <= set(v)}


def test_init_demo_adds_project_row(tmp_path):
    from mystash.admin import init_content
    created = init_content(tmp_path, demo=True)
    assert "projects/demo-shop/index.md" in created and ".mystash/config.yaml" in created
    assert "[[projects/demo-shop/index]]" in (tmp_path / "index.md").read_text()
    init_content(tmp_path, demo=True)
    assert (tmp_path / "index.md").read_text().count("demo-shop/index") == 1


def test_connect_prints_client_config():
    from mystash.admin import client_config
    out = client_config("gemini-cli", "http://127.0.0.1:8800")
    assert '"mcpServers"' in out and '"mcp"' in out
    remote = client_config("codex", "https://stash.example.com", "tok")
    assert 'MYSTASH_URL = "https://stash.example.com"' in remote and 'MYSTASH_TOKEN = "tok"' in remote
    assert '"url": "http://127.0.0.1:8800/mcp"' in client_config("http", "http://127.0.0.1:8800")


def test_update_migrates_old_tool_names_in_rule_pages(tmp_path):
    from mystash.installer import migrate_rules
    (tmp_path / "projects" / "shop").mkdir(parents=True)
    (tmp_path / "AGENTS.md").write_text("Pattern *LLM Wiki* (Karpathy): AI maintains it.\n"
                                        "MCP tools `wiki_*`: wiki_guide(project), then wiki_search; links [[wikilinks]].\n")
    (tmp_path / "projects" / "shop" / "AGENTS.md").write_text("use wiki_append_section, not wiki_list_assets")
    (tmp_path / "notes.md").write_text("my own page about wiki_search")  # user pages stay untouched
    changed = migrate_rules(tmp_path)
    assert len(changed) == 2
    root = (tmp_path / "AGENTS.md").read_text()
    assert "wiki_" not in root and "wikilinks" not in root and "stash_guide(project)" in root and "`stash_*`" in root
    assert "Pattern *LLM Wiki* (Karpathy)" in root  # the credit to the pattern stays
    assert (tmp_path / "projects" / "shop" / "AGENTS.md").read_text() == "use stash_append_section, not stash_list_assets"
    assert "wiki_search" in (tmp_path / "notes.md").read_text()
    assert migrate_rules(tmp_path) == []  # idempotent


def test_cli_version(capsys):
    from mystash.admin import main
    assert main(["--version"]) == 0
    assert capsys.readouterr().out.startswith("mystash 0.")


def test_service_uses_the_running_launcher_not_path(tmp_path, monkeypatch):
    me = tmp_path / ("mystash.exe" if service.SYSTEM == "Windows" else "mystash")
    me.write_text("launcher")
    monkeypatch.setattr(service.sys, "argv", [str(me), "update"])
    monkeypatch.setattr(service.shutil, "which", lambda *_: "/somewhere/else/mystash")
    assert service.mystash_cmd() == [str(me.resolve() if service.SYSTEM == "Windows" else me.absolute())]


def test_init_content_docs_hello_world_and_respects_deleted_pages(tmp_path):
    from mystash.admin import init_content
    c = tmp_path / "content"
    created = init_content(c)
    assert "shared/mystash/mcp-tools.md" in created and "projects/hello-world/first-note.md" in created
    index = (c / "index.md").read_text()
    assert "[[projects/hello-world/index]]" in index and "[[shared/mystash/index]]" in index
    # user deletes the reference project and edits a doc page → update keeps the deletion, refreshes the doc
    import shutil
    shutil.rmtree(c / "projects" / "hello-world")
    (c / "shared" / "mystash" / "stack.md").write_text("edited")
    again = init_content(c)
    assert again == ["shared/mystash/stack.md"]
    assert not (c / "projects" / "hello-world").exists()
    assert "uv" in (c / "shared" / "mystash" / "stack.md").read_text()


def test_init_content_links_new_pages_from_an_old_index(tmp_path):
    from mystash.admin import init_content
    c = tmp_path / "content"
    c.mkdir()
    (c / "index.md").write_text("# myStash\n\n## Projects\n\n| Project | What | Entry |\n|---|---|---|\n\n## Shared\n\n- [[shared/glossary]]\n")
    (c / ".mystash").mkdir()
    (c / ".mystash" / "seeded.txt").write_text("index.md\n")
    init_content(c)
    index = (c / "index.md").read_text()
    assert index.count("[[projects/hello-world/index]]") == 1 and index.count("[[shared/mystash/index]]") == 1


def test_starter_content_passes_lint(tmp_path):
    from mystash.admin import init_content
    from mystash.lint import lint
    from mystash.store import StashStore
    init_content(tmp_path)
    r = lint(StashStore(tmp_path))
    assert not r.get("broken_links") and not r.get("orphans") and not r.get("missing_summary"), r
