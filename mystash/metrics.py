"""Hub load (call counts, latency, rebuilds per 5 min) and estimated usage against architecture limits.

The hub writes `state/metrics.json` (server process only – `Metrics.start`); the web reads it for the home page chart.
"""
from __future__ import annotations

import contextvars
import functools
import logging
import re
import threading
import time
from pathlib import Path

from .state import read_state, write_state

log = logging.getLogger(__name__)

BUCKET_S = 300
KEEP_S = 7 * 86400
KINDS = ("search", "read", "write", "other")

# Estimated limits at which the architecture needs to change.
CAPACITY = {
    "pages": (2500, "Quartz web – pages", "full build on every write, contentIndex in the browser, graph"),
    "qmd_chunks": (100_000, "qmd – chunks", "SQLite FTS5 + vectors, chunk ~900 tokens"),
    "project_pages": (5000, "Largest project", "the duplicate guard compares a new page with the whole project"),
    "rebuild_s": (180, "Rebuild time", "delay before a write shows up on the web and in search"),
}

_active: contextvars.ContextVar[bool] = contextvars.ContextVar("metrics_active", default=False)


class Metrics:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[int, dict] = {}
        self._state_dir: Path | None = None
        self._dirty = False

    def start(self, state_dir: Path, flush_s: float = 30) -> None:
        """Enable persistence (server process only; the admin CLI must not overwrite the file)."""
        self._state_dir = state_dir
        for b in read_state(state_dir, "metrics").get("buckets", []):
            if isinstance(b, dict) and "t" in b:
                self._buckets[int(b["t"])] = b

        def loop() -> None:
            while True:
                time.sleep(flush_s)
                self.flush()

        threading.Thread(target=loop, name="metrics-flush", daemon=True).start()

    def _bucket(self, now: float) -> dict:
        t = int(now // BUCKET_S * BUCKET_S)
        b = self._buckets.get(t)
        if b is None:
            b = self._buckets[t] = {"t": t, **{k: 0 for k in KINDS}, "errors": 0, "ms_sum": 0, "ms_max": 0,
                                    "rebuilds": 0, "rebuild_s": 0.0}
        return b

    def record(self, kind: str, duration_s: float, error: bool = False) -> None:
        ms = round(duration_s * 1000)
        with self._lock:
            b = self._bucket(time.time())
            b[kind if kind in KINDS else "other"] += 1
            b["errors"] += int(error)
            b["ms_sum"] += ms
            b["ms_max"] = max(b["ms_max"], ms)
            self._dirty = True

    def record_rebuild(self, duration_s: float) -> None:
        with self._lock:
            b = self._bucket(time.time())
            b["rebuilds"] += 1
            b["rebuild_s"] = round(b["rebuild_s"] + duration_s, 1)
            self._dirty = True

    def snapshot(self) -> dict:
        cutoff = time.time() - KEEP_S
        with self._lock:
            for t in [t for t in self._buckets if t < cutoff]:
                del self._buckets[t]
            return {"bucket_s": BUCKET_S, "buckets": [dict(self._buckets[t]) for t in sorted(self._buckets)]}

    def flush(self) -> None:
        if not self._state_dir or not self._dirty:
            return
        self._dirty = False
        try:
            write_state(self._state_dir, "metrics", self.snapshot())
        except OSError as e:
            log.warning("cannot save metrics: %s", e)


def timed(kind: str):
    """Hub method decorator: counts the call (nested calls only once)."""
    def deco(fn):
        @functools.wraps(fn)
        def wrapper(self, *a, **kw):
            if _active.get():
                return fn(self, *a, **kw)
            token, start, err = _active.set(True), time.perf_counter(), False
            try:
                return fn(self, *a, **kw)
            except Exception:
                err = True
                raise
            finally:
                _active.reset(token)
                self.metrics.record(kind, time.perf_counter() - start, err)
        return wrapper
    return deco


QMD_RE = {"docs": re.compile(r"Total:\s*(\d+)\s*files"), "vectors": re.compile(r"Vectors:\s*(\d+)")}


def parse_qmd_status(text: str) -> dict:
    return {k: int(m.group(1)) for k, rx in QMD_RE.items() if (m := rx.search(text))}


def capacity(content: Path, rebuild: dict) -> list[dict]:
    """Estimated usage in % of CAPACITY (pages from disk, qmd and rebuild time from state/rebuild.json)."""
    per_project: dict[str, int] = {}
    pages = 0
    if content.is_dir():
        for p in content.rglob("*.md"):
            parts = p.relative_to(content).parts
            if any(x.startswith(".") for x in parts):
                continue
            pages += 1
            if len(parts) > 2 and parts[0] == "projects":
                per_project[parts[1]] = per_project.get(parts[1], 0) + 1
    biggest = max(per_project.items(), key=lambda kv: kv[1], default=("", 0))
    qmd = rebuild.get("qmd") or {}
    values = {"pages": pages, "qmd_chunks": qmd.get("vectors"), "project_pages": biggest[1],
              "rebuild_s": rebuild.get("last_duration_s")}
    out = []
    for key, (limit, label, why) in CAPACITY.items():
        v = values[key]
        out.append({"key": key, "label": label, "value": v, "limit": limit, "why": why,
                    "pct": None if v is None else round(100 * v / limit, 1),
                    **({"detail": biggest[0]} if key == "project_pages" and biggest[0] else {})})
    return out
