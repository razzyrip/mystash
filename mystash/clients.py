"""AI clients: detect what is installed, register the `mystash` MCP server, install skills, undo it all.

Every client gets the same stdio entry `mystash mcp` – it starts the local hub on demand and bridges to it
(or to a remote team hub when MYSTASH_URL/MYSTASH_TOKEN are set). Config files are backed up before writing.
"""
from __future__ import annotations

import json
import os
import platform
import re
import shutil
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

SERVER = "mystash"
SYSTEM = platform.system()
HOME = Path.home()


def _appdata() -> Path:
    return Path(os.environ.get("APPDATA", HOME / "AppData" / "Roaming"))


def _app_support(*parts: str) -> Path:
    """Per-user application config dir (macOS Application Support / Windows APPDATA / Linux ~/.config)."""
    if SYSTEM == "Darwin":
        return HOME.joinpath("Library", "Application Support", *parts)
    if SYSTEM == "Windows":
        return _appdata().joinpath(*parts)
    return Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config")).joinpath(*parts)


# ---------- JSON with comments (VS Code, OpenCode) ----------
def _strip_jsonc(text: str) -> str:
    out, i, n, in_str = [], 0, len(text), False
    while i < n:
        c = text[i]
        if in_str:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 1
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
            out.append(c)
        elif text.startswith("//", i):
            while i < n and text[i] != "\n":
                i += 1
            continue
        elif text.startswith("/*", i):
            end = text.find("*/", i + 2)
            i = n if end < 0 else end + 2
            continue
        else:
            out.append(c)
        i += 1
    return re.sub(r",(\s*[}\]])", r"\1", "".join(out))


def read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    text = path.read_text(encoding="utf-8-sig")
    if not text.strip():
        return {}
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        data = json.loads(_strip_jsonc(text))  # comments are lost on write – a backup is kept
    if not isinstance(data, dict):
        raise ValueError(f"{path} is not a JSON object")
    return data


def backup(path: Path) -> Path | None:
    if not path.exists():
        return None
    b = path.with_name(f"{path.name}.bak-mystash-{time.strftime('%Y%m%d-%H%M%S')}")
    shutil.copy2(path, b)
    return b


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp-mystash")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


# ---------- clients ----------
@dataclass
class Entry:
    """What to register: a stdio command (+ env)."""
    command: str
    args: list[str]
    env: dict[str, str]


@dataclass
class Client:
    key: str
    name: str
    config: Callable[[], Path]
    detect: Callable[[], bool]
    section: str                                  # top-level key holding the servers
    shape: Callable[[Entry], dict]                # entry → client-specific JSON
    skills: Callable[[], Path | None] = lambda: None
    note: str = ""                                # what the user has to do afterwards

    def is_registered(self) -> bool:
        try:
            return SERVER in (read_json(self.config()).get(self.section) or {})
        except (ValueError, OSError):
            return False


def _which(*names: str) -> bool:
    return any(shutil.which(n) for n in names)


def _std(e: Entry) -> dict:
    return {"command": e.command, "args": e.args, "env": e.env}


def _codex_path() -> Path:
    return Path(os.environ.get("CODEX_HOME", HOME / ".codex")) / "config.toml"


CLIENTS: list[Client] = [
    Client("claude-code", "Claude Code", lambda: HOME / ".claude.json",
           lambda: _which("claude") or (HOME / ".claude").is_dir(), "mcpServers",
           lambda e: {"type": "stdio", **_std(e)}, lambda: HOME / ".claude" / "skills",
           "restart Claude Code, then type /mcp"),
    Client("claude-desktop", "Claude Desktop", lambda: _app_support("Claude", "claude_desktop_config.json"),
           lambda: _app_support("Claude").is_dir(), "mcpServers", _std, note="quit and reopen Claude Desktop"),
    Client("copilot-cli", "GitHub Copilot CLI",
           lambda: Path(os.environ.get("COPILOT_HOME", HOME / ".copilot")) / "mcp-config.json",
           lambda: _which("copilot") or (HOME / ".copilot").is_dir(), "mcpServers",
           lambda e: {"type": "local", **_std(e), "tools": ["*"]},
           lambda: Path(os.environ.get("COPILOT_HOME", HOME / ".copilot")) / "skills", "restart copilot, then /mcp"),
    Client("vscode", "VS Code (GitHub Copilot Chat)", lambda: _app_support("Code", "User", "mcp.json"),
           lambda: _app_support("Code", "User").is_dir() or _which("code"), "servers",
           lambda e: {"type": "stdio", **_std(e)}, note="in VS Code: Copilot Chat → Agent mode → tools"),
    Client("jetbrains", "JetBrains IDEs (GitHub Copilot)",
           lambda: (Path(os.environ.get("LOCALAPPDATA", HOME)) / "github-copilot" / "intellij" / "mcp.json")
           if SYSTEM == "Windows" else HOME / ".config" / "github-copilot" / "intellij" / "mcp.json",
           lambda: (HOME / ".config" / "github-copilot").is_dir()
           or (Path(os.environ.get("LOCALAPPDATA", HOME)) / "github-copilot").is_dir(),
           "servers", _std, note="restart the IDE"),
    Client("gemini-cli", "Gemini CLI", lambda: HOME / ".gemini" / "settings.json",
           lambda: _which("gemini") or (HOME / ".gemini" / "settings.json").exists(), "mcpServers",
           lambda e: {**_std(e), "timeout": 120000}, lambda: HOME / ".agents" / "skills", "restart gemini, then /mcp"),
    Client("antigravity", "Google Antigravity", lambda: HOME / ".gemini" / "config" / "mcp_config.json",
           lambda: _which("agy", "antigravity") or (HOME / ".gemini" / "antigravity").is_dir()
           or (HOME / ".gemini" / "config").is_dir(), "mcpServers", _std,
           lambda: HOME / ".agents" / "skills", "Antigravity → Manage MCP servers → Refresh"),
    Client("cursor", "Cursor", lambda: HOME / ".cursor" / "mcp.json",
           lambda: (HOME / ".cursor").is_dir() or _which("cursor"), "mcpServers", _std,
           note="Cursor → Settings → MCP"),
    Client("windsurf", "Windsurf", lambda: HOME / ".codeium" / "windsurf" / "mcp_config.json",
           lambda: (HOME / ".codeium" / "windsurf").is_dir(), "mcpServers", _std, note="Windsurf → MCP → Refresh"),
    Client("opencode", "OpenCode", lambda: _app_support("opencode", "opencode.json") if SYSTEM == "Windows"
           else HOME / ".config" / "opencode" / "opencode.json",
           lambda: _which("opencode") or (HOME / ".config" / "opencode").is_dir(), "mcp",
           lambda e: {"type": "local", "command": [e.command, *e.args], "environment": e.env, "enabled": True},
           lambda: HOME / ".agents" / "skills", "restart opencode"),
    Client("codex", "OpenAI Codex CLI", _codex_path, lambda: _which("codex") or _codex_path().parent.is_dir(),
           "mcp_servers", _std, lambda: HOME / ".agents" / "skills", "restart codex"),
]
BY_KEY = {c.key: c for c in CLIENTS}


def detected() -> list[Client]:
    out = []
    for c in CLIENTS:
        try:
            if c.detect():
                out.append(c)
        except OSError:
            pass
    return out


# ---------- TOML (Codex) – minimal, only our own table ----------
def _toml_str(v: str) -> str:
    return json.dumps(v)


def _codex_block(e: Entry) -> str:
    args = ", ".join(_toml_str(a) for a in e.args)
    env = ", ".join(f"{k} = {_toml_str(v)}" for k, v in e.env.items())
    return (f"[mcp_servers.{SERVER}]\ncommand = {_toml_str(e.command)}\nargs = [{args}]\n"
            f"env = {{ {env} }}\nstartup_timeout_sec = 60\n")


_TOML_TABLE = re.compile(rf"(?ms)^\[mcp_servers\.{SERVER}\]\n.*?(?=^\[|\Z)")


def _codex_register(path: Path, e: Entry | None) -> None:
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    text = _TOML_TABLE.sub("", text).rstrip()
    if e is not None:
        text = (text + "\n\n" if text else "") + _codex_block(e)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip() + "\n" if text else "", encoding="utf-8")


# ---------- register / unregister ----------
def register(client: Client, entry: Entry) -> Path | None:
    """Add/replace our server in the client config. Returns the backup path (if a file existed)."""
    path = client.config()
    if client.key == "claude-code" and shutil.which("claude"):
        # Claude Code rewrites ~/.claude.json itself – use its CLI instead of editing the file.
        import subprocess
        payload = json.dumps(client.shape(entry))
        subprocess.run(["claude", "mcp", "remove", "-s", "user", SERVER], capture_output=True, timeout=60)
        res = subprocess.run(["claude", "mcp", "add-json", "-s", "user", SERVER, payload],
                             capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
        if res.returncode == 0:
            return None
    b = backup(path)
    if client.key == "codex":
        _codex_register(path, entry)
        return b
    data = read_json(path)
    servers = data.get(client.section)
    if not isinstance(servers, dict):
        servers = {}
    servers[SERVER] = client.shape(entry)
    data[client.section] = servers
    write_json(path, data)
    return b


def unregister(client: Client) -> bool:
    path = client.config()
    if client.key == "claude-code" and shutil.which("claude"):
        import subprocess
        res = subprocess.run(["claude", "mcp", "remove", "-s", "user", SERVER], capture_output=True, timeout=60)
        if res.returncode == 0:
            return True
    if not path.exists():
        return False
    if client.key == "codex":
        if not _TOML_TABLE.search(path.read_text(encoding="utf-8")):
            return False
        backup(path)
        _codex_register(path, None)
        return True
    data = read_json(path)
    servers = data.get(client.section)
    if not isinstance(servers, dict) or SERVER not in servers:
        return False
    backup(path)
    del servers[SERVER]
    write_json(path, data)
    return True


def is_registered(client: Client) -> bool:
    if client.key == "codex":
        p = client.config()
        return p.exists() and bool(_TOML_TABLE.search(p.read_text(encoding="utf-8")))
    return client.is_registered()


# ---------- skills ----------
SKILLS_SRC = Path(__file__).resolve().parent / "skills"
MARKER = ".installed-by-mystash"


def skill_dirs(clients: list[Client]) -> list[Path]:
    return list(dict.fromkeys(d for c in clients if (d := c.skills()) is not None))


def install_skills(clients: list[Client]) -> list[Path]:
    done = []
    for base in skill_dirs(clients):
        for src in sorted(SKILLS_SRC.iterdir()):
            if not (src / "SKILL.md").is_file():
                continue
            dest = base / src.name
            if dest.exists() and not (dest / MARKER).exists():
                continue  # the user's own skill with the same name – do not touch
            shutil.rmtree(dest, ignore_errors=True)
            shutil.copytree(src, dest, ignore=shutil.ignore_patterns("__pycache__"))
            (dest / MARKER).write_text("Installed by `mystash install`; removed by `mystash uninstall`.\n")
            done.append(dest)
    return done


def remove_skills() -> list[Path]:
    removed = []
    for base in {d for c in CLIENTS if (d := c.skills()) is not None}:
        for src in SKILLS_SRC.iterdir():
            dest = base / src.name
            if (dest / MARKER).exists():
                shutil.rmtree(dest, ignore_errors=True)
                removed.append(dest)
    return removed
