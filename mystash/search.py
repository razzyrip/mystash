"""myStash search – fast, precise, with a compact result for AI agents.

1. Candidates from qmd (BM25 + vectors; rerank only in `deep` mode) → qmd CLI (BM25) → built-in search.
2. An exact match of a page name / title / alias always wins (`LoginScreen`, `checkout`).
3. Status weights (verified/confirmed up, draft down, obsolete hidden); generated pages
   (log, _health, catalog, raw/) only on request; navigation pages (index, AGENTS, status, hub docs) demoted.
4. Result: path, title, type, status, summary, section and a short snippet – the AI then reads only what it needs.
"""
from __future__ import annotations

import json
import math
import logging
import re
import shutil
import subprocess

import httpx

from .catalog import STATUS_WEIGHT, Catalog, PageInfo, fold, is_generated, is_nav, is_tool_doc, words
from .store import StashError, StashStore

log = logging.getLogger(__name__)
_NORM = re.compile(r"[^a-z0-9]+")
SNIPPET_CHARS = 220
# Words that carry no meaning in a query (English + Czech/Slovak without diacritics – queries are folded).
STOP_WORDS = set("""a an and are as at be by can could did do does for from had has have how i in is it its
me my of on or our should so that the their them then there these this to was we were what when where which
who why will with would you your about into does do any all
a aby ale ani co jak jake jaky je jsou k kde kdy ktera ktere ktery na nebo o od po pro proc s se si ta ten to
u v ve z za ze jsme mame mam muzu muze""".split())


def _stem(word: str) -> str:
    """Very light stemming: 'payments' / 'payment' / 'paying' share a prefix (substring match does the rest)."""
    return word[:max(4, len(word) - 3)] if len(word) > 5 else word


def _norm(path: str) -> str:
    return _NORM.sub("-", path.lower()).strip("-")


class Searcher:
    def __init__(self, store: StashStore, qmd_url: str, qmd_bin: str, collection: str,
                 catalog: Catalog | None = None):
        self.store = store
        self.catalog = catalog or Catalog(store)
        self.qmd_url = qmd_url.rstrip("/")
        self.qmd_bin = qmd_bin
        self.collection = collection

    # ---------- engines (return [{path, score, line}]) ----------
    def _resolve(self, file: str) -> str | None:
        rel = re.sub(r"^qmd://[^/]+/", "", file or "")
        pages = self.catalog.pages
        if rel in pages:
            return rel
        for r in pages:
            if r.lower() == rel.lower() or _norm(r) == _norm(rel):
                return r
        return None

    @staticmethod
    def _items(payload) -> list[dict]:
        if isinstance(payload, dict):
            for key in ("results", "documents", "items"):
                if isinstance(payload.get(key), list):
                    return payload[key]
            return []
        return payload if isinstance(payload, list) else []

    def _from_qmd(self, items: list[dict]) -> list[dict]:
        out = []
        for it in items:
            if isinstance(it, dict) and (path := self._resolve(str(it.get("file") or it.get("path") or ""))):
                line = it.get("line")
                out.append({"path": path, "score": float(it.get("score") or 0),
                            "line": int(line) - 1 if isinstance(line, int) and line > 0 else None})
        return out

    def _qmd_http(self, query: str, limit: int, deep: bool) -> tuple[list[dict], str]:
        body = {"searches": [{"type": "lex", "query": query}, {"type": "vec", "query": query}],
                "collections": [self.collection], "limit": limit, "rerank": deep}
        r = httpx.post(f"{self.qmd_url}/query", json=body, timeout=60 if deep else 15)
        r.raise_for_status()
        return self._from_qmd(self._items(r.json())), "qmd-deep" if deep else "qmd"

    def _qmd_cli(self, query: str, limit: int, deep: bool) -> tuple[list[dict], str]:
        if not shutil.which(self.qmd_bin):
            raise FileNotFoundError(self.qmd_bin)
        res = subprocess.run([self.qmd_bin, "search", query, "--json", "-n", str(limit), "-c", self.collection],
                             capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
        if res.returncode != 0:
            raise RuntimeError(res.stderr.strip())
        return self._from_qmd(self._items(json.loads(res.stdout or "[]"))), "qmd-bm25"

    def _builtin(self, query: str, limit: int, deep: bool) -> tuple[list[dict], str]:
        """Keyword search without qmd: stop words dropped, light stemming, IDF weights, title/summary boost.
        Pages matching more of the query terms rank first; at least half of the terms must match."""
        terms = list(dict.fromkeys(_stem(w) for w in words(query) if len(w) > 1 and w not in STOP_WORDS))
        if not terms:
            terms = list(dict.fromkeys(_stem(w) for w in words(query) if len(w) > 1))
        if not terms:
            return [], "builtin"
        pages = self.catalog.pages
        docs = {r: (fold(i.body), fold(f"{r} {i.title} {i.summary} {' '.join(i.aliases)} {' '.join(i.tags)}"))
                for r, i in pages.items()}
        n = max(1, len(docs))
        idf = {t: math.log(1 + n / (1 + sum(1 for low, head in docs.values() if t in low or t in head)))
               for t in terms}
        need = max(1, math.ceil(len(terms) / 2))
        scored = []
        for r, (low, head) in docs.items():
            hits = [t for t in terms if t in low or t in head]
            if len(hits) < need:
                continue
            score = sum(idf[t] * (math.log1p(low.count(t)) + 3 * math.log1p(head.count(t))) for t in hits)
            scored.append({"path": r, "score": score * len(hits) / len(terms), "line": None})
        scored.sort(key=lambda x: -x["score"])
        top = scored[0]["score"] if scored and scored[0]["score"] > 0 else 1
        return [{**s, "score": s["score"] / top} for s in scored[:limit]], "builtin"

    # ---------- result ----------
    @staticmethod
    def _snippet(info: PageInfo, line: int | None, query: str) -> tuple[str | None, str]:
        lines = info.body.splitlines()
        idx = None
        if line is not None and line >= info.fm_lines:
            idx = line - info.fm_lines
        if idx is None or idx >= len(lines):
            terms = [t for t in words(query) if len(t) > 2]
            idx = next((i for i, ln in enumerate(lines) if ln.strip() and not ln.startswith("#")
                        and any(t in fold(ln) for t in terms)), None)
        if idx is None:
            text = info.summary or next((ln for ln in lines if ln.strip() and not ln.startswith("#")), "")
            return None, text.strip()[:SNIPPET_CHARS]
        parts = [ln.strip() for ln in lines[idx: idx + 4] if ln.strip() and not ln.startswith("#")]
        return info.section_at(idx + info.fm_lines), " ".join(parts)[:SNIPPET_CHARS]

    def search(self, query: str, project: str | None = None, limit: int = 8, type: str | None = None,
               status: str | None = None, deep: bool = False, include_meta: bool = False) -> list[dict]:
        if not query.strip():
            raise StashError("Empty query.")
        fetch = min(60, max(limit * 6, 20))
        found: list[dict] = []
        engine = "none"
        for fn in (self._qmd_http, self._qmd_cli, self._builtin):
            try:
                found, engine = fn(query, fetch, deep)
                break
            except Exception as e:  # noqa: BLE001 – fall back to the next engine
                log.info("search engine %s unavailable: %s", fn.__name__, e)

        cand: dict[str, dict] = {}
        for f in found:
            c = cand.setdefault(f["path"], {"score": 0.0, "line": f["line"], "exact": 0.0})
            c["score"] = max(c["score"], f["score"])
        for path, boost in self.catalog.exact_matches(query, project):
            c = cand.setdefault(path, {"score": 0.0, "line": None, "exact": 0.0})
            c["exact"] = max(c["exact"], boost)

        results = []
        for path, c in cand.items():
            info = self.catalog.get(path)
            if info is None:
                continue
            if project and self.store.project_of(path) not in (project, None):
                continue
            if type and info.type != type:
                continue
            if status and info.status != status:
                continue
            if info.status == "obsolete" and status != "obsolete":
                continue
            generated = is_generated(path)
            if generated and not include_meta:
                continue
            score = (c["score"] + c["exact"]) * STATUS_WEIGHT.get(info.status or "", 1.0)
            if is_nav(path) and not include_meta and not c["exact"]:
                score *= 0.5
            if project and self.store.project_of(path) is None and not c["exact"]:
                score *= 0.25 if is_tool_doc(path) else 0.7  # shared pages are less specific for a project query
            section, snippet = self._snippet(info, c["line"], query)
            results.append({**info.brief(), "section": section, "snippet": snippet,
                            "score": round(score, 3), "engine": "exact" if c["exact"] and not c["score"] else engine})
        results.sort(key=lambda x: -x["score"])
        results = results[:limit]
        if not type and not status:
            for a in self.store.list_assets(project=project, query=query, limit=2):
                if a.get("description"):
                    results.append({"path": a["path"], "title": a["description"], "type": "asset", "status": None,
                                    "summary": a["description"], "section": None, "snippet": a.get("embed", ""),
                                    "score": 0, "engine": "assets"})
        return results
