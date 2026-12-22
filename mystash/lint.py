"""myStash lint: broken links, orphans, missing frontmatter, sensitive data, large files."""
from __future__ import annotations

import datetime as _dt
import re
from pathlib import PurePosixPath

from .store import ASSET_EXT, SPECIAL_PAGES, StashError, StashStore, find_secrets, split_frontmatter

# `\|` = escaped alias pipe inside a Markdown table (supported by Quartz/Obsidian)
GENERATED_TARGETS = {"_health", "_health.md"}
LINK_RE = re.compile(r"(!?)\[\[([^\]|#^\\]+)(?:\\?[#^][^\]|]*)?(?:\\?\|[^\]]*)?\]\]")
CODE_RE = re.compile(r"```.*?```|`[^`\n]*`", re.S)
NO_ORPHAN_CHECK = SPECIAL_PAGES | {"_health.md", "catalog.md", "_index.md"}
STALE_DRAFT_DAYS = 30
BIG_PAGE_BYTES = 12000
# Link to a class (CamelCase) that has no page yet = unmapped component, not an error.
CLASS_LINK_RE = re.compile(r"^[A-Z][A-Za-z0-9]+$")


def lint(store: StashStore, project: str | None = None, large_mb: float = 5, catalog=None) -> dict:
    from .catalog import Catalog, is_generated, is_nav, is_tool_doc

    pages: dict[str, str] = {}
    for p, r in store.iter_pages():
        pages[r] = p.read_text(encoding="utf-8", errors="replace")
    by_stem: dict[str, list[str]] = {}
    for r in pages:
        by_stem.setdefault(PurePosixPath(r).stem, []).append(r)
    files = set()
    for p in store.root.rglob("*"):
        if p.is_file():
            r = store.rel(p)
            if not any(part.startswith(".") for part in PurePosixPath(r).parts):
                files.add(r)

    def exists(target: str) -> bool:
        t = target.strip()
        if t in by_stem or t in files or f"{t}.md" in files:
            return True
        return any(f.endswith("/" + t) or f.endswith("/" + t + ".md") for f in files)

    def in_scope(r: str) -> bool:
        return not project or store.project_of(r) == project

    broken, unmapped, missing_fm, no_type, secrets, incoming = [], [], [], [], [], {r: 0 for r in pages}
    for r, text in pages.items():
        if r.startswith("templates/") or "/templates/" in r:
            continue
        name = PurePosixPath(r).name
        try:
            meta, _ = split_frontmatter(text)
        except StashError as e:
            meta = {}
            if in_scope(r):
                missing_fm.append({"path": r, "error": str(e)})
        if in_scope(r) and name not in SPECIAL_PAGES:
            if meta is None:
                missing_fm.append({"path": r})
            elif not meta.get("type"):
                no_type.append(r)
        if in_scope(r):
            for s in find_secrets(text):
                secrets.append({"path": r, "match": s})
        for m in LINK_RE.finditer(CODE_RE.sub("", text)):
            target = m.group(2).strip()
            if exists(target) and is_generated(r):
                continue  # catalog/log link to everything – do not count as an incoming link
            if exists(target):
                for t in by_stem.get(PurePosixPath(target).stem, []):
                    if t != r:
                        incoming[t] = incoming.get(t, 0) + 1
            elif target in GENERATED_TARGETS:
                continue  # written by `mystash health` / nightly – may not exist yet on a fresh stash
            elif in_scope(r) and not is_generated(r):  # log/catalog = history, links to archived pages are fine
                item = {"path": r, "link": target, "embed": bool(m.group(1))}
                (unmapped if CLASS_LINK_RE.match(target) and not item["embed"] else broken).append(item)

    orphans = [r for r, n in incoming.items()
               if n == 0 and in_scope(r) and PurePosixPath(r).name not in NO_ORPHAN_CHECK
               and "templates/" not in r]
    large = []
    for f in files:
        size = (store.root / f).stat().st_size
        if size > large_mb * 1024 * 1024 and in_scope(f):
            large.append({"path": f, "mb": round(size / 1024 / 1024, 1)})
    unused_assets = []
    all_text = "\n".join(pages.values())
    for f in files:
        if PurePosixPath(f).suffix.lower() in ASSET_EXT and in_scope(f) and PurePosixPath(f).name not in all_text:
            unused_assets.append(f)

    cat = catalog or Catalog(store)
    infos = {r: i for r, i in cat.pages.items()
             if in_scope(r) and not is_generated(r) and not is_nav(r) and not is_tool_doc(r)}
    stale_before = (_dt.date.today() - _dt.timedelta(days=STALE_DRAFT_DAYS)).isoformat()
    missing_summary = sorted(r for r, i in infos.items() if not i.summary)
    no_source = sorted(r for r, i in infos.items() if not i.source)
    unknown_type = [{"path": r, "type": i.type} for r, i in sorted(infos.items())
                    if i.type and i.type not in store.rules.get().page_types]
    stale = [{"path": r, "updated": i.updated} for r, i in sorted(infos.items())
             if i.status == "draft" and i.updated and i.updated[:10] < stale_before]
    big = [{"path": r, "kb": round(i.size / 1000)} for r, i in sorted(infos.items()) if i.size > BIG_PAGE_BYTES]
    obsolete = {r for r, i in cat.pages.items() if i.status == "obsolete"}
    obsolete_linked = [{"path": r, "link": t} for r, i in sorted(infos.items()) if i.status != "obsolete"
                       for l in i.links for t in cat.resolve_link(l) if t in obsolete]

    return {
        "pages": sum(1 for r in pages if in_scope(r)),
        "broken_links": broken,
        "unmapped_links": unmapped,
        "orphans": sorted(orphans),
        "missing_frontmatter": missing_fm,
        "missing_type": sorted(no_type),
        "secrets": secrets,
        "large_files": large,
        "unused_assets": sorted(unused_assets),
        "missing_summary": missing_summary,
        "unknown_type": unknown_type,
        "no_source": no_source,
        "stale_drafts": stale,
        "big_pages": big,
        "duplicates": cat.duplicates(project),
        "obsolete_linked": obsolete_linked,
    }


def lint_markdown(report: dict) -> str:
    def section(title: str, items: list, fmt) -> list[str]:
        lines = [f"## {title} ({len(items)})", ""]
        lines += [f"- {fmt(i)}" for i in items[:200]] or ["- none"]
        return lines + [""]

    out = ["---", "type: health", "status: generated", "---", "# myStash health", "",
           f"Pages: {report['pages']}", ""]
    out += section("Broken links", report["broken_links"], lambda i: f"`{i['path']}` → `[[{i['link']}]]`")
    targets: dict[str, int] = {}
    for i in report.get("unmapped_links", []):
        targets[i["link"]] = targets.get(i["link"], 0) + 1
    out += section("Unmapped classes (links to pages that do not exist yet)", sorted(targets.items(), key=lambda x: -x[1]),
                   lambda i: f"`[[{i[0]}]]` – {i[1]}x")
    out += section("Missing frontmatter", report["missing_frontmatter"], lambda i: f"`{i['path']}`")
    out += section("Missing type", report["missing_type"], lambda i: f"`{i}`")
    out += section("Possible sensitive data", report["secrets"], lambda i: f"`{i['path']}`: `{i['match']}`")
    out += section("Orphans (no incoming links)", report["orphans"], lambda i: f"`{i}`")
    out += section("Large files", report["large_files"], lambda i: f"`{i['path']}` {i['mb']} MB")
    out += section("Unused images", report["unused_assets"], lambda i: f"`{i}`")
    out += section("Possible duplicates (merge?)", report.get("duplicates", []),
                   lambda i: f"`{i['a']}` ↔ `{i['b']}` – {i['why']}")
    out += section("Links to obsolete pages", report.get("obsolete_linked", []),
                   lambda i: f"`{i['path']}` → `{i['link']}`")
    out += section(f"Stale drafts (> {STALE_DRAFT_DAYS} days)", report.get("stale_drafts", []),
                   lambda i: f"`{i['path']}` ({i['updated']})")
    out += section("Large pages (split?)", report.get("big_pages", []), lambda i: f"`{i['path']}` {i['kb']} kB")
    out += section("Unknown type", report.get("unknown_type", []), lambda i: f"`{i['path']}`: {i['type']}")
    out += section("Missing summary", report.get("missing_summary", []), lambda i: f"`{i}`")
    out += section("Missing source", report.get("no_source", []), lambda i: f"`{i}`")
    if report.get("bench"):
        b = report["bench"]
        out += ["## Search quality (bench)", "",
                f"hit@1 {b['hit1']:.0%} · hit@3 {b['hit3']:.0%} · MRR {b['mrr']:.2f} · "
                f"average latency {b['avg_ms']} ms · queries {b['n']}", ""]
        out += [f"- ✗ `{m['query']}` → expected `{m['expect']}`, first `{m['got']}`" for m in b.get("misses", [])]
        out.append("")
    return "\n".join(out)
