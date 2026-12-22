"""myStash command line.

  install                 guided setup: knowledge folder, autostart, connect your AI assistants
  doctor                  check that everything works and say how to fix what does not
  update                  download the latest version and refresh skills, rules and the service
  uninstall               disconnect AI assistants and remove autostart (your notes stay)
  status | start | stop | restart | logs   control the background service
  mcp                     stdio MCP server for AI clients (starts the hub on demand)
  connect <client>        print the MCP config for an AI client (manual setup)
  up                      run in the foreground: hub (REST+MCP), web, snapshots (+ qmd if installed)
  serve | web             run only the hub (:8800) or only the web viewer (:8080)
  init [--demo]           create the content/ skeleton (never overwrites)
  setup [--search] [--web]  optional extras: qmd hybrid search, Quartz website
  add-token <name>        create an access token (turns authentication on)
  rebuild                 catalog pages + snapshot + qmd index + Quartz build
  snapshot [-m msg]       save a history snapshot
  health                  write content/_health.md (lint report) and print a summary
  bench [fixture]         search quality (hit@1, hit@3, MRR) over content/.mystash/bench.yaml
  import <src> <project>  copy an existing Markdown/Obsidian folder into projects/<project>
  fix-embeds              rewrite ambiguous `![[image.png]]` embeds to full paths
"""
from __future__ import annotations

import argparse
import json
import os
import re
import runpy
import secrets
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path, PurePosixPath

import yaml

from .config import settings
from .state import write_state
from .store import ASSET_EXT, StashStore

PKG_DIR = Path(__file__).resolve().parent
EMBED_RE = re.compile(r"(!?)\[\[([^\]|#]+)((?:#[^\]|]*)?(?:\|[^\]]*)?)\]\]")
IMPORT_IGNORE = shutil.ignore_patterns("workspace*.json", ".trash", ".DS_Store", ".git")
CLIENTS = ("claude-code", "claude-desktop", "copilot-cli", "vscode", "gemini-cli", "antigravity", "cursor",
           "windsurf", "opencode", "codex", "http")


def fix_embeds(store: StashStore, dry_run: bool = False) -> list[tuple[str, str, str]]:
    """Rewrite ambiguous attachment embeds to the full path from the stash root.

    With several files of the same name, Obsidian and Quartz may not pick the one next to the page.
    """
    by_name: dict[str, list[str]] = {}
    for p in store.root.rglob("*"):
        if p.is_file() and p.suffix.lower() in ASSET_EXT:
            r = store.rel(p)
            if not any(part.startswith(".") for part in PurePosixPath(r).parts):
                by_name.setdefault(p.name, []).append(r)
    changes = []
    for p, rel in store.iter_pages():
        text = p.read_text(encoding="utf-8")
        folder = PurePosixPath(rel).parent

        def repl(m: re.Match) -> str:
            target = m.group(2).strip()
            cands = by_name.get(PurePosixPath(target).name, [])
            if "/" in target or len(cands) < 2:
                return m.group(0)
            near = [c for c in cands if PurePosixPath(c).parent == folder] or \
                   [c for c in cands if str(PurePosixPath(c)).startswith(str(folder) + "/")]
            if len(near) != 1:
                return m.group(0)
            changes.append((rel, target, near[0]))
            return f"{m.group(1)}[[{near[0]}{m.group(3)}]]"

        new = EMBED_RE.sub(repl, text)
        if new != text and not dry_run:
            p.write_text(new, encoding="utf-8")
    return changes


def import_notes(src: Path, content: Path, project: str) -> Path:
    dest = content / "projects" / project
    if dest.exists() and any(dest.iterdir()):
        raise SystemExit(f"{dest} already exists and is not empty – import cancelled (nothing is overwritten).")
    shutil.copytree(src, dest, ignore=IMPORT_IGNORE, dirs_exist_ok=True)
    return dest


MANAGED_DOCS = "shared/mystash"  # myStash's own documentation inside every stash – refreshed on update


def init_content(content: Path, demo: bool = False) -> list[str]:
    """Copy the starter content. Never overwrites, and never re-creates a starter file the user deleted
    (`.mystash/seeded.txt` remembers what was handed out). The docs in shared/mystash/ are always refreshed."""
    created = []
    seeded_file = content / ".mystash" / "seeded.txt"
    first_run = not seeded_file.exists()
    seeded = set() if first_run else set(seeded_file.read_text(encoding="utf-8").split())
    sources = [PKG_DIR / "scaffold" / "content"] + ([PKG_DIR / "scaffold" / "demo"] if demo else [])
    for scaffold in sources:
        for p in scaffold.rglob("*"):
            rel = p.relative_to(scaffold).as_posix()
            target = content / rel
            if p.is_dir():
                continue
            managed = rel.startswith(MANAGED_DOCS + "/")
            if managed and target.exists() and target.read_bytes() == p.read_bytes():
                seeded.add(rel)
                continue
            if target.exists() and not managed:
                seeded.add(rel)  # existing stash: whatever is there counts as handed out
                continue
            if rel in seeded and not managed and not first_run:
                continue  # the user deleted it – respect that
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, target)
            seeded.add(rel)
            created.append(rel)
    seeded_file.parent.mkdir(parents=True, exist_ok=True)
    seeded_file.write_text("\n".join(sorted(seeded)) + "\n", encoding="utf-8")
    _link_from_index(content, created)
    index = content / "index.md"
    if demo and index.exists() and "projects/demo-shop/index" not in (text := index.read_text(encoding="utf-8")):
        row = "| demo-shop | Fictional example project – a small online shop | [[projects/demo-shop/index]] |"
        index.write_text(text.replace("|---|---|---|\n", f"|---|---|---|\n{row}\n", 1), encoding="utf-8")
    return created


def _link_from_index(content: Path, created: list[str]) -> None:
    """Older stashes: link newly added starter pages from index.md so they are not orphans."""
    index = content / "index.md"
    if not index.exists() or not created:
        return
    text = orig = index.read_text(encoding="utf-8")
    if "projects/hello-world/index.md" in created and "projects/hello-world/index" not in text and "|---|---|---|\n" in text:
        row = '| hello-world | Reference project – the first "Hello World" note | [[projects/hello-world/index]] |'
        text = text.replace("|---|---|---|\n", f"|---|---|---|\n{row}\n", 1)
    if any(c.startswith(MANAGED_DOCS + "/") for c in created) and "shared/mystash/index" not in text:
        line = "- [[shared/mystash/index]] – **what myStash is, how it works, MCP tools, connecting, team tokens, updating**\n"
        text = text.replace("## Shared\n\n", "## Shared\n\n" + line, 1) if "## Shared\n\n" in text else text + "\n" + line
    if text != orig:
        index.write_text(text, encoding="utf-8")


def add_token(tokens_file: Path, name: str) -> str:
    data = yaml.safe_load(tokens_file.read_text(encoding="utf-8")) if tokens_file.exists() else None
    data = data or {}
    tokens = data.setdefault("tokens", {}) or {}
    data["tokens"] = tokens
    token = secrets.token_urlsafe(24)
    tokens[token] = name
    tokens_file.parent.mkdir(parents=True, exist_ok=True)
    tokens_file.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    tokens_file.chmod(0o600)
    return token


# ---------- MCP client configuration ----------
def client_config(client: str, url: str, token: str = "") -> str:
    """Manual config for one AI client (what `mystash install` writes automatically)."""
    from . import clients as cl
    from .installer import entry_for
    local = url.rstrip("/") == settings.url
    entry = entry_for(settings, "" if local else url, token)
    if client == "http":
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        return ("# Streamable HTTP (clients that support it; the hub must already be running)\n"
                + json.dumps({"url": url.rstrip("/") + "/mcp", "headers": headers}, indent=2))
    c = cl.BY_KEY[client]
    if client == "codex":
        return f"# {c.config()}\n" + cl._codex_block(entry)
    return f"# {c.config()}  →  \"{c.section}\"\n" + json.dumps({c.section: {cl.SERVER: c.shape(entry)}}, indent=2)


def run_mcp(argv: list[str]) -> int:
    """stdio MCP for AI clients. Local stash: start the hub if needed. Remote (MYSTASH_URL): just bridge."""
    from . import service
    remote = os.environ.get("MYSTASH_URL", "").rstrip("/")
    hook = None
    if not remote or remote == settings.url:
        os.environ["MYSTASH_URL"] = settings.url
        service.ensure_running(settings)
        hook = lambda: service.ensure_running(settings)  # noqa: E731 – hub died during the session
    sys.argv = ["mystash-mcp", *argv]
    try:
        runpy.run_path(str(PKG_DIR / "mystash-mcp.py"), init_globals={"ON_DOWN": hook}, run_name="__main__")
    except SystemExit as e:
        return int(e.code or 0)
    return 0


# ---------- optional extras ----------
def _run(cmd: list[str] | str, **kw) -> bool:
    print("  $", cmd if isinstance(cmd, str) else " ".join(cmd))
    return subprocess.run(cmd, **kw).returncode == 0


def set_env_value(key: str, value: str) -> Path:
    """Persist one setting into <home>/mystash.env (read automatically on start)."""
    f = settings.env_file
    lines = f.read_text(encoding="utf-8").splitlines() if f.exists() else []
    lines = [ln for ln in lines if not ln.startswith(f"{key}=")] + [f"{key}={value}"]
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.environ[key] = value
    return f


def setup_search() -> bool:
    if not shutil.which(settings.qmd_bin):
        print("qmd (hybrid BM25 + vector search) is not installed. Install it with Node.js 20+:\n"
              "  npm install -g @tobilu/qmd\nthen run `mystash setup --search` again. "
              "Without qmd myStash uses its built-in keyword search.")
        return False
    _run([settings.qmd_bin, "collection", "add", str(settings.content), "--name", settings.qmd_collection],
         capture_output=True)
    _run([settings.qmd_bin, "context", "add", f"qmd://{settings.qmd_collection}",
          "Shared team knowledge base (myStash): projects, domains, how-tos, decisions, incidents"], capture_output=True)
    print("Indexing (first run downloads small embedding models, may take a few minutes)…")
    ok = _run([settings.qmd_bin, "update"]) and _run([settings.qmd_bin, "embed"])
    print("qmd ready." if ok else "qmd indexing failed – see output above.")
    return ok


def _quartz_config(qdir: Path) -> None:
    src = qdir / "quartz.config.default.yaml"
    if not src.exists():
        return
    t = src.read_text(encoding="utf-8")
    t = re.sub(r"(?m)^  pageTitle: .*$", "  pageTitle: myStash", t, count=1)
    t = re.sub(r"(?m)^  baseUrl: .*$", f"  baseUrl: localhost:{settings.web_port}", t, count=1)
    t = re.sub(r"(?m)^  analytics:\n(    .*\n)+", "", t, count=1)  # no analytics
    t = re.sub(r"(?m)^    - \.obsidian$",
               '    - .obsidian\n    - .mystash\n    - .trash\n    - "**/templates"\n    - "**/.obsidian"', t, count=1)
    t = re.sub(r'(source: "@quartz-community/graph"\n    enabled:) true', r"\1 false", t, count=1)  # graph lives on /graph
    (qdir / "quartz.config.yaml").write_text(t, encoding="utf-8")


def setup_web() -> bool:
    for tool in ("git", "node", "npm"):
        if not shutil.which(tool):
            print(f"The website needs {tool} (Node.js 20+). Install it and run `mystash setup --web` again.")
            return False
    qdir = settings.quartz_dir
    if not qdir.exists():
        if not _run(["git", "clone", "--depth", "1", "https://github.com/jackyzha0/quartz.git", str(qdir)]):
            return False
        if not _run(["npm", "ci"], cwd=qdir):
            return False
    _quartz_config(qdir)
    cmd = f'cd "{qdir}" && npx quartz build -d "{settings.content}" -o "{settings.public}"'
    f = set_env_value("MYSTASH_QUARTZ_BUILD_CMD", f"'{cmd}'")
    settings.quartz_build_cmd = cmd
    print(f"Quartz ready ({qdir}); build command saved to {f}. Building the site…")
    if _run(cmd, shell=True) and (settings.public / "index.html").exists():
        return True
    # Quartz may exit 0 even when a page has broken frontmatter – check the output instead
    print("  ✘ The website was not built – fix the page named above, then run `mystash rebuild`. "
          "Your AI assistants work without the website.")
    return False


# ---------- running ----------
def run_all() -> int:
    """Hub + web + periodic snapshots (+ qmd server when installed) in one process – Ctrl+C stops all."""
    import logging

    import uvicorn

    from .main import create_app, warn_if_exposed
    from .web import create_web

    from . import service

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if service.health(settings):
        print(f"myStash is already running on {settings.url}")
        return 0
    if service.port_busy(settings.host, settings.port):
        print(f"Port {settings.port} is used by another application. Set MYSTASH_PORT in {settings.env_file}.")
        return 0  # exit 0 = the OS service does not restart in a loop; `mystash doctor` reports it
    init_content(settings.content)
    warn_if_exposed(settings)
    settings.state_dir.mkdir(parents=True, exist_ok=True)
    pid_file = settings.state_dir / "mystash.pid"
    pid_file.write_text(str(os.getpid()))
    procs = []
    if shutil.which(settings.qmd_bin):
        procs.append(subprocess.Popen([settings.qmd_bin, "mcp", "--http", "--port", str(settings.qmd_port)],
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
    web = uvicorn.Server(uvicorn.Config(create_web(settings), host=settings.host, port=settings.web_port,
                                        log_level="warning"))
    threading.Thread(target=web.run, name="web", daemon=True).start()

    stop = threading.Event()

    def snapshots() -> None:
        from .history import History
        hist = History(settings.history_dir, settings.content)
        while not stop.wait(settings.snapshot_interval_s):
            try:
                sid = hist.snapshot("periodic snapshot")
                write_state(settings.state_dir, "snapshot", {"last_at": time.time(),
                                                             "interval_s": settings.snapshot_interval_s,
                                                             "result": sid or "no changes"})
            except Exception as e:  # noqa: BLE001
                logging.getLogger("mystash").warning("snapshot failed: %s", e)

    threading.Thread(target=snapshots, name="snapshots", daemon=True).start()
    print(f"\n  myStash  →  web {settings.web_url}   MCP {settings.url}/mcp   API docs {settings.url}/docs\n"
          f"  content: {settings.content}\n  connect your AI assistants: mystash install\n", flush=True)
    try:
        uvicorn.run(create_app(settings), host=settings.host, port=settings.port)
    finally:
        stop.set()
        web.should_exit = True
        pid_file.unlink(missing_ok=True)
        for p in procs:
            p.terminate()
    return 0


def control(cmd: str) -> int:
    from . import service
    if cmd == "logs":
        log = settings.logs_dir / "mystash.log"
        print(f"# {log}")
        if log.exists():
            print("".join(log.read_text(encoding="utf-8", errors="replace").splitlines(True)[-60:]), end="")
        return 0
    if cmd == "start":
        service.ensure_running(settings, timeout=40)
    elif cmd == "stop":
        service.stop(settings)
        service.wait_until(lambda: service.health(settings) is None, 15)
    elif cmd == "restart":
        service.restart(settings)
        service.wait_until(lambda: service.health(settings) is not None, 40)
    h = service.health(settings)
    print(f"myStash {'running' if h else 'stopped'} · {settings.url} · web {settings.web_url}"
          + (f" · {h.get('pages')} pages" if h else "")
          + f" · autostart {'on' if service.is_installed(settings) else 'off'}")
    return 0 if (h or cmd == "stop") else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="mystash", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="store_true", help="show the version (and git commit) and exit")
    sub = ap.add_subparsers(dest="cmd")
    ini = sub.add_parser("init")
    ini.add_argument("--demo", action="store_true", help="add a small example project")
    ins = sub.add_parser("install", help="guided setup")
    ins.add_argument("-y", "--yes", action="store_true", help="no questions, use defaults")
    ins.add_argument("--clients", help="comma separated: " + ",".join(CLIENTS[:-1]))
    ins.add_argument("--home", help="knowledge folder (default ~/myStash)")
    ins.add_argument("--server", action="store_true", help="host a team stash on this computer")
    ins.add_argument("--join", metavar="URL", help="use a team stash running elsewhere")
    ins.add_argument("--token", help="access token for --join")
    ins.add_argument("--no-autostart", action="store_true")
    ins.add_argument("--no-extras", action="store_true", help="skip qmd search + website")
    ins.add_argument("--no-browser", action="store_true")
    sub.add_parser("doctor")
    upd = sub.add_parser("update", help="download the latest version and refresh everything")
    upd.add_argument("--no-upgrade", action="store_true", help="only refresh skills, rules and the service")
    upd.add_argument("--from", dest="from_version", default="", help=argparse.SUPPRESS)
    un = sub.add_parser("uninstall")
    un.add_argument("-y", "--yes", action="store_true")
    for name in ("status", "start", "stop", "restart", "logs"):
        sub.add_parser(name)
    sub.add_parser("mcp", add_help=False)
    sub.add_parser("up")
    sub.add_parser("serve")
    sub.add_parser("web")
    co = sub.add_parser("connect")
    co.add_argument("client", choices=CLIENTS)
    co.add_argument("--url", default=os.environ.get("MYSTASH_URL") or settings.url)
    co.add_argument("--token", default=os.environ.get("MYSTASH_TOKEN", ""))
    st = sub.add_parser("setup")
    st.add_argument("--search", action="store_true", help="qmd hybrid search (needs Node.js 20+)")
    st.add_argument("--web", action="store_true", help="Quartz website (needs git + Node.js 20+)")
    imp = sub.add_parser("import")
    imp.add_argument("src", type=Path)
    imp.add_argument("project")
    fe = sub.add_parser("fix-embeds")
    fe.add_argument("--dry-run", action="store_true")
    sn = sub.add_parser("snapshot")
    sn.add_argument("-m", "--message", default="periodic snapshot")
    sub.add_parser("health")
    sub.add_parser("rebuild")
    be = sub.add_parser("bench")
    be.add_argument("fixture", type=Path, nargs="?")
    at = sub.add_parser("add-token")
    at.add_argument("name")

    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["mcp"]:
        return run_mcp(argv[1:])
    args = ap.parse_args(argv)
    if args.version or not args.cmd:
        from .installer import version_info
        if not args.version:
            ap.print_help()
            return 2
        print(f"mystash {version_info()}")
        return 0

    if args.cmd in ("install", "doctor", "uninstall", "update"):
        from . import installer
        return getattr(installer, args.cmd)(args)
    if args.cmd in ("status", "start", "stop", "restart", "logs"):
        return control(args.cmd)

    if args.cmd == "init":
        created = init_content(settings.content, args.demo)
        print(f"Created {len(created)} files in {settings.content}")
        for c in created:
            print("  +", c)
        print("Next: mystash up")
        return 0
    if args.cmd == "up":
        return run_all()
    if args.cmd == "serve":
        from .main import run
        run()
        return 0
    if args.cmd == "web":
        from .web import run
        run()
        return 0
    if args.cmd == "connect":
        print(client_config(args.client, args.url, args.token))
        return 0
    if args.cmd == "setup":
        if not (args.search or args.web):
            args.search = args.web = True
        ok = (setup_search() if args.search else True) & (setup_web() if args.web else True)
        return 0 if ok else 1
    if args.cmd == "add-token":
        token = add_token(settings.tokens_file, args.name)
        print(f"Token for {args.name} (send it privately; it goes into their MCP client config):\n{token}")
        return 0

    from .hub import Hub
    hub = Hub(settings)
    if args.cmd == "import":
        dest = import_notes(args.src.expanduser(), settings.content, args.project)
        print(f"Imported into {dest}. Next: mystash fix-embeds && mystash rebuild")
    elif args.cmd == "fix-embeds":
        changes = fix_embeds(hub.store, args.dry_run)
        for rel, old, new in changes:
            print(f"{rel}: [[{old}]] -> [[{new}]]")
        print(f"{len(changes)} links {'would change' if args.dry_run else 'changed'}")
    elif args.cmd == "snapshot":
        sid = hub.history.snapshot(args.message)
        write_state(settings.state_dir, "snapshot", {"last_at": time.time(), "interval_s": settings.snapshot_interval_s,
                                                     "result": sid or "no changes"})
        print(sid or "no changes")
    elif args.cmd == "health":
        path = hub.write_health_page()
        report = hub.lint()
        print(f"{path}: " + ", ".join(f"{k}={len(v)}" for k, v in report.items() if isinstance(v, list)))
    elif args.cmd == "bench":
        res = hub.bench(args.fixture)
        if res is None:
            print("Missing query set content/.mystash/bench.yaml")
            return 1
        print(f"{res['n']} queries: hit@1 {res['hit1']:.0%}, hit@3 {res['hit3']:.0%}, MRR {res['mrr']}, "
              f"avg {res['avg_ms']} ms")
        for m in res["misses"]:
            print(f"  ✗ {m['query']!r}: expected {m['expect']} (rank {m['rank']}), first {m['got']}")
    elif args.cmd == "rebuild":
        print(hub.rebuilder.run())
    return 0


if __name__ == "__main__":
    sys.exit(main())
