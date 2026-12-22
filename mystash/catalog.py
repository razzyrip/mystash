"""Page catalog: in-memory metadata of all pages (title, type, status, summary, aliases, links, headings).

Shared basis for search (exact title/alias match, status weights), reading (outline, links, backlinks),
the duplicate guard on write, and lint. Refreshes itself when files change (signature from mtime).
"""
from __future__ import annotations

import difflib
import re
import threading
import time
import unicodedata
from dataclasses import dataclass, field
from pathlib import PurePosixPath

from .store import HEADING_RE, SPECIAL_PAGES, WikiError, WikiStore, split_frontmatter

WIKILINK_RE = re.compile(r"(!?)\[\[([^\]|#^\\]+)(?:\\?[#^][^\]|]*)?(?:\\?\|[^\]]*)?\]\]")
CODE_RE = re.compile(r"```.*?```|`[^`\n]*`", re.S)
WORD_RE = re.compile(r"[a-z0-9_]+")

# Generated and navigation pages – shown in search only when explicitly asked for.
GENERATED_NAMES = {"log.md", "_health.md", "catalog.md"}
NAV_NAMES = SPECIAL_PAGES | {"_index.md"}
# Share of common 5-word text shingles above which pages are duplicates (pages from the same template share ~50 %).
DUP_CONTENT = 0.65
STATUS_WEIGHT = {"confirmed": 1.2, "verified": 1.15, "draft": 0.9, "mismatch": 0.8, "obsolete": 0.3}


def fold(text: str) -> str:
    """Lowercase without diacritics (queries match with or without accents)."""
    return "".join(c for c in unicodedata.normalize("NFKD", str(text).lower()) if not unicodedata.combining(c))


def words(text: str) -> list[str]:
    return WORD_RE.findall(fold(text))


def split_camel(name: str) -> str:
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", name)


def is_generated(rel: str) -> bool:
    p = PurePosixPath(rel)
    return p.name in GENERATED_NAMES or "raw" in p.parts or "templates" in p.parts


def is_nav(rel: str) -> bool:
    return PurePosixPath(rel).name in NAV_NAMES


def is_tool_doc(rel: str) -> bool:
    """Docs of myStash itself (contain made-up examples) – not domain knowledge."""
    return rel.startswith("shared/mystash/")


@dataclass
class PageInfo:
    path: str
    title: str
    type: str | None
    status: str | None
    summary: str
    aliases: list[str]
    tags: list[str]
    source: str
    updated: str
    size: int
    links: list[str]          # [[link]] targets as written
    headings: list[tuple[int, str, int]]   # (level, heading, 0-based line number in the file)
    body: str = field(repr=False, default="")
    fm_lines: int = 0                      # number of frontmatter lines (body starts at this line)

    @property
    def stem(self) -> str:
        return PurePosixPath(self.path).stem

    def names(self) -> set[str]:
        """All page names for exact matching (no diacritics, lowercase)."""
        out = {fold(self.stem), fold(self.title)} | {fold(a) for a in self.aliases}
        return {n.strip() for n in out if n.strip()}

    def section_at(self, file_line: int) -> str | None:
        last = None
        for _, h, ln in self.headings:
            if ln > file_line:
                break
            last = h
        return last

    def brief(self) -> dict:
        return {"path": self.path, "title": self.title, "type": self.type, "status": self.status,
                "summary": self.summary}


class Catalog:
    def __init__(self, store: WikiStore):
        self.store = store
        self._lock = threading.Lock()
        self._sig: tuple | None = None
        self._pages: dict[str, PageInfo] = {}
        self._by_stem: dict[str, list[str]] = {}
        self._backlinks: dict[str, set[str]] = {}
        self._checked_at = 0.0
        self.ttl_s = 2.0  # edits made directly in the files (e.g. in Obsidian) show up within ttl

    def invalidate(self) -> None:
        self._checked_at = 0.0

    def _signature(self) -> tuple:
        items = []
        for p, r in self.store.iter_pages():
            st = p.stat()
            items.append((r, st.st_mtime_ns, st.st_size))
        return tuple(items)

    @staticmethod
    def _parse(rel: str, text: str) -> PageInfo:
        try:
            meta, body = split_frontmatter(text)
        except WikiError:
            meta, body = None, text
        meta = meta or {}

        def as_list(v) -> list[str]:
            if v is None:
                return []
            return [str(x) for x in (v if isinstance(v, list) else [v]) if str(x).strip()]

        offset = text[: len(text) - len(body)].count("\n")
        headings, title = [], None
        for i, line in enumerate(body.splitlines()):
            m = HEADING_RE.match(line)
            if m:
                headings.append((len(m.group(1)), m.group(2).strip(), i + offset))
                if title is None and len(m.group(1)) == 1:
                    title = m.group(2).strip()
        links = [m.group(2).strip() for m in WIKILINK_RE.finditer(CODE_RE.sub("", body)) if not m.group(1)]
        return PageInfo(
            path=rel, title=str(meta.get("title") or title or PurePosixPath(rel).stem),
            type=str(meta["type"]) if meta.get("type") else None,
            status=str(meta["status"]) if meta.get("status") else None,
            summary=str(meta.get("summary") or "").strip(), aliases=as_list(meta.get("aliases")),
            tags=as_list(meta.get("tags")), source=str(meta.get("source") or "").strip(),
            updated=str(meta.get("updated") or ""), size=len(text.encode("utf-8")),
            links=links, headings=headings, body=body, fm_lines=offset)

    def refresh(self) -> None:
        if self._sig is not None and time.monotonic() - self._checked_at < self.ttl_s:
            return
        sig = self._signature()
        self._checked_at = time.monotonic()
        with self._lock:
            if sig == self._sig:
                return
            pages: dict[str, PageInfo] = {}
            for p, r in self.store.iter_pages():
                pages[r] = self._parse(r, p.read_text(encoding="utf-8", errors="replace"))
            by_stem: dict[str, list[str]] = {}
            for r in pages:
                by_stem.setdefault(PurePosixPath(r).stem, []).append(r)
            self._pages, self._by_stem = pages, by_stem
            backlinks: dict[str, set[str]] = {}
            for r, info in pages.items():
                for target in info.links:
                    for t in self.resolve_link(target):
                        if t != r:
                            backlinks.setdefault(t, set()).add(r)
            self._backlinks = backlinks
            self._sig = sig

    @property
    def pages(self) -> dict[str, PageInfo]:
        self.refresh()
        return self._pages

    def get(self, rel: str) -> PageInfo | None:
        return self.pages.get(rel)

    def resolve_link(self, target: str) -> list[str]:
        t = target.strip().removesuffix(".md")
        if f"{t}.md" in self._pages:
            return [f"{t}.md"]
        stem = PurePosixPath(t).stem
        return [r for r in self._by_stem.get(stem, []) if r.removesuffix(".md").endswith(t)]

    def links_of(self, rel: str) -> list[dict]:
        info = self.get(rel)
        if not info:
            return []
        out, seen = [], set()
        for target in info.links:
            for t in self.resolve_link(target):
                if t not in seen and t != rel:
                    seen.add(t)
                    out.append({"path": t, "title": self._pages[t].title})
        return out

    def backlinks_of(self, rel: str) -> list[dict]:
        self.refresh()
        return [{"path": r, "title": self._pages[r].title}
                for r in sorted(self._backlinks.get(rel, ())) if not is_generated(r)]

    # ---------- exact match (search) ----------
    def exact_matches(self, query: str, project: str | None = None) -> list[tuple[str, float]]:
        """Pages whose name/title/alias equals the query or is contained in it."""
        q = fold(query).strip()
        qwords = set(words(query))
        out = []
        for r, info in self.pages.items():
            if project and self.store.project_of(r) not in (project, None):
                continue
            if is_generated(r):
                continue
            names = info.names()
            if q in names:
                out.append((r, 3.0))
            elif any(len(n) >= 3 and (" " not in n and n in qwords or " " in n and f" {n} " in f" {q} ") for n in names):
                out.append((r, 2.0))
        return out

    # ---------- duplicate guard ----------
    def similar(self, rel: str, title: str, aliases: list[str], body: str, project: str | None,
                limit: int = 5) -> list[dict]:
        new_names = {fold(PurePosixPath(rel).stem), fold(title)} | {fold(a) for a in aliases}
        new_names = {n for n in new_names if n}
        new_shingles = _shingles(body)
        hits = []
        for r, info in self.pages.items():
            if r == rel or is_generated(r) or is_nav(r) or is_tool_doc(r) or self.store.project_of(r) != project:
                continue
            reason = None
            names = info.names()
            if new_names & names:
                reason = "same name/alias"
            else:
                ratio = max((difflib.SequenceMatcher(None, a, b).ratio() for a in new_names for b in names), default=0)
                if ratio >= 0.88:
                    reason = f"similar name ({ratio:.0%})"
            if reason is None and new_shingles:
                overlap = _jaccard(new_shingles, _shingles(info.body))
                if overlap >= DUP_CONTENT:
                    reason = f"similar content ({overlap:.0%})"
            if reason:
                hits.append({**info.brief(), "why": reason})
        return hits[:limit]

    def duplicates(self, project: str | None = None) -> list[dict]:
        """Pairs of similar pages (for lint)."""
        items = [(r, i) for r, i in self.pages.items()
                 if not is_generated(r) and not is_nav(r) and not is_tool_doc(r)
                 and (not project or self.store.project_of(r) == project)]
        sh = {r: _shingles(i.body) for r, i in items}
        out = []
        for a in range(len(items)):
            ra, ia = items[a]
            for b in range(a + 1, len(items)):
                rb, ib = items[b]
                if self.store.project_of(ra) != self.store.project_of(rb):
                    continue
                if ia.type == ib.type and ia.names() & ib.names():
                    out.append({"a": ra, "b": rb, "why": "same name/alias"})
                    continue
                j = _jaccard(sh[ra], sh[rb])
                if j >= DUP_CONTENT:
                    out.append({"a": ra, "b": rb, "why": f"similar content ({j:.0%})"})
        return out


def _shingles(text: str, n: int = 5) -> set[int]:
    w = words(CODE_RE.sub(" ", text))
    return {hash(tuple(w[i:i + n])) for i in range(max(0, len(w) - n + 1))}


def _jaccard(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / min(len(a), len(b)) if min(len(a), len(b)) >= 20 else 0.0


def section_of(text: str, heading: str) -> str | None:
    """Section text (incl. heading and subsections) by heading – exact match, otherwise the first containing it."""
    lines = text.splitlines()
    target = fold(heading.strip().lstrip("#").strip())
    found = [(i, len(m.group(1)), fold(m.group(2).strip())) for i, line in enumerate(lines)
             if (m := HEADING_RE.match(line))]
    pick = next((f for f in found if f[2] == target), None) or next((f for f in found if target in f[2]), None)
    if not pick:
        return None
    start, level, _ = pick
    end = next((i for i, lv, _ in found if i > start and lv <= level), len(lines))
    return "\n".join(lines[start:end]).strip() + "\n"
