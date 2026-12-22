"""Content rules of one stash: allowed page types and paths/types that must not be written.

Defaults suit most teams. Override them per stash in `content/.mystash/config.yaml`:

    page_types:                 # replaces the default list (use `extra_page_types` to extend it)
      runbook: operational procedure
    extra_page_types:
      api: REST endpoint description
    blocked_dirs: [runs, reviews]       # path segments that may not be created (e.g. raw test-run reports)
    blocked_types: [test-run]
    blocked_hint: Keep run reports in CI artifacts; update only the scenario status page.

The file is re-read automatically when it changes.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

import yaml

META_DIR = ".mystash"

DEFAULT_PAGE_TYPES: dict[str, str] = {
    "overview": "overview of an area or project",
    "domain": "business area – terms, rules, recipes",
    "concept": "one idea or term explained",
    "component": "part of a system (service, module, UI component)",
    "flow": "process across steps, screens or services",
    "howto": "step-by-step guide",
    "reference": "reference table / list / API",
    "convention": "rule or convention (code, tests, writing)",
    "decision": "decision record – context, options, decision, consequences",
    "finding": "observation / mismatch / bug with date and source",
    "incident": "solved problem (symptom → cause → fix)",
}


@dataclass
class Rules:
    page_types: dict[str, str] = field(default_factory=lambda: dict(DEFAULT_PAGE_TYPES))
    blocked_dirs: set[str] = field(default_factory=set)
    blocked_types: set[str] = field(default_factory=set)
    blocked_hint: str = ""

    def is_blocked(self, rel: str, meta: dict | None) -> bool:
        if self.blocked_dirs & set(PurePosixPath(rel).parts[:-1]):
            return True
        return str((meta or {}).get("type") or "") in self.blocked_types

    def blocked_message(self) -> str:
        what = [f"folders {sorted(self.blocked_dirs)}"] if self.blocked_dirs else []
        what += [f"type {sorted(self.blocked_types)}"] if self.blocked_types else []
        msg = f"This stash does not accept new pages in {' or '.join(what)} (see .mystash/config.yaml)."
        return f"{msg} {self.blocked_hint}".strip()


def parse_rules(data: dict | None) -> Rules:
    data = data or {}
    types = data.get("page_types")
    page_types = {str(k): str(v or "") for k, v in types.items()} if isinstance(types, dict) else dict(DEFAULT_PAGE_TYPES)
    extra = data.get("extra_page_types")
    if isinstance(extra, dict):
        page_types.update({str(k): str(v or "") for k, v in extra.items()})
    as_set = lambda v: {str(x) for x in v} if isinstance(v, list) else set()  # noqa: E731
    return Rules(page_types=page_types, blocked_dirs=as_set(data.get("blocked_dirs")),
                 blocked_types=as_set(data.get("blocked_types")), blocked_hint=str(data.get("blocked_hint") or ""))


class RulesFile:
    """Lazily loaded `content/.mystash/config.yaml`, reloaded when its mtime changes."""

    def __init__(self, content_root: Path):
        self.path = Path(content_root) / META_DIR / "config.yaml"
        self._mtime: float | None = -1.0
        self._rules = Rules()

    def get(self) -> Rules:
        mtime = self.path.stat().st_mtime if self.path.exists() else None
        if mtime != self._mtime:
            try:
                data = yaml.safe_load(self.path.read_text(encoding="utf-8")) if mtime is not None else None
            except yaml.YAMLError:
                data = None  # broken file → defaults; lint reports it
            self._rules = parse_rules(data if isinstance(data, dict) else None)
            self._mtime = mtime
        return self._rules
