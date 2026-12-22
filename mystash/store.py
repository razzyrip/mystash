"""File storage of a myStash stash: pages (Markdown + YAML frontmatter) and images.

The files in `content/` are the source of truth. This layer guards safe paths,
page format, sensitive data, concurrent writes (versions) and logging to log.md.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import mimetypes
import os
import re
import tempfile
import threading
from pathlib import Path, PurePosixPath
from typing import Any

import yaml

FRONTMATTER_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.S)
HEADING_RE = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$")
SECRET_PATTERNS = [
    re.compile(r"(?i)\b(password|passwd|heslo|secret|api[_-]?key|access[_-]?token)\b[\"'`]?\s*[:=]\s*[\"'`]?(?![/(@$<{])[^\s\"'`]{4,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),
]
# Pages that do not need frontmatter (navigation / schema).
SPECIAL_PAGES = {"index.md", "log.md", "status.md", "AGENTS.md", "README.md", "overview.md"}
ASSET_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"}
from .rules import META_DIR, RulesFile  # noqa: E402


class StashError(ValueError):
    """Input error – returned to the client (AI agent) as a readable message."""


class ConflictError(StashError):
    """The page was changed by someone else in the meantime."""


def _norm_line(line: str) -> str:
    """Line normalized for duplicate comparison: no bullet, whitespace or case."""
    return re.sub(r"\s+", " ", re.sub(r"^\s*(?:[-*+]|\d+\.)\s+", "", line)).strip().lower()


def today() -> str:
    return _dt.date.today().isoformat()


def version_of(data: str | bytes) -> str:
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha256(data).hexdigest()[:12]


def split_frontmatter(text: str) -> tuple[dict | None, str]:
    m = FRONTMATTER_RE.match(text)
    if not m:
        return None, text
    try:
        meta = yaml.safe_load(m.group(1)) or {}
    except yaml.YAMLError as e:
        raise StashError(f"Invalid YAML frontmatter: {e}") from e
    if not isinstance(meta, dict):
        raise StashError("Frontmatter must be a YAML mapping (key: value).")
    return meta, text[m.end():]


def join_frontmatter(meta: dict, body: str) -> str:
    fm = yaml.safe_dump(meta, allow_unicode=True, sort_keys=False, default_flow_style=None).strip()
    return f"---\n{fm}\n---\n{body.lstrip(chr(10))}"


def find_secrets(text: str) -> list[str]:
    hits = []
    for pat in SECRET_PATTERNS:
        for m in pat.finditer(text):
            hits.append(m.group(0)[:40])
    return hits


class StashStore:
    def __init__(self, root: Path, max_asset_mb: float = 10):
        self.root = Path(root).resolve()
        self.max_asset_bytes = int(max_asset_mb * 1024 * 1024)
        self._lock = threading.RLock()
        self.rules = RulesFile(self.root)

    # ---------- paths ----------
    def resolve(self, rel: str, allow_meta: bool = False) -> Path:
        if not rel or not isinstance(rel, str):
            raise StashError("Missing path.")
        rel = rel.strip().replace("\\", "/").lstrip("/")
        parts = PurePosixPath(rel).parts
        if not parts or any(p in ("..", "") for p in parts):
            raise StashError(f"Invalid path: {rel}")
        if not allow_meta and any(p.startswith(".") for p in parts):
            raise StashError(f"Hidden files/folders are not allowed: {rel}")
        p = (self.root / Path(*parts)).resolve()
        if p != self.root and self.root not in p.parents:
            raise StashError(f"Path outside the stash: {rel}")
        return p

    def rel(self, p: Path) -> str:
        return p.resolve().relative_to(self.root).as_posix()

    def page_path(self, rel: str) -> Path:
        if not rel.endswith(".md"):
            rel = rel + ".md"
        return self.resolve(rel)

    @staticmethod
    def project_of(rel: str) -> str | None:
        parts = PurePosixPath(rel).parts
        return parts[1] if len(parts) > 2 and parts[0] == "projects" else None

    def iter_pages(self):
        for p in sorted(self.root.rglob("*.md")):
            r = self.rel(p)
            if any(part.startswith(".") for part in PurePosixPath(r).parts):
                continue
            yield p, r

    def find_by_name(self, name: str, suffixes: set[str] | None = None) -> list[str]:
        """Find files by name (like Obsidian `[[name]]`)."""
        name = name.strip().lstrip("/")
        out = []
        for p in self.root.rglob("*"):
            if not p.is_file():
                continue
            r = self.rel(p)
            if any(part.startswith(".") for part in PurePosixPath(r).parts):
                continue
            if suffixes and p.suffix.lower() not in suffixes:
                continue
            if (r == name or r.endswith("/" + name) or p.name == name
                    or (p.suffix == ".md" and (p.stem == name or r == name + ".md" or r.endswith("/" + name + ".md")))):
                out.append(r)
        return sorted(out)

    # ---------- pages ----------
    def read(self, rel: str) -> dict[str, Any]:
        p = self.page_path(rel)
        if not p.exists():
            matches = self.find_by_name(rel.removesuffix(".md"), {".md"})
            if len(matches) == 1:
                p = self.root / matches[0]
            elif matches:
                raise StashError(f"Page '{rel}' is ambiguous, specify the path: {matches[:10]}")
            else:
                raise StashError(f"Page does not exist: {rel}")
        text = p.read_text(encoding="utf-8")
        try:
            meta, _ = split_frontmatter(text)
        except StashError:
            meta = None
        return {"path": self.rel(p), "version": version_of(text), "frontmatter": meta or {}, "content": text}

    def list_pages(self, project: str | None = None, type: str | None = None,
                   status: str | None = None, prefix: str | None = None, limit: int = 300) -> list[dict]:
        out = []
        for p, r in self.iter_pages():
            if project and self.project_of(r) != project:
                continue
            if prefix and not r.startswith(prefix.strip("/")):
                continue
            try:
                meta, _ = split_frontmatter(p.read_text(encoding="utf-8"))
            except (StashError, UnicodeDecodeError):
                meta = None
            meta = meta or {}
            if type and str(meta.get("type")) != type:
                continue
            if status and str(meta.get("status")) != status:
                continue
            out.append({"path": r, "title": meta.get("title") or p.stem, "type": meta.get("type"),
                        "status": meta.get("status"), "updated": str(meta.get("updated", "")) or None})
            if len(out) >= limit:
                break
        return out

    def _validate_page(self, rel: str, content: str, is_new: bool) -> tuple[dict | None, str]:
        meta, body = split_frontmatter(content)
        name = PurePosixPath(rel).name
        if meta is None and is_new and name not in SPECIAL_PAGES:
            raise StashError(
                "A new page must start with YAML frontmatter containing a `type` field "
                "(see templates/ and stash_guide)."
            )
        if meta is not None and is_new and name not in SPECIAL_PAGES and not meta.get("type"):
            raise StashError("Frontmatter of a new page must contain `type`.")
        if is_new and self.rules.get().is_blocked(rel, meta):
            raise StashError(self.rules.get().blocked_message())
        secrets = find_secrets(content)
        if secrets:
            raise StashError(f"Content looks like sensitive data (password/token), write rejected: {secrets[:3]}")
        return meta, body

    def _atomic_write(self, p: Path, data: bytes) -> None:
        p.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=".tmp-")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(data)
            os.replace(tmp, p)
        except BaseException:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise

    def write(self, rel: str, content: str, author: str, reason: str,
              expected_version: str | None = None, action: str | None = None) -> dict:
        p = self.page_path(rel)
        rel = self.rel(p)
        with self._lock:
            exists = p.exists()
            if exists and expected_version:
                current = version_of(p.read_text(encoding="utf-8"))
                if current != expected_version:
                    raise ConflictError(
                        f"Page {rel} was changed by someone else (version {current}, expected {expected_version}). "
                        "Read it again (stash_read) and reapply your change."
                    )
            meta, body = self._validate_page(rel, content, is_new=not exists)
            if meta is not None:
                meta["updated"] = today()
                meta["updated_by"] = author
                content = join_frontmatter(meta, body)
            if not content.endswith("\n"):
                content += "\n"
            self._atomic_write(p, content.encode("utf-8"))
            self.append_log(rel, action or ("update" if exists else "create"), author, reason)
        return {"path": rel, "version": version_of(content), "created": not exists}

    def append_section(self, rel: str, heading: str, text: str, author: str, reason: str) -> dict:
        """Append text to the end of section `heading` (or create the section at the end of the page)."""
        page = self.read(rel)
        rel = page["path"]
        lines = page["content"].splitlines()
        target = heading.strip().lstrip("#").strip().lower()
        start = level = None
        for i, line in enumerate(lines):
            m = HEADING_RE.match(line)
            if m and m.group(2).strip().lower() == target:
                start, level = i, len(m.group(1))
                break
        block = text.rstrip("\n").splitlines()
        if start is not None:
            sec_end = next((j for j in range(start + 1, len(lines))
                            if (m := HEADING_RE.match(lines[j])) and len(m.group(1)) <= level), len(lines))
            have = {_norm_line(ln) for ln in lines[start + 1:sec_end] if ln.strip()}
            kept = [ln for ln in block if not ln.strip() or _norm_line(ln) not in have]
            dropped = sum(1 for ln in block if ln.strip()) - sum(1 for ln in kept if ln.strip())
            while kept and not kept[0].strip():
                kept.pop(0)
            if not any(ln.strip() for ln in kept):
                return {"path": rel, "version": page["version"], "created": False, "skipped": True,
                        "note": "Everything is already in the section – nothing was written."}
            block = kept
        else:
            dropped = 0
        if start is None:
            while lines and not lines[-1].strip():
                lines.pop()
            lines += ["", f"## {heading.strip().lstrip('#').strip()}", "", *block]
        else:
            end = len(lines)
            for j in range(start + 1, len(lines)):
                m = HEADING_RE.match(lines[j])
                if m and len(m.group(1)) <= level:
                    end = j
                    break
            insert_at = end
            while insert_at > start + 1 and not lines[insert_at - 1].strip():
                insert_at -= 1
            new = [*block, ""] if end < len(lines) else block
            lines[insert_at:insert_at] = new
        res = self.write(rel, "\n".join(lines) + "\n", author, reason,
                         expected_version=page["version"], action="append")
        if dropped:
            res["skipped_lines"] = dropped
        return res

    # ---------- log ----------
    def append_log(self, rel: str, action: str, author: str, reason: str) -> None:
        if PurePosixPath(rel).name == "log.md":
            return
        project = self.project_of(rel)
        log = self.root / "projects" / project / "log.md" if project else self.root / "log.md"
        if not log.exists():
            log = self.root / "log.md"
        target = PurePosixPath(rel)
        link = f"[[{target.with_suffix('').as_posix()}]]" if target.suffix == ".md" else f"`{rel}`"
        now = _dt.datetime.now().strftime("%Y-%m-%d %H:%M")
        entry = f"\n## [{now}] {action} | {link}\n- {reason.strip() or '-'} ({author})\n"
        with self._lock, open(log, "a", encoding="utf-8") as f:
            f.write(entry)

    # ---------- images ----------
    def _assets_meta_path(self) -> Path:
        return self.root / META_DIR / "assets.json"

    def _load_assets_meta(self) -> dict:
        p = self._assets_meta_path()
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8"))
        return {}

    def _save_assets_meta(self, meta: dict) -> None:
        self._atomic_write(self._assets_meta_path(),
                           json.dumps(meta, ensure_ascii=False, indent=1, sort_keys=True).encode("utf-8"))

    def save_asset(self, rel: str, data: bytes, author: str, description: str,
                   page: str | None = None) -> dict:
        if "/" not in rel.strip("/"):
            base = PurePosixPath(page).parent.as_posix() if page else ""
            project = self.project_of(page) if page else None
            folder = f"projects/{project}/attachments" if project else (base or "attachments")
            rel = f"{folder}/{rel.strip('/')}"
        p = self.resolve(rel)
        if p.suffix.lower() not in ASSET_EXT:
            raise StashError(f"Unsupported file type {p.suffix}; allowed: {sorted(ASSET_EXT)}")
        if len(data) > self.max_asset_bytes:
            raise StashError(f"File is too large ({len(data) // 1024} kB), limit {self.max_asset_bytes // 1024} kB.")
        if not description.strip():
            raise StashError("An image must have a description – AI agents use it to find the image later.")
        with self._lock:
            existed = p.exists()
            self._atomic_write(p, data)
            rel = self.rel(p)
            meta = self._load_assets_meta()
            meta[rel] = {"description": description.strip(), "page": page, "author": author,
                         "uploaded": today(), "bytes": len(data)}
            self._save_assets_meta(meta)
            self.append_log(rel, "asset", author, description)
        return {"path": rel, "embed": f"![[{rel}]]", "replaced": existed}

    def get_asset(self, name: str) -> tuple[str, bytes, str]:
        try:
            p = self.resolve(name)
        except StashError:
            p = None
        if p is None or not p.is_file():
            matches = self.find_by_name(name, ASSET_EXT)
            if not matches:
                raise StashError(f"Image not found: {name}")
            if len(matches) > 1:
                raise StashError(f"Image '{name}' is ambiguous, specify the path: {matches[:10]}")
            p = self.root / matches[0]
        if p.suffix.lower() not in ASSET_EXT:
            raise StashError(f"Not an image: {name}")
        mime = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
        return self.rel(p), p.read_bytes(), mime

    def list_assets(self, project: str | None = None, query: str | None = None, limit: int = 100) -> list[dict]:
        meta = self._load_assets_meta()
        out = []
        for p in sorted(self.root.rglob("*")):
            if not p.is_file() or p.suffix.lower() not in ASSET_EXT:
                continue
            r = self.rel(p)
            if any(part.startswith(".") for part in PurePosixPath(r).parts):
                continue
            if project and self.project_of(r) != project:
                continue
            info = meta.get(r, {})
            if query:
                hay = f"{r} {info.get('description', '')}".lower()
                if not all(t in hay for t in query.lower().split()):
                    continue
            out.append({"path": r, "embed": f"![[{r}]]", **info})
            if len(out) >= limit:
                break
        return out
