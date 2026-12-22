"""myStash server: REST API (/api/...) + MCP (/mcp) in one process."""
from __future__ import annotations

import base64
import contextlib
import logging
import re
from pathlib import Path

import uvicorn
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

from . import __version__
from .config import Settings, settings as default_settings
from .hub import Hub, current_author
from .mcp_tools import build_mcp
from .store import ConflictError, StashError

log = logging.getLogger("mystash")
OPEN_PATHS = ("/health", "/client/")
BRIDGE_FILE = Path(__file__).with_name("mystash-mcp.py")
APP_DIR = Path(__file__).resolve().parent  # skills/ and agents/ ship inside the package
CLIENT_KINDS = {"skills": "all", "agents": "admin"}


def _describe(md: Path) -> str:
    m = re.search(r"(?m)^description:\s*(.+)$", md.read_text(encoding="utf-8", errors="ignore")[:3000])
    return m.group(1).strip().strip("'\"") if m else ""


def client_catalog(app_dir: Path = APP_DIR) -> dict:
    """What a client (human or agent) can download: bridge, installer, skills and agents."""
    skills = []
    for sk in sorted((app_dir / "skills").glob("*/SKILL.md")):
        files = sorted(f.relative_to(app_dir).as_posix() for f in sk.parent.rglob("*")
                       if f.is_file() and "__pycache__" not in f.parts)
        skills.append({"name": sk.parent.name, "description": _describe(sk), "audience": "all", "files": files})
    agents = [{"name": a.name.removesuffix(".agent.md"), "description": _describe(a), "audience": "admin",
               "files": [a.relative_to(app_dir).as_posix()]}
              for a in sorted((app_dir / "agents").glob("*.agent.md"))]
    return {"mcp": "/mcp", "bridge": "/client/mystash-mcp.py",
            "files": "/client/files/{path}", "skills": skills, "agents": agents}


def client_file(path: str, app_dir: Path = APP_DIR) -> Path:
    rel = Path(path)
    if rel.is_absolute() or ".." in rel.parts or not rel.parts or rel.parts[0] not in CLIENT_KINDS:
        raise StashError(f"Not a client file: {path}")
    p = app_dir / rel
    if not p.is_file():
        raise StashError(f"File does not exist: {path}")
    return p


class AuthMiddleware:
    """Pure ASGI: verifies `Authorization: Bearer <token>` (when tokens.yaml exists) and sets the author."""

    def __init__(self, app, hub: Hub):
        self.app = app
        self.hub = hub

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"].startswith(OPEN_PATHS):
            return await self.app(scope, receive, send)
        headers = {k.decode().lower(): v.decode() for k, v in scope.get("headers", [])}
        auth = headers.get("authorization", "")
        token = auth[7:].strip() if auth.lower().startswith("bearer ") else None
        name = self.hub.author_for_token(token)
        if self.hub.auth_enabled and not name:
            resp = JSONResponse({"error": "Missing or invalid token (Authorization: Bearer <token>)."}, 401)
            return await resp(scope, receive, send)
        reset = current_author.set(name)
        try:
            await self.app(scope, receive, send)
        finally:
            current_author.reset(reset)


class WriteBody(BaseModel):
    content: str
    reason: str
    expected_version: str | None = None
    author: str | None = None
    allow_duplicate_reason: str | None = None


class AppendBody(BaseModel):
    heading: str
    text: str
    reason: str
    author: str | None = None


class SearchBody(BaseModel):
    query: str
    project: str | None = None
    limit: int = 8
    type: str | None = None
    status: str | None = None
    deep: bool = False


class McpCallBody(BaseModel):
    name: str
    arguments: dict = {}


class RestoreBody(BaseModel):
    path: str
    snapshot: str
    author: str | None = None


def create_app(s: Settings | None = None) -> FastAPI:
    s = s or default_settings
    hub = Hub(s)
    mcp = build_mcp(hub)
    mcp_app = mcp.streamable_http_app()  # route /mcp; must be created before session_manager

    @contextlib.asynccontextmanager
    async def lifespan(_app: FastAPI):
        hub.history.ensure()
        hub.metrics.start(s.state_dir)
        hub.rebuilder.ensure_qmd_stats()
        try:
            async with mcp.session_manager.run():
                yield
        finally:
            hub.metrics.flush()

    app = FastAPI(title="myStash", version="0.1.0", lifespan=lifespan)
    app.state.hub = hub

    @app.exception_handler(ConflictError)
    async def _conflict(_r: Request, e: ConflictError):
        return JSONResponse({"error": str(e)}, 409)

    @app.exception_handler(StashError)
    async def _bad(_r: Request, e: StashError):
        return JSONResponse({"error": str(e)}, 400)

    @app.get("/health")
    def health():
        return {"ok": True, **hub.status()}

    @app.get("/api/guide")
    def guide(project: str | None = None):
        return Response(hub.guide(project), media_type="text/markdown; charset=utf-8")

    @app.post("/api/search")
    def search(body: SearchBody):
        return hub.search(body.query, body.project, body.limit, body.type, body.status, body.deep)

    @app.get("/api/pages")
    def list_pages(project: str | None = None, type: str | None = None, status: str | None = None,
                   prefix: str | None = None, limit: int = 300):
        return hub.list_pages(project=project, type=type, status=status, prefix=prefix, limit=limit)

    @app.get("/api/pages/{path:path}")
    def read(path: str, section: str | None = None, full: bool = True):
        return hub.read(path, section, full)

    @app.put("/api/pages/{path:path}")
    def write(path: str, body: WriteBody):
        return hub.write(path, body.content, body.reason, body.expected_version, body.author,
                         body.allow_duplicate_reason)

    @app.patch("/api/pages/{path:path}")
    def append(path: str, body: AppendBody):
        return hub.append(path, body.heading, body.text, body.reason, body.author)

    @app.post("/api/assets")
    async def upload(file: UploadFile = File(...), description: str = Form(...), path: str = Form(""),
                     page: str = Form(""), author: str = Form("")):
        data = await file.read()
        return hub.upload_asset(path or file.filename or "upload.png", data, description, page or None,
                                author or None)

    @app.get("/api/assets")
    def list_assets(project: str | None = None, query: str | None = None, limit: int = 100):
        return hub.store.list_assets(project, query, limit)

    @app.get("/api/assets/{path:path}")
    def get_asset(path: str):
        _rel, data, mime = hub.store.get_asset(path)
        return Response(data, media_type=mime)

    @app.get("/api/history")
    def history(path: str | None = None, limit: int = 20):
        return hub.history_of(path, limit)

    @app.post("/api/restore")
    def restore(body: RestoreBody):
        return hub.restore(body.path, body.snapshot, body.author)

    @app.get("/api/lint")
    def lint(project: str | None = None):
        return hub.lint(project)

    # MCP over REST for the local stdio bridge (mystash-mcp.py) – for MCP clients that only speak stdio,
    # and networks/proxies that block streaming HTTP.
    @app.get("/api/mcp/tools")
    async def mcp_tools():
        tools = await mcp.list_tools()
        return {"instructions": mcp.instructions or "",
                "tools": [t.model_dump(mode="json", exclude_none=True) for t in tools]}

    @app.post("/api/mcp/call")
    async def mcp_call(body: McpCallBody):
        try:
            result = await mcp.call_tool(body.name, body.arguments)
        except Exception as e:  # noqa: BLE001 – tool errors are returned to the AI as isError
            return {"content": [{"type": "text", "text": str(e)}], "isError": True}
        structured = None
        if isinstance(result, tuple):
            result, structured = result
        if isinstance(result, dict):
            result, structured = [], result
        out = {"content": [c.model_dump(mode="json", exclude_none=True) for c in result], "isError": False}
        if structured is not None:
            out["structuredContent"] = structured
        return out

    @app.get("/client/mystash-mcp.py")
    def client_bridge():
        return Response(BRIDGE_FILE.read_bytes(), media_type="text/x-python; charset=utf-8")

    @app.get("/client/")
    def client_index():
        return client_catalog()

    @app.get("/client/files/{path:path}")
    def client_files(path: str, b64: bool = False):
        data = client_file(path).read_bytes()
        if b64:
            return Response(base64.encodebytes(data), media_type="text/plain")
        return Response(data, media_type="text/plain; charset=utf-8")

    @app.post("/api/rebuild")
    def rebuild():
        if hub.auth_enabled and not current_author.get():
            raise HTTPException(401)
        return hub.rebuilder.run()

    app.mount("/", mcp_app)  # after all routes – serves /mcp
    return AuthMiddleware(app, hub)


def warn_if_exposed(s: Settings) -> None:
    if not s.is_local_only and not s.tokens_file.exists():
        log.warning("myStash listens on %s:%s WITHOUT tokens – anyone on the network can read and write. "
                    "Create a token: mystash add-token \"Your Name\" (see docs/team-setup.md).", s.host, s.port)


def run() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    warn_if_exposed(default_settings)
    uvicorn.run(create_app(), host=default_settings.host, port=default_settings.port)


if __name__ == "__main__":
    run()
