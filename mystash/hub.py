"""Hub – shared logic for MCP and REST (a single place for the rules)."""
from __future__ import annotations

import contextvars
import hmac
import logging
from pathlib import Path

import yaml

from .config import Settings
from .history import History
from .lint import lint, lint_markdown
from .metrics import Metrics, timed
from .catalog import Catalog, is_generated, section_of
from .rebuild import Rebuilder
from .search import Searcher
from .store import SPECIAL_PAGES, StashError, StashStore, split_frontmatter

log = logging.getLogger(__name__)
current_author: contextvars.ContextVar[str | None] = contextvars.ContextVar("current_author", default=None)

BIG_PAGE = 8000          # chars – stash_read returns larger pages as an outline
WARN_PAGE_BYTES = 12000  # bytes – "split the page" warning
MAX_APPEND = 4000        # chars per append

TOOLS_HINT = """
## How to work with myStash (MCP tools)
1. `stash_search(query, project)` – find pages; each result has `summary`, `section` and `snippet` – often enough.
   An exact name (LoginScreen, alias) always comes first. Filters `type`, `status`; `deep=true` = slower rerank.
2. `stash_read(path, section)` – read only the section you need; a large page without `section` returns an outline.
   Also returns `version`, `links` and `backlinks`.
3. Change: `stash_append_section` (append – preferred; duplicate lines are skipped) or `stash_write_page`
   with `expected_version`. Always show the proposal to the user first and write only after approval.
4. New page: frontmatter `type` (controlled list), `status`, `summary` (1 sentence), `source`, ideally `aliases`;
   at least 1 `[[link]]` to an existing page. If a similar page exists, the hub rejects the write and suggests extending it.
5. Image: REST `POST /api/assets` (curl, see the mystash-capture skill) or `stash_upload_asset` (small files).
6. `stash_history` / `stash_restore` – history and rollback. `stash_lint` – health check.
"""


def rules_exempt(rel: str) -> bool:
    """Pages exempt from the new-page rules (navigation, generated, templates)."""
    return rel.rsplit("/", 1)[-1] in SPECIAL_PAGES or rel.endswith("/_index.md") or is_generated(rel)


class Hub:
    def __init__(self, settings: Settings):
        self.settings = settings
        settings.content.mkdir(parents=True, exist_ok=True)
        self.metrics = Metrics()
        self.store = StashStore(settings.content, settings.max_asset_mb)
        self.history = History(settings.history_dir, settings.content)
        self.catalog = Catalog(self.store)
        self.searcher = Searcher(self.store, settings.qmd_url, settings.qmd_bin, settings.qmd_collection,
                                 self.catalog)
        self.rebuilder = Rebuilder(self.history, settings.qmd_bin, settings.quartz_build_cmd, settings.rebuild_delay_s,
                                   settings.state_dir)
        self.rebuilder.pre_hooks.append(self.write_catalog_pages)
        self.rebuilder.on_done = self.metrics.record_rebuild
        self._tokens: dict[str, str] = {}
        self._tokens_mtime: float | None = None

    # ---------- identity ----------
    def tokens(self) -> dict[str, str]:
        f: Path = self.settings.tokens_file
        mtime = f.stat().st_mtime if f.exists() else None
        if mtime != self._tokens_mtime:
            data = yaml.safe_load(f.read_text(encoding="utf-8")) if f.exists() else None
            self._tokens = {str(k): str(v) for k, v in ((data or {}).get("tokens") or {}).items()}
            self._tokens_mtime = mtime
        return self._tokens

    @property
    def auth_enabled(self) -> bool:
        return bool(self.tokens())

    def author_for_token(self, token: str | None) -> str | None:
        if not token:
            return None
        for known, name in self.tokens().items():
            if hmac.compare_digest(known, token):
                return name
        return None

    def author(self, explicit: str | None = None) -> str:
        a = current_author.get()
        if a:
            return a
        if not self.auth_enabled and explicit and explicit.strip():
            return explicit.strip()[:60]
        return "anonymous"

    # ---------- operations ----------
    def projects(self) -> list[str]:
        d = self.settings.content / "projects"
        return sorted(p.name for p in d.iterdir() if p.is_dir() and not p.name.startswith(".")) if d.exists() else []

    @timed("other")
    def guide(self, project: str | None = None) -> str:
        parts = []
        root = self.settings.content / "AGENTS.md"
        if root.exists():
            parts.append(root.read_text(encoding="utf-8"))
        if project:
            p = self.settings.content / "projects" / project / "AGENTS.md"
            if p.exists():
                parts.append(f"\n\n# Project rules: {project}\n\n" + p.read_text(encoding="utf-8"))
            elif project not in self.projects():
                parts.append(f"\n\n> Project `{project}` does not exist yet. Create it: `projects/{project}/` from templates/.")
        parts.append(TOOLS_HINT)
        types = self.store.rules.get().page_types
        parts.append("Allowed page types (`type`): " + "; ".join(f"`{k}` – {v}" for k, v in types.items()))
        parts.append("Projects: " + (", ".join(self.projects()) or "none"))
        return "\n".join(parts)

    @timed("search")
    def search(self, query: str, project: str | None = None, limit: int = 8, type: str | None = None,
               status: str | None = None, deep: bool = False) -> list[dict]:
        return self.searcher.search(query, project or None, max(1, min(int(limit), 30)), type=type or None,
                                    status=status or None, deep=bool(deep))

    @timed("read")
    def read(self, path: str, section: str | None = None, full: bool = True) -> dict:
        page = self.store.read(path)
        rel, content = page["path"], page["content"]
        info = self.catalog.get(rel)
        out = {"path": rel, "version": page["version"], "frontmatter": page["frontmatter"],
               "links": self.catalog.links_of(rel), "backlinks": self.catalog.backlinks_of(rel)}
        if section:
            text = section_of(content, section)
            if text is None:
                heads = [h for _, h, _ in info.headings] if info else []
                raise StashError(f"Section '{section}' not found on page {rel}. Sections: {heads[:40]}")
            return {**out, "section": section, "content": text}
        if full or len(content) <= BIG_PAGE or info is None:
            return {**out, "content": content}
        lines = content.splitlines()
        outline = []
        for i, (lvl, head, ln) in enumerate(info.headings):
            end = next((l2 for lv2, _, l2 in info.headings[i + 1:] if lv2 <= lvl), len(lines))
            outline.append({"level": lvl, "heading": head, "chars": len("\n".join(lines[ln:end]))})
        first = info.headings[1][2] if len(info.headings) > 1 else info.fm_lines
        intro = "\n".join(lines[info.fm_lines:max(first, info.fm_lines)]).strip()[:1500]
        return {**out, "summary": info.summary, "chars": len(content), "outline": outline, "intro": intro,
                "content": None,
                "note": f"The page has {len(content)} chars – read only the section you need: stash_read(path, section=...) "
                        "or the whole page: stash_read(path, full=true)."}

    @timed("other")
    def list_pages(self, **kw) -> list[dict]:
        rows = self.store.list_pages(**{k: v for k, v in kw.items() if v})
        for r in rows:
            info = self.catalog.get(r["path"])
            r["summary"] = info.summary if info else ""
        return rows

    # ---------- write rules ----------
    def check_new_page(self, rel: str, content: str, allow_duplicate_reason: str | None) -> None:
        meta, body = split_frontmatter(content)
        if meta is None:
            return  # the store returns a readable error (missing frontmatter)
        problems = []
        t = str(meta.get("type") or "")
        if t not in self.store.rules.get().page_types:
            problems.append(f"`type` must be one of: {', '.join(self.store.rules.get().page_types)} (got '{t}')")
        summary = str(meta.get("summary") or "").strip()
        if not 10 <= len(summary) <= 300:
            problems.append("`summary` = one sentence of 10–300 chars: what the page contains and what it is for")
        if not str(meta.get("source") or "").strip():
            problems.append("`source` = where the knowledge comes from (code/test/app/person + date)")
        info = Catalog._parse(rel, content)
        self.catalog.refresh()
        has_pages = any(not rules_exempt(r) for r in self.catalog.pages)
        if has_pages and not any(self.catalog.resolve_link(l) for l in info.links):
            problems.append("missing a `[[link]]` to an existing page (e.g. the parent topic)")
        if problems:
            raise StashError(f"New page {rel} does not meet the myStash rules:\n- " + "\n- ".join(problems)
                            + "\nSee stash_guide (AGENTS.md) and templates/.")
        if allow_duplicate_reason and allow_duplicate_reason.strip():
            return
        similar = self.catalog.similar(rel, info.title, info.aliases, body, self.store.project_of(rel))
        if similar:
            cands = "\n".join(f"- {c['path']} – {c['title']} ({c['why']})" for c in similar)
            raise StashError(
                f"A similar page already exists – do not create a duplicate, extend it instead (stash_append_section):\n{cands}\n"
                "If it really is a different topic, send allow_duplicate_reason with an explanation.")

    def page_warnings(self, rel: str, content: str) -> list[str]:
        if rules_exempt(rel):
            return []
        try:
            meta, _ = split_frontmatter(content)
        except StashError:
            return []
        meta = meta or {}
        w = []
        if not str(meta.get("summary") or "").strip():
            w.append("missing `summary` (1 sentence) – add it on the next edit")
        if meta.get("type") and str(meta["type"]) not in self.store.rules.get().page_types:
            w.append(f"type '{meta['type']}' is not in the controlled list: {', '.join(self.store.rules.get().page_types)}")
        size = len(content.encode("utf-8"))
        if size > WARN_PAGE_BYTES:
            w.append(f"the page has {size // 1000} kB – consider splitting it (1 topic, ~8 kB)")
        return w

    @timed("write")
    def write(self, path: str, content: str, reason: str, expected_version: str | None = None,
              author: str | None = None, allow_duplicate_reason: str | None = None) -> dict:
        who = self.author(author)
        p = self.store.page_path(path)
        rel = self.store.rel(p)
        if not p.exists() and not rules_exempt(rel):
            self.check_new_page(rel, content, allow_duplicate_reason)
            if allow_duplicate_reason and allow_duplicate_reason.strip():
                reason = f"{reason} [duplicate allowed: {allow_duplicate_reason.strip()[:200]}]"
        res = self.store.write(path, content, who, reason, expected_version or None)
        self.catalog.invalidate()
        self.rebuilder.schedule(f"{'create' if res['created'] else 'update'} {res['path']} ({who})")
        warnings = self.page_warnings(res["path"], content)
        return {**res, "warnings": warnings} if warnings else res

    @timed("write")
    def append(self, path: str, heading: str, text: str, reason: str, author: str | None = None) -> dict:
        if len(text) > MAX_APPEND:
            raise StashError(f"The append has {len(text)} chars (max {MAX_APPEND}). Condense it to facts "
                            "(bullets/table) or split it into more sections/pages.")
        who = self.author(author)
        res = self.store.append_section(path, heading, text, who, reason)
        self.catalog.invalidate()
        if not res.get("skipped"):
            self.rebuilder.schedule(f"append {res['path']} ({who})")
        return res

    @timed("write")
    def upload_asset(self, path: str, data: bytes, description: str, page: str | None = None,
                     author: str | None = None) -> dict:
        who = self.author(author)
        res = self.store.save_asset(path, data, who, description, page or None)
        self.rebuilder.schedule(f"asset {res['path']} ({who})")
        return res

    @timed("other")
    def history_of(self, path: str | None = None, limit: int = 20) -> list[dict]:
        rel = None
        if path:
            try:
                rel = self.store.read(path)["path"]
            except StashError:
                rel = path
        return self.history.log(rel, limit)

    @timed("write")
    def restore(self, path: str, snapshot: str, author: str | None = None) -> dict:
        res = self.history.restore(self.store, path, snapshot, self.author(author))
        self.catalog.invalidate()
        self.rebuilder.schedule(f"restore {res['path']}")
        return res

    @timed("other")
    def lint(self, project: str | None = None) -> dict:
        return lint(self.store, project or None, catalog=self.catalog)

    def write_catalog_pages(self) -> list[str]:
        """Generate projects/<p>/catalog.md – pages grouped by type with summaries (for humans and AI)."""
        written = []
        pages = self.catalog.pages
        for proj in self.projects():
            groups: dict[str, list] = {}
            for r, info in sorted(pages.items()):
                if self.store.project_of(r) != proj or rules_exempt(r):
                    continue
                groups.setdefault(info.type or "(no type)", []).append(info)
            total = sum(len(v) for v in groups.values())
            out = ["---", "type: index", "status: generated", f"title: Catalog {proj}",
                   f"summary: Generated list of pages in project {proj} grouped by type, with summaries.", "---",
                   f"# Catalog {proj}", "",
                   f"> Generated by myStash on every rebuild – do not edit by hand. Pages: {total}.", ""]
            for t in sorted(groups, key=lambda k: (k not in self.store.rules.get().page_types, k)):
                out += [f"## {t} ({len(groups[t])})", ""]
                for i in groups[t]:
                    st = f" `{i.status}`" if i.status else ""
                    desc = f" – {i.summary}" if i.summary else ""
                    title = i.title.replace("|", "/").replace("]", ")")
                    out.append(f"- [[{i.path.removesuffix('.md')}|{title}]]{st}{desc}")
                out.append("")
            target = self.settings.content / "projects" / proj / "catalog.md"
            text = "\n".join(out)
            if not target.exists() or target.read_text(encoding="utf-8") != text:
                target.write_text(text, encoding="utf-8")
                self.catalog.invalidate()
                written.append(target.relative_to(self.settings.content).as_posix())
        return written

    def bench(self, fixture: Path | None = None) -> dict | None:
        """Measure search quality on the query set content/.mystash/bench.yaml
        (items {query, expect, project?}; expect = path suffix of the expected page)."""
        import time
        f = fixture or (self.settings.content / ".mystash" / "bench.yaml")
        if not f.exists():
            return None
        cases = yaml.safe_load(f.read_text(encoding="utf-8")) or []
        hit1 = hit3 = 0
        rr, times, misses = 0.0, [], []
        for c in cases:
            t0 = time.perf_counter()
            res = self.search(str(c["query"]), c.get("project"), 5)
            times.append(time.perf_counter() - t0)
            paths = [r["path"] for r in res]
            rank = next((i for i, pth in enumerate(paths) if pth.endswith(str(c["expect"]))), None)
            if rank is not None:
                rr += 1 / (rank + 1)
                hit1 += rank == 0
                hit3 += rank < 3
            if rank != 0:
                misses.append({"query": c["query"], "expect": c["expect"], "got": paths[0] if paths else None,
                               "rank": None if rank is None else rank + 1})
        n = max(1, len(cases))
        return {"n": len(cases), "hit1": hit1 / n, "hit3": hit3 / n, "mrr": round(rr / n, 3),
                "avg_ms": round(1000 * sum(times) / n), "misses": misses}

    def write_health_page(self) -> str:
        report = lint(self.store, catalog=self.catalog)
        try:
            report["bench"] = self.bench()
        except Exception as e:  # noqa: BLE001
            log.warning("bench failed: %s", e)
        p = self.settings.content / "_health.md"
        p.write_text(lint_markdown(report), encoding="utf-8")
        return str(p)

    def status(self) -> dict:
        return {"content": str(self.settings.content), "projects": self.projects(),
                "pages": sum(1 for _ in self.store.iter_pages()), "auth": self.auth_enabled,
                "rebuild": self.rebuilder.last_status}
