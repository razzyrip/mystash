"""Run myStash in the background: user-level OS service + on-demand start.

Two layers keep the hub available all the time, without admin rights:
1. OS service started at login and restarted after a crash –
   macOS LaunchAgent, Linux `systemd --user`, Windows hidden script in the Startup folder.
2. `ensure_running()` – used by `mystash mcp` when an AI client starts: if the hub does not answer,
   start it (through the service when installed, otherwise as a detached process) and wait until it is up.
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from .config import Settings

LABEL = "io.mystash.hub"
SYSTEMD_UNIT = "mystash.service"
SYSTEM = platform.system()  # Darwin | Linux | Windows


def mystash_cmd() -> list[str]:
    """Absolute command for `mystash` (services do not inherit the shell PATH).
    Prefer the launcher we are running from, so a service never points to another (older) install on PATH."""
    me = Path(sys.argv[0]) if sys.argv and sys.argv[0] else None
    if me and me.name.lower() in ("mystash", "mystash.exe") and me.is_file():
        return [str(me.resolve()) if SYSTEM == "Windows" else str(me.absolute())]
    exe = shutil.which("mystash")
    if exe:
        return [str(Path(exe).resolve()) if SYSTEM == "Windows" else exe]
    return [sys.executable, "-m", "mystash"]


def health(s: Settings, timeout: float = 2) -> dict | None:
    """Hub /health JSON when a myStash hub answers on the configured port, else None."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(f"{s.url}/health", timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
            return data if isinstance(data, dict) and data.get("ok") else None
    except (OSError, ValueError):
        return None


def port_busy(host: str, port: int) -> bool:
    import socket
    with socket.socket() as sock:
        sock.settimeout(0.5)
        return sock.connect_ex(("127.0.0.1" if host in ("0.0.0.0", "::") else host, port)) == 0


# ---------- service files ----------
def _paths(s: Settings) -> dict[str, Path]:
    home = Path.home()
    return {
        "Darwin": home / "Library" / "LaunchAgents" / f"{LABEL}.plist",
        "Linux": Path(os.environ.get("XDG_CONFIG_HOME", home / ".config")) / "systemd" / "user" / SYSTEMD_UNIT,
        "Windows": Path(os.environ.get("APPDATA", home / "AppData" / "Roaming"))
        / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" / "myStash.vbs",
    }


def service_file(s: Settings) -> Path | None:
    return _paths(s).get(SYSTEM)


def is_installed(s: Settings) -> bool:
    f = service_file(s)
    return bool(f and f.exists())


def _env_path() -> str:
    extra = ["/opt/homebrew/bin", "/usr/local/bin", str(Path.home() / ".local" / "bin"),
             str(Path.home() / ".npm-global" / "bin"), str(Path.home() / ".bun" / "bin")]
    parts = [p for p in os.environ.get("PATH", "").split(os.pathsep) if p]
    return os.pathsep.join(dict.fromkeys(extra + parts if SYSTEM != "Windows" else parts))


def _plist(s: Settings, cmd: list[str]) -> str:
    from xml.sax.saxutils import escape as e
    args = "".join(f"\n    <string>{e(a)}</string>" for a in [*cmd, "up"])
    log = s.logs_dir / "mystash.log"
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>{LABEL}</string>
  <key>ProgramArguments</key><array>{args}
  </array>
  <key>EnvironmentVariables</key><dict>
    <key>MYSTASH_HOME</key><string>{e(str(s.home))}</string>
    <key>PATH</key><string>{e(_env_path())}</string>
  </dict>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><dict><key>SuccessfulExit</key><false/></dict>
  <key>ThrottleInterval</key><integer>10</integer>
  <key>ProcessType</key><string>Background</string>
  <key>StandardOutPath</key><string>{e(str(log))}</string>
  <key>StandardErrorPath</key><string>{e(str(log))}</string>
</dict>
</plist>
"""


def _unit(s: Settings, cmd: list[str]) -> str:
    q = lambda a: '"' + a.replace('"', '\\"') + '"' if " " in a else a  # noqa: E731
    return f"""[Unit]
Description=myStash – shared knowledge base for AI agents
After=network-online.target

[Service]
ExecStart={' '.join(q(a) for a in [*cmd, 'up'])}
Environment=MYSTASH_HOME={s.home}
Environment=PATH={_env_path()}
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
"""


def _vbs(s: Settings, cmd: list[str]) -> str:
    """Hidden restart loop; `mystash stop` creates state/stop to end it."""
    line = " ".join(f'""{a}""' for a in [*cmd, "up"])
    stop = s.state_dir / "stop"
    log = s.logs_dir / "mystash.log"
    return f'''Set sh = CreateObject("WScript.Shell")
Set fs = CreateObject("Scripting.FileSystemObject")
sh.Environment("Process")("MYSTASH_HOME") = "{s.home}"
If fs.FileExists("{stop}") Then fs.DeleteFile "{stop}"
Do
  rc = sh.Run("cmd /c {line} >> ""{log}"" 2>&1", 0, True)
  If rc = 0 Or fs.FileExists("{stop}") Then Exit Do
  WScript.Sleep 5000
Loop
'''


def _run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)


def install(s: Settings) -> Path:
    """Write the service definition for this OS and start it now. Idempotent."""
    f = service_file(s)
    if f is None:
        raise RuntimeError(f"Autostart is not supported on {SYSTEM} – run `mystash up` manually.")
    cmd = mystash_cmd()
    s.logs_dir.mkdir(parents=True, exist_ok=True)
    f.parent.mkdir(parents=True, exist_ok=True)
    if SYSTEM == "Darwin":
        uid = os.getuid()
        _run(["launchctl", "bootout", f"gui/{uid}/{LABEL}"])
        f.write_text(_plist(s, cmd), encoding="utf-8")
        res = _run(["launchctl", "bootstrap", f"gui/{uid}", str(f)])
        if res.returncode != 0 and "already" not in res.stderr.lower():
            raise RuntimeError(f"launchctl bootstrap failed: {res.stderr.strip()}")
    elif SYSTEM == "Linux":
        f.write_text(_unit(s, cmd), encoding="utf-8")
        for c in (["daemon-reload"], ["enable", "--now", SYSTEMD_UNIT], ["restart", SYSTEMD_UNIT]):
            res = _run(["systemctl", "--user", *c])
            if res.returncode != 0:
                raise RuntimeError(f"systemctl --user {' '.join(c)} failed: {res.stderr.strip()}")
    else:
        f.write_text(_vbs(s, cmd), encoding="utf-8")
        start(s)
    return f


def uninstall(s: Settings) -> bool:
    f = service_file(s)
    if not f or not f.exists():
        return False
    stop(s)
    if SYSTEM == "Linux":
        _run(["systemctl", "--user", "disable", SYSTEMD_UNIT])
    f.unlink()
    if SYSTEM == "Linux":
        _run(["systemctl", "--user", "daemon-reload"])
    return True


def start(s: Settings) -> None:
    if is_installed(s):
        if SYSTEM == "Darwin":
            _run(["launchctl", "kickstart", f"gui/{os.getuid()}/{LABEL}"])
        elif SYSTEM == "Linux":
            _run(["systemctl", "--user", "start", SYSTEMD_UNIT])
        else:
            subprocess.Popen(["wscript", str(service_file(s))], creationflags=_detached_flags())
        return
    spawn_detached(s)


def stop(s: Settings) -> None:
    if SYSTEM == "Darwin" and is_installed(s):
        target = f"gui/{os.getuid()}/{LABEL}"
        _run(["launchctl", "bootout", target])
        wait_until(lambda: _run(["launchctl", "print", target]).returncode != 0, 15)  # bootout is asynchronous
        # stopped until next login / `mystash start`; the plist stays, so it starts again at login
        return
    if SYSTEM == "Linux" and is_installed(s):
        _run(["systemctl", "--user", "stop", SYSTEMD_UNIT])
        return
    if SYSTEM == "Windows":
        s.state_dir.mkdir(parents=True, exist_ok=True)
        (s.state_dir / "stop").write_text("stop", encoding="utf-8")
    pid_file = s.state_dir / "mystash.pid"
    if pid_file.exists():
        try:
            pid = int(pid_file.read_text().strip())
            if SYSTEM == "Windows":
                _run(["taskkill", "/PID", str(pid), "/T", "/F"])
            else:
                os.kill(pid, 15)
        except (ValueError, OSError):
            pass


def restart(s: Settings) -> None:
    if SYSTEM == "Darwin" and is_installed(s):
        uid = os.getuid()
        res = _run(["launchctl", "kickstart", "-k", f"gui/{uid}/{LABEL}"])
        if res.returncode != 0:  # not loaded (after `mystash stop`) → load again
            _run(["launchctl", "bootstrap", f"gui/{uid}", str(service_file(s))])
        return
    if SYSTEM == "Linux" and is_installed(s):
        _run(["systemctl", "--user", "restart", SYSTEMD_UNIT])
        return
    stop(s)
    wait_until(lambda: health(s) is None, 15)
    start(s)


def _detached_flags() -> int:
    return getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) \
        | getattr(subprocess, "CREATE_NO_WINDOW", 0)


def spawn_detached(s: Settings) -> None:
    s.logs_dir.mkdir(parents=True, exist_ok=True)
    log = open(s.logs_dir / "mystash.log", "ab")  # noqa: SIM115 – handed to the child
    kw: dict = {"stdout": log, "stderr": log, "stdin": subprocess.DEVNULL,
                "env": {**os.environ, "MYSTASH_HOME": str(s.home)}}
    if SYSTEM == "Windows":
        kw["creationflags"] = _detached_flags()
    else:
        kw["start_new_session"] = True
    subprocess.Popen([*mystash_cmd(), "up"], **kw)


def wait_until(cond, timeout: float, step: float = 0.5) -> bool:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(step)
    return cond()


def ensure_running(s: Settings, timeout: float = 25) -> bool:
    """Make sure the local hub answers; start it if needed. Safe when several AI clients call it at once."""
    if health(s):
        return True
    if not s.is_local_only and s.host not in ("0.0.0.0", "::"):
        return False  # remote hub – nothing to start here
    s.state_dir.mkdir(parents=True, exist_ok=True)
    lock = s.state_dir / "starting.lock"
    try:
        if lock.exists() and time.time() - lock.stat().st_mtime > 60:
            lock.unlink()  # stale lock after a crash
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.close(fd)
        owner = True
    except FileExistsError:
        owner = False  # another client is starting it – just wait
    try:
        if owner and not port_busy(s.host, s.port):
            start(s)
        return wait_until(lambda: health(s) is not None, timeout)
    finally:
        if owner:
            lock.unlink(missing_ok=True)
