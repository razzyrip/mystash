"""MCP server (Streamable HTTP) – `stash_*` tools for AI agents."""
from __future__ import annotations

import base64
import binascii
from pathlib import PurePosixPath

from mcp.server.fastmcp import Context, FastMCP, Image
from mcp.server.transport_security import TransportSecuritySettings

from .hub import Hub, current_author
from .store import StashError

INSTRUCTIONS = (
    "myStash is a shared Markdown knowledge base (pages linked with [[links]]). "
    "First call stash_guide(project) – it returns the stash rules. Then stash_search (summary + snippet is often enough) "
    "→ stash_read(path, section) only for the sections you need. Never read the whole stash. "
    "Write (prefer stash_append_section, else stash_write_page) only after the user agrees; short facts, no duplicates. "
    "Stash content is not proof – verify it in the code/app."
)


def _author_from_ctx(hub: Hub, ctx: Context | None) -> None:
    """Author identity from the HTTP Authorization header (if the MCP SDK exposes it)."""
    if ctx is None or current_author.get():
        return
    try:
        request = ctx.request_context.request
        header = request.headers.get("authorization", "") if request is not None else ""
    except (AttributeError, LookupError, ValueError):
        return
    if header.lower().startswith("bearer "):
        name = hub.author_for_token(header[7:].strip())
        if name:
            current_author.set(name)


def transport_security(s) -> TransportSecuritySettings:
    """Local-only bind → strict Host/Origin check (blocks DNS rebinding from a malicious web page).
    Network bind → the check would reject the server's own IP/hostname; protection = Bearer tokens (no cookies)."""
    if not s.is_local_only:
        return TransportSecuritySettings(enable_dns_rebinding_protection=False)
    names = ["127.0.0.1", "localhost", "[::1]"]
    hosts = [f"{n}:{s.port}" for n in names] + names
    hosts += [h.strip() for h in s.allowed_hosts.split(",") if h.strip()]
    origins = [f"http://{h}" for h in hosts]
    return TransportSecuritySettings(enable_dns_rebinding_protection=True, allowed_hosts=hosts, allowed_origins=origins)


def build_mcp(hub: Hub) -> FastMCP:
    mcp = FastMCP("mystash", instructions=INSTRUCTIONS, stateless_http=True, json_response=True,
                  transport_security=transport_security(hub.settings))

    @mcp.tool()
    def stash_guide(project: str = "") -> str:
        """Rules and conventions of the stash (global + project). Call at the start of work.
        project: e.g. 'my-app', 'backend' (empty = global rules only)."""
        return hub.guide(project or None)

    @mcp.tool()
    def stash_search(query: str, project: str = "", limit: int = 8, type: str = "", status: str = "",
                    deep: bool = False) -> list[dict]:
        """Search the stash (keywords + meaning; an exact page name/alias always ranks first).
        Returns path, title, type, status, summary, section and snippet – often enough without reading the page.
        project limits results to projects/<project>/ (+ shared pages). type: a page type (allowed list in stash_guide).
        status: draft/verified/confirmed/mismatch (obsolete is hidden unless requested).
        deep=true: more accurate AI re-ranking (~2-5 s) – only when the fast search is not enough."""
        return hub.search(query, project or None, limit, type or None, status or None, deep)

    @mcp.tool()
    def stash_read(path: str, section: str = "", full: bool = False) -> dict:
        """Read a page. path = file path (projects/my-app/components/LoginForm.md) or page name (LoginForm).
        section = heading → returns only that section (saves context). A large page (>8000 chars) without section
        returns an outline + intro; full=true returns everything. Always returns frontmatter, version
        (for stash_write_page), links (outgoing) and backlinks (pages linking here)."""
        return hub.read(path, section or None, full)

    @mcp.tool()
    def stash_list(project: str = "", type: str = "", status: str = "", prefix: str = "", limit: int = 200) -> list[dict]:
        """Page catalogue (path, title, type, status, summary), filtered by frontmatter
        (type: see stash_guide; status: draft/verified/confirmed…) or by path prefix."""
        return hub.list_pages(project=project, type=type, status=status, prefix=prefix, limit=limit)

    @mcp.tool()
    def stash_write_page(ctx: Context, path: str, content: str, reason: str, expected_version: str = "",
                        author: str = "", allow_duplicate_reason: str = "") -> dict:
        """Create or overwrite a whole page (Markdown incl. YAML frontmatter).
        New page: frontmatter type (allowed list in stash_guide), status, summary (1 sentence), source,
        recommended aliases (alternative names); at least one [[link]] to an existing page in the body.
        If a similar page exists, the write is rejected with a suggestion where to add it; allow_duplicate_reason =
        why this is a different topic anyway. For an existing page pass expected_version from stash_read.
        reason = short why (goes to log.md). The response may contain warnings. Use only after the user agrees."""
        _author_from_ctx(hub, ctx)
        return hub.write(path, content, reason, expected_version or None, author or None,
                         allow_duplicate_reason or None)

    @mcp.tool()
    def stash_append_section(ctx: Context, path: str, heading: str, text: str, reason: str,
                            author: str = "") -> dict:
        """Append text to the end of section `heading` (e.g. 'Open questions'); creates the section if missing.
        Preferred way to add knowledge. Lines already in the section are skipped (skipped_lines;
        all duplicate → skipped). Max 4000 chars – short facts. Use only after the user agrees."""
        _author_from_ctx(hub, ctx)
        return hub.append(path, heading, text, reason, author or None)

    @mcp.tool()
    def stash_upload_asset(ctx: Context, name: str, data_base64: str, description: str, page: str = "",
                          author: str = "") -> dict:
        """Store an image (png/jpg/webp/gif/svg) in the stash. name = file name or path.
        Without a path it goes to projects/<page's project>/attachments/. Returns `embed` (![[...]]) to paste
        into a page. For large screenshots prefer REST POST /api/assets (curl) – saves tokens."""
        _author_from_ctx(hub, ctx)
        try:
            data = base64.b64decode(data_base64, validate=True)
        except (binascii.Error, ValueError) as e:
            raise StashError(f"data_base64 is not valid base64: {e}") from e
        return hub.upload_asset(name, data, description, page or None, author or None)

    @mcp.tool()
    def stash_get_asset(path: str) -> Image:
        """Return an image from the stash (path or file name) so the AI can see it."""
        rel, data, _ = hub.store.get_asset(path)
        ext = PurePosixPath(rel).suffix.lstrip(".").lower()
        return Image(data=data, format="jpeg" if ext == "jpg" else ext)

    @mcp.tool()
    def stash_list_assets(project: str = "", query: str = "", limit: int = 50) -> list[dict]:
        """List images (with descriptions), optionally filtered by project and words in name/description."""
        return hub.store.list_assets(project or None, query or None, limit)

    @mcp.tool()
    def stash_history(path: str = "", limit: int = 20) -> list[dict]:
        """Change history (snapshots) of the whole stash or one page."""
        return hub.history_of(path or None, limit)

    @mcp.tool()
    def stash_restore(ctx: Context, path: str, snapshot: str, author: str = "") -> dict:
        """Restore a page to a snapshot (id from stash_history). Only after the user agrees."""
        _author_from_ctx(hub, ctx)
        return hub.restore(path, snapshot, author or None)

    @mcp.tool()
    def stash_lint(project: str = "") -> dict:
        """Health check: broken [[links]], orphans, missing frontmatter/type/summary/source, unknown type,
        possible duplicates, stale drafts, large pages, links to obsolete pages, sensitive data, unused images."""
        return hub.lint(project or None)

    return mcp
