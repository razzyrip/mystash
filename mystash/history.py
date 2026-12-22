"""Change history (snapshots) – a hidden git repository on the server only.

Users never touch git. After every write (and periodically, to catch edits made
directly in the files, e.g. in Obsidian) the hub snapshots the `content/` folder.
"""
from __future__ import annotations

import subprocess
import threading
from pathlib import Path

from .store import StashError, StashStore

_GIT_ID = ["-c", "user.name=mystash", "-c", "user.email=mystash@localhost"]


class History:
    def __init__(self, git_dir: Path, work_tree: Path):
        self.git_dir = Path(git_dir)
        self.work_tree = Path(work_tree)
        self._lock = threading.Lock()

    def _git(self, *args: str, check: bool = True) -> str:
        cmd = ["git", f"--git-dir={self.git_dir}", f"--work-tree={self.work_tree}", *_GIT_ID, *args]
        res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if check and res.returncode != 0:
            raise RuntimeError(f"git {' '.join(args)} failed: {res.stderr.strip()}")
        return res.stdout

    def ensure(self) -> None:
        if not (self.git_dir / "HEAD").exists():
            self.git_dir.mkdir(parents=True, exist_ok=True)
            self._git("init", "-q")
            self._git("config", "core.quotepath", "false")
            exclude = self.git_dir / "info" / "exclude"
            exclude.parent.mkdir(parents=True, exist_ok=True)
            exclude.write_text(".obsidian/workspace*.json\n.trash/\n.tmp-*\n.DS_Store\n", encoding="utf-8")

    def snapshot(self, message: str) -> str | None:
        """Save the current state; return the snapshot id, or None if nothing changed."""
        with self._lock:
            self.ensure()
            self._git("add", "-A")
            if not self._git("status", "--porcelain"):
                return None
            self._git("commit", "-q", "-m", message)
            return self._git("rev-parse", "--short", "HEAD").strip()

    def log(self, rel: str | None = None, limit: int = 20) -> list[dict]:
        self.ensure()
        args = ["log", f"-n{limit}", "--date=iso-strict", "--format=%h%x1f%ad%x1f%s"]
        if rel:
            args += ["--", rel]
        out = self._git(*args, check=False)
        rows = []
        for line in out.splitlines():
            parts = line.split("\x1f")
            if len(parts) == 3:
                rows.append({"snapshot": parts[0], "date": parts[1], "message": parts[2]})
        return rows

    def show(self, rel: str, snapshot: str) -> bytes:
        self.ensure()
        cmd = ["git", f"--git-dir={self.git_dir}", "show", f"{snapshot}:{rel}"]
        res = subprocess.run(cmd, capture_output=True)
        if res.returncode != 0:
            raise StashError(f"Snapshot {snapshot} does not contain {rel}.")
        return res.stdout

    def restore(self, store: StashStore, rel: str, snapshot: str, author: str) -> dict:
        page = store.read(rel)
        old = self.show(page["path"], snapshot).decode("utf-8")
        result = store.write(page["path"], old, author, f"restored from snapshot {snapshot}", action="restore")
        self.snapshot(f"restore {page['path']} <- {snapshot} ({author})")
        return result
