"""After a content change: snapshot + qmd reindex + web rebuild (Quartz), debounced."""
from __future__ import annotations

import logging
import shutil
import subprocess
import threading
import time
from pathlib import Path

from .history import History
from .metrics import parse_qmd_status
from .state import read_state, write_state

log = logging.getLogger(__name__)


class Rebuilder:
    def __init__(self, history: History, qmd_bin: str, quartz_cmd: str, delay_s: float,
                 state_dir: Path | None = None):
        self.history = history
        self.qmd_bin = qmd_bin
        self.quartz_cmd = quartz_cmd
        self.delay_s = delay_s
        self._timer: threading.Timer | None = None
        self._lock = threading.Lock()
        self._run_lock = threading.Lock()
        self._pending: list[str] = []
        self.pre_hooks: list = []  # called before the snapshot (e.g. generating catalog.md)
        self.last_status: dict = {}
        self.on_done = None  # callback(duration_s) – load metrics
        self.state_dir = state_dir
        prev = read_state(state_dir, "rebuild") if state_dir else {}
        self._state: dict = {"phase": "idle", "due_at": None, "scheduled_at": None, "started_at": None,
                             "finished_at": prev.get("finished_at"), "last_duration_s": prev.get("last_duration_s"),
                             "pending": 0, "qmd": prev.get("qmd")}
        self._save()

    def _save(self, **changes) -> None:
        self._state.update(changes)
        if self.state_dir:
            try:
                write_state(self.state_dir, "rebuild", self._state)
            except OSError as e:
                log.warning("cannot save rebuild state: %s", e)

    def schedule(self, message: str) -> None:
        with self._lock:
            self._pending.append(message)
            if self._timer:
                self._timer.cancel()
            self._timer = threading.Timer(self.delay_s, self.run)
            self._timer.daemon = True
            self._timer.start()
            now = time.time()
            if self._state["phase"] != "running":
                self._save(phase="waiting", scheduled_at=now, due_at=now + self.delay_s, pending=len(self._pending))
            else:
                self._save(due_at=now + self.delay_s, pending=len(self._pending))

    def _cmd(self, name: str, cmd: list[str] | str, shell: bool = False) -> None:
        res = subprocess.run(cmd, shell=shell, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800)
        self.last_status[name] = "ok" if res.returncode == 0 else f"error: {res.stderr.strip()[-300:]}"
        if res.returncode != 0:
            log.warning("%s failed: %s", name, res.stderr.strip()[-500:])

    def qmd_stats(self) -> dict | None:
        """Number of documents and vectors (chunks) in the qmd index – for the capacity gauge."""
        try:
            res = subprocess.run([self.qmd_bin, "status"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
        except (OSError, subprocess.SubprocessError):
            return None
        return parse_qmd_status(res.stdout) or None

    def ensure_qmd_stats(self) -> None:
        """After startup, fill in qmd stats in the background if no rebuild has saved them yet."""
        if self._state.get("qmd") or not shutil.which(self.qmd_bin):
            return

        def fill() -> None:
            stats = self.qmd_stats()
            if stats:
                with self._run_lock:
                    self._save(qmd=stats)

        threading.Thread(target=fill, name="qmd-stats", daemon=True).start()

    def run(self) -> dict:
        with self._lock:
            msgs, self._pending = self._pending, []
            self._timer = None
        with self._run_lock:
            started = time.time()
            self._save(phase="running", started_at=started, due_at=None, pending=len(msgs))
            for hook in self.pre_hooks:
                try:
                    hook()
                except Exception as e:  # noqa: BLE001
                    log.warning("pre-hook %s failed: %s", getattr(hook, "__name__", hook), e)
            try:
                self.last_status["snapshot"] = self.history.snapshot("; ".join(msgs)[:500] or "snapshot") or "no changes"
            except Exception as e:  # noqa: BLE001
                self.last_status["snapshot"] = f"error: {e}"
            if shutil.which(self.qmd_bin):
                self._cmd("qmd_update", [self.qmd_bin, "update"])
                self._cmd("qmd_embed", [self.qmd_bin, "embed"])
                self._save(qmd=self.qmd_stats() or self._state.get("qmd"))
            else:
                self.last_status["qmd"] = "qmd is not installed"
            if self.quartz_cmd:
                self._cmd("quartz_build", self.quartz_cmd, shell=True)
            log.info("rebuild done: %s", self.last_status)
            end = time.time()
            with self._lock:
                waiting = self._timer is not None
            self._save(phase="waiting" if waiting else "idle", finished_at=end,
                       last_duration_s=round(end - started, 1), pending=len(self._pending))
            if self.on_done:
                self.on_done(end - started)
            return dict(self.last_status)
