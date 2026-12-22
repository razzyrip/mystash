"""`mystash install` (guided setup), `mystash doctor` and `mystash uninstall`.

Interactive by default; every question has a safe default (Enter). Non-interactive:
  mystash install --yes [--clients claude-code,gemini-cli] [--no-autostart] [--no-extras]
  mystash install --yes --join https://stash.example.com:8800 --token <token>
  mystash install --yes --server            # team stash on this computer (binds to the network, tokens on)
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
import webbrowser
from pathlib import Path

from . import __version__, clients as cl, service
from .config import Settings, load_env_file, settings
from .i18n import t

USE_COLOR = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None
if os.name == "nt":
    os.system("")  # enables ANSI colors in the Windows console


def _c(code: str, s: str) -> str:
    return f"\033[{code}m{s}\033[0m" if USE_COLOR else s


def ok(msg: str) -> None:
    print(f"  {_c('32', '✔')} {msg}")


def bad(msg: str) -> None:
    print(f"  {_c('31', '✖')} {msg}")


def info(msg: str) -> None:
    print(f"  {_c('2', msg)}")


def head(msg: str) -> None:
    print(f"\n{_c('1;36', msg)}")


def ask(q: str, default: str = "") -> str:
    try:
        ans = input(f"  {q} " + (f"[{default}] " if default else "")).strip()
    except EOFError:
        ans = ""
    return ans or default


def ask_yes(q: str, default: bool = True) -> bool:
    d = t("yes") if default else t("no")
    ans = ask(q, d).lower()
    return ans[:1] in ("y", "a", "j") if ans != d.lower() else default


def node_ok() -> bool:
    node = shutil.which("node")
    if not node:
        return False
    try:
        out = subprocess.run([node, "-p", "process.versions.node.split('.')[0]"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                             timeout=10).stdout.strip()
        return int(out) >= 20
    except (ValueError, OSError, subprocess.SubprocessError):
        return False


def free_port(start: int) -> int:
    p = start
    while service.port_busy("127.0.0.1", p) and p < start + 50:
        p += 1
    return p


def entry_for(s: Settings, join_url: str = "", token: str = "") -> cl.Entry:
    cmd = service.mystash_cmd()
    env: dict[str, str] = {}
    if join_url:
        env["MYSTASH_URL"] = join_url.rstrip("/")
        if token:
            env["MYSTASH_TOKEN"] = token
    else:
        env["MYSTASH_HOME"] = str(s.home)
        if token:
            env["MYSTASH_TOKEN"] = token
    return cl.Entry(cmd[0], [*cmd[1:], "mcp"], env)


def _save_env(s: Settings, values: dict[str, str]) -> None:
    f = s.env_file
    lines = f.read_text(encoding="utf-8").splitlines() if f.exists() else []
    for k, v in values.items():
        lines = [ln for ln in lines if not ln.startswith(f"{k}=")] + [f"{k}={v}"]
        os.environ[k] = v
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _remote_ok(url: str, token: str) -> tuple[bool, str]:
    req = urllib.request.Request(url.rstrip("/") + "/api/mcp/tools")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            n = len(json.loads(r.read().decode()).get("tools", []))
            return True, f"{n} tools"
    except Exception as e:  # noqa: BLE001
        return False, str(e)


# ---------- install ----------
def install(args) -> int:
    from .admin import init_content, setup_search, setup_web
    from .main import create_app  # noqa: F401 – fail early when dependencies are broken

    interactive = not args.yes and sys.stdin.isatty()
    found = cl.detected()
    mode = "join" if args.join else "server" if args.server else "local"
    home = Path(args.home).expanduser() if args.home else settings.home
    join_url, token = args.join or "", args.token or ""
    chosen = ([cl.BY_KEY[k] for k in args.clients.split(",") if k in cl.BY_KEY] if args.clients else found)
    autostart = not args.no_autostart
    extras = not args.no_extras and node_ok()

    print(_c("1", f"\nmyStash {__version__}"))
    if interactive:
        print(t("welcome"))
        total = 5
        head(f"{t('step', n=1, total=total)} · {t('q_mode')}")
        for i, k in enumerate(("mode_local", "mode_server", "mode_join"), 1):
            print(f"    {i}) {t(k)}")
        mode = {"1": "local", "2": "server", "3": "join"}.get(ask("→", "1"), "local")
        if mode == "join":
            head(f"{t('step', n=2, total=total)} · {t('q_url')}")
            join_url = ask("→", join_url or "http://")
            token = ask(t("q_token") + " →", token)
        else:
            head(f"{t('step', n=2, total=total)} · {t('q_home')}")
            info(t("home_hint"))
            home = Path(ask("→", str(home))).expanduser()
        head(f"{t('step', n=3, total=total)} · {t('q_clients')}")
        info(t("clients_hint"))
        sel = {c.key for c in chosen}
        while True:
            for i, c in enumerate(cl.CLIENTS, 1):
                mark = "[x]" if c.key in sel else "[ ]"
                tag = _c("32", f" ({t('found')})") if c in found else ""
                print(f"    {i:>2}) {mark} {c.name}{tag}")
            ans = ask("→", "").lower()
            if not ans:
                break
            if ans == "a":
                sel = {c.key for c in cl.CLIENTS}
                continue
            for tok in ans.replace(",", " ").split():
                if tok.isdigit() and 1 <= int(tok) <= len(cl.CLIENTS):
                    sel ^= {cl.CLIENTS[int(tok) - 1].key}
        chosen = [c for c in cl.CLIENTS if c.key in sel]
        if mode != "join":
            head(f"{t('step', n=4, total=total)} · {t('q_autostart')}")
            info(t("autostart_hint"))
            autostart = ask_yes("→", True)
            head(f"{t('step', n=5, total=total)} · {t('q_extras')}")
            if node_ok():
                extras = ask_yes("→", True)
            else:
                info(t("no_node"))
                extras = False
        head(t("summary"))
        mode_txt = {"local": t("mode_local"), "server": t("mode_server"), "join": t("mode_join")}[mode]
        print(f"    {t('s_mode')}: {mode_txt}")
        print(f"    {t('s_home')}: {join_url if mode == 'join' else home}")
        print(f"    {t('s_clients')}: {', '.join(c.name for c in chosen) or t('none')}")
        if mode != "join":
            print(f"    {t('s_autostart')}: {t('yes') if autostart else t('no')}")
            print(f"    {t('s_extras')}: {t('yes') if extras else t('no')}")
        if not ask_yes(t("q_go"), True):
            print(t("cancelled"))
            return 1

    os.environ["MYSTASH_HOME"] = str(home)
    load_env_file(home)
    s = Settings()
    print()
    if mode == "join":
        good, detail = _remote_ok(join_url, token)
        (ok if good else bad)(f"{t('do_check')}: {join_url} – {detail}")
        if not good:
            return 2
    else:
        created = init_content(s.content)
        ok(f"{t('do_folder')}: {s.content} (+{len(created)})")
        values: dict[str, str] = {}
        if mode == "server":
            values["MYSTASH_HOST"] = "0.0.0.0"
        if not service.health(s):
            for key, port in (("MYSTASH_PORT", s.port), ("MYSTASH_WEB_PORT", s.web_port)):
                new = free_port(port)
                if new != port:
                    info(t("do_port", old=port, new=new))
                    values[key] = str(new)
        if values:
            _save_env(s, values)
            s = Settings()
        if mode == "server" and not s.tokens_file.exists():
            from .admin import add_token
            token = add_token(s.tokens_file, os.environ.get("USER") or os.environ.get("USERNAME") or "admin")
            print(f"\n  {_c('1;33', t('do_token'))}:\n    {token}\n")
        if extras:
            head(t("do_extras"))
            settings.home = s.home
            setup_search()
            setup_web()
            s = Settings()
        if autostart:
            try:
                f = service.install(s)
                ok(f"{t('do_service')}: {f}")
            except Exception as e:  # noqa: BLE001
                bad(f"{t('do_service')}: {e}")
        started = service.ensure_running(s, timeout=40)
        (ok if started else bad)(f"{t('do_start')}: {s.url}" + ("" if started else f" – {t('failed')}, mystash doctor"))

    entry = entry_for(s, join_url if mode == "join" else "", token if mode != "local" else "")
    for c in chosen:
        try:
            b = cl.register(c, entry)
            ok(t("do_client", name=c.name) + (f"  ({t('backup')}: {b.name})" if b else ""))
        except Exception as e:  # noqa: BLE001
            bad(f"{t('do_client', name=c.name)}: {e}")
    if chosen:
        done = cl.install_skills(chosen)
        ok(f"{t('do_skills')}: {len(done)}")

    # end-to-end: the same command the AI clients will run
    env = {**os.environ, **entry.env}
    res = subprocess.run([entry.command, *entry.args, "--check"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90, env=env)
    (ok if res.returncode == 0 else bad)(f"{t('do_check')}: " + (res.stdout or res.stderr).strip().splitlines()[0]
                                         if (res.stdout or res.stderr).strip() else t("do_check"))

    head(t("done_title"))
    print(f"  {t('done_next')}")
    for c in chosen:
        print(f"    • {c.name}: {t('note_' + c.key)}")
    print(f"\n  {t('done_try')}\n    {t('done_ex1')}\n    {t('done_ex2')}")
    if mode != "join":
        print(f"\n  {t('done_web')}: {s.web_url}   ·   API: {s.url}/docs")
    if mode == "server":
        print(f"\n  {t('team_share')}\n    mystash install --join http://<{_hostname()}>:{s.port} --token <token>")
        info(t("team_firewall", port=s.port))
    print(f"\n  {t('done_help')}\n")
    if interactive and mode != "join" and not args.no_browser:
        webbrowser.open(s.web_url)
    return 0


def _hostname() -> str:
    import socket
    return socket.gethostname()


# ---------- doctor ----------
def doctor(_args=None) -> int:
    s = Settings()
    head(f"{t('doctor_title')} {version_info()}")
    problems = 0

    def check(cond: bool, good: str, fix: str) -> None:
        nonlocal problems
        if cond:
            ok(good)
        else:
            problems += 1
            bad(f"{good.split(':')[0]}: {fix}")

    check(sys.version_info >= (3, 10), f"Python {sys.version.split()[0]}", "Python 3.10+ required")
    check(s.content.is_dir(), f"Content: {s.content}", "run `mystash install` (or `mystash init`)")
    h = service.health(s)
    busy = service.port_busy(s.host, s.port)
    check(bool(h), f"Hub: {s.url} ({h.get('pages') if h else '-'} pages)",
          f"port {s.port} is used by another app – set MYSTASH_PORT in {s.env_file}" if busy and not h
          else "not running – `mystash start` (log: " + str(s.logs_dir / "mystash.log") + ")")
    check(service.is_installed(s), f"Autostart: {service.service_file(s)}", "off – `mystash install` to enable")
    if not s.is_local_only:
        check(s.tokens_file.exists(), f"Network mode on {s.host}:{s.port}: tokens on",
              "NO TOKENS – anyone on the network can write; `mystash add-token \"Name\"`")
    registered = [c for c in cl.CLIENTS if cl.is_registered(c)]
    for c in registered:
        ok(f"{c.name}: {c.config()}")
    if not registered:
        bad("AI assistants: none connected – `mystash install`")
        problems += 1
    info(f"qmd search: {'yes' if shutil.which(s.qmd_bin) else 'no (built-in search) – `mystash setup --search`'}")
    info(f"website: {'yes' if (s.public / 'index.html').exists() else 'no – `mystash setup --web`'}")
    print()
    return 1 if problems else 0


# ---------- uninstall ----------
def uninstall(args) -> int:
    s = Settings()
    if not args.yes and sys.stdin.isatty() and not ask_yes(t("unin_q", home=s.home), False):
        print(t("cancelled"))
        return 1
    for c in cl.CLIENTS:
        try:
            if cl.unregister(c):
                ok(c.name)
        except Exception as e:  # noqa: BLE001
            bad(f"{c.name}: {e}")
    for p in cl.remove_skills():
        ok(str(p))
    if service.uninstall(s):
        ok(str(service.service_file(s)))
    else:
        service.stop(s)
    print(t("unin_done", home=s.home))
    return 0


# ---------- update ----------
OLD_TOOL_RE = re.compile(r"\bwiki_(guide|read|search|append_section|write_page|lint|history|upload_asset|restore"
                         r"|list_assets|get_asset|list)\b")


def version_info() -> str:
    """`0.1.0 (abc1234)` – the git commit when installed from GitHub, so updates are visible before PyPI releases."""
    try:
        from importlib.metadata import distribution
        raw = distribution("mystash").read_text("direct_url.json") or "{}"
        commit = (json.loads(raw).get("vcs_info") or {}).get("commit_id", "")
    except Exception:  # noqa: BLE001
        commit = ""
    return f"{__version__} ({commit[:7]})" if commit else __version__


def _uv() -> str | None:
    exe = "uv.exe" if os.name == "nt" else "uv"
    cands = [Path.home() / ".local" / "bin" / exe, Path.home() / ".cargo" / "bin" / exe]
    return shutil.which("uv") or next((str(p) for p in cands if p.exists()), None)


def migrate_rules(content: Path) -> list[Path]:
    """Early stashes name the MCP tools `wiki_*` in their rule pages – rename to `stash_*`."""
    files = [content / "AGENTS.md", content / "shared" / "glossary.md", content / ".mystash" / "config.yaml",
             *content.glob("projects/*/AGENTS.md")]
    changed = []
    for f in files:
        if not f.is_file():
            continue
        text = f.read_text(encoding="utf-8")
        new = OLD_TOOL_RE.sub(r"stash_\1", text).replace("`wiki_*`", "`stash_*`")
        new = new.replace("\nThe AI maintains the stash, humans read, review and approve it.",
                          "\nPattern *LLM Wiki* (Andrej Karpathy): the AI maintains the stash, humans read, review and approve it.")
        new = new.replace("[[wikilinks]]", "[[links]]").replace("| Wikilink |", "| Link |")
        if new != text:
            f.write_text(new, encoding="utf-8")
            changed.append(f)
    return changed


def _update_windows(uv: str, before: str) -> int:
    """Windows locks running .exe files – finish the update from a separate PowerShell window."""
    s = Settings()
    service.stop(s)
    s.state_dir.mkdir(parents=True, exist_ok=True)
    script = s.state_dir / "update.ps1"
    script.write_text(
        "Start-Sleep -Seconds 3\n"
        f"& '{uv}' tool upgrade mystash --reinstall\n"
        "if ($LASTEXITCODE -ne 0) { $env:UV_SYSTEM_CERTS = '1'; "
        f"& '{uv}' tool upgrade mystash --reinstall }}\n"
        f"& (Join-Path (& '{uv}' tool dir --bin).Trim() 'mystash.exe') update --no-upgrade --from '{before}'\n"
        "Read-Host 'Enter to close'\n", encoding="utf-8-sig")
    info(t("upd_windows"))
    subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)],
                     creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
    return 0


def update(args) -> int:
    """Download the latest version (keeps the install source: GitHub, PyPI or a local clone) and refresh everything."""
    if not args.no_upgrade:
        before = version_info()  # read now – after the upgrade the metadata on disk is already the new one
        uv = _uv()
        if not uv:
            bad(t("upd_no_uv"))
            return 1
        if os.name == "nt":
            return _update_windows(uv, before)
        head(t("upd_pkg"))
        cmd = [uv, "tool", "upgrade", "mystash", "--reinstall"]
        res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
        if res.returncode != 0:  # corporate TLS inspection → the system certificate store
            res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600,
                                 env={**os.environ, "UV_SYSTEM_CERTS": "1"})
        if res.returncode != 0:
            bad(f"{t('upd_failed')}: {(res.stderr or res.stdout).strip()[-800:]}")
            return 1
        # continue in the NEW version – it knows its own migrations
        sys.stdout.flush()
        # continue in the launcher uv just replaced (service.mystash_cmd prefers it over PATH)
        cmd = service.mystash_cmd()
        return subprocess.run([*cmd, "update", "--no-upgrade", "--from", before]).returncode

    from .admin import init_content
    s = Settings()
    old = args.from_version or version_info()
    registered = [c for c in cl.CLIENTS if cl.is_registered(c)]
    if registered:
        ok(f"{t('upd_skills')}: {len(cl.install_skills(registered))}")
    if s.content.is_dir():
        added = init_content(s.content)  # new starter pages + refreshed docs; never overwrites your pages
        if added:
            ok(f"{t('upd_docs')}: {len(added)}")
        changed = migrate_rules(s.content)
        if changed:
            ok(f"{t('upd_rules')}: {', '.join(str(p.relative_to(s.content)) for p in changed)}")
        if service.is_installed(s):
            service.install(s)  # rewrites the service definition and restarts it on the new code
        elif service.health(s):
            service.restart(s)
        started = service.ensure_running(s, timeout=40)
        (ok if started else bad)(f"{t('upd_service')}: {s.url}" + ("" if started else f" – {t('failed')}"))
        if started:  # files changed outside the hub (docs, migrations) → rebuild catalog, search and web now
            res = subprocess.run([*service.mystash_cmd(), "rebuild"], capture_output=True, text=True,
                                 encoding="utf-8", errors="replace", timeout=900)
            (ok if res.returncode == 0 else bad)(t("upd_web") + ("" if res.returncode == 0 else f" – `mystash rebuild`"))
    head(t("upd_done", old=old, new=version_info()))
    if registered:
        print(f"  {t('upd_reload')}")
        for c in registered:
            print(f"    • {c.name}: {t('note_' + c.key)}")
    print()
    return 0
