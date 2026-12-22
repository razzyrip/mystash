"""myStash web viewer: serves the Quartz output (public/) – reading, graph, search.

Quartz generates `page.html` but links to `/page` → the server also tries `.html` and `index.html`.
"""
from __future__ import annotations

import re
import time
from pathlib import Path

import uvicorn
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, HTMLResponse, JSONResponse
from starlette.routing import Route

from .config import Settings, settings as default_settings
from .metrics import capacity
from .state import read_state

PLACEHOLDER = """<!doctype html><meta charset="utf-8"><title>myStash</title>
<body style="font-family:sans-serif;max-width:40em;margin:4em auto">
<h1>myStash</h1><p>The website has not been built yet (Quartz build). Run <code>mystash rebuild</code>.</p>"""


STATIC = Path(__file__).parent / "static"
IMG_RE = re.compile(r"!\[\[([^\]|#]+?\.(?:png|jpe?g|gif|webp|svg))(?:[|#][^\]]*)?\]\]"
                    r"|!\[[^\]]*\]\(<?([^)>\s]+?\.(?:png|jpe?g|gif|webp|svg))>?(?:\s[^)]*)?\)", re.I)

# Injected into every Quartz page: graph links in the left sidebar, remembers the open project,
# and on landing pages (root, projects/<p>/index) a small project graph above the content.
# Re-runs after Quartz SPA navigation (the "nav" event).
GRAPH_LINK = """<script>(()=>{const PK='mystash-project';
const add=()=>{
document.querySelectorAll('.mystash-graph-link,.mystash-graph-embed,.mystash-status,.mystash-monitor').forEach(e=>e.remove());
const slug=document.body.dataset.slug||'';const m=slug.match(/^projects\\/([^/]+)/);
if(m)localStorage.setItem(PK,m[1]);const proj=m?m[1]:'auto';
const sb=document.querySelector('.left.sidebar');
if(sb){const d=document.createElement('div');d.className='mystash-graph-link';d.style.cssText='display:flex;flex-direction:column;gap:4px;margin-top:4px';
const a=(h,t)=>`<a href="${h}" style="color:var(--secondary);text-decoration:none;font-weight:600">${t}</a>`;
d.innerHTML=a('/graph?project='+encodeURIComponent(proj),'🕸 Graph')+a('/shared/mystash/','📖 myStash docs')+(slug&&slug!=='index'?a('/graph?focus='+encodeURIComponent(slug)+'&depth=2','◎ Neighbourhood of this page'):'');
const ex=sb.querySelector('.explorer');ex?ex.before(d):sb.appendChild(d);}
if(slug==='index'){const art=document.querySelector('.center article');if(art){
const mon=document.createElement('div');mon.className='mystash-monitor';mon.style.cssText='margin:0 0 1.5rem';art.before(mon);
const run=()=>window.__mystashMonitor(mon);if(window.__mystashMonitor)run();
else{const sc=document.createElement('script');sc.src='/graph/monitor.js';sc.onload=run;document.head.appendChild(sc);}}}
if(slug==='index'||/^projects\\/[^/]+\\/index$/.test(slug)){const art=document.querySelector('.center article');if(!art)return;
const w=document.createElement('div');w.className='mystash-graph-embed';w.style.cssText='margin:0 0 1.5rem';
w.innerHTML=`<iframe src="/graph?embed=1&project=${encodeURIComponent(proj)}" title="Project graph" loading="lazy" style="width:100%;height:440px;border:1px solid var(--lightgray);border-radius:10px;display:block"></iframe>`;
art.before(w);}
if(slug==='index'){const bl=document.querySelector('.right.sidebar .backlinks');if(!bl)return;
const stb=document.createElement('div');stb.className='mystash-status';stb.style.cssText='margin-bottom:1rem';bl.before(stb);
const feed=()=>fetch('/graph/recent.json?limit=12',{cache:'no-store'}).then(r=>r.json()).then(items=>{
const e=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'})[c]);
const href=p=>'/'+p.split('/').map(encodeURIComponent).join('/').replace(/\\/(index|_index)$/,'/');
bl.classList.add('mystash-recent');
bl.innerHTML='<h3>New in myStash</h3><ul style="list-style:none;padding:0;margin:0">'+items.map(i=>
`<li style="margin:0 0 .8rem;line-height:1.35"><div style="font-size:.75rem;color:var(--gray)">${e(i.date.split('-').reverse().join('. '))}${i.time?' '+e(i.time):''} · ${e(i.author||'?')}</div>`+
(i.page?`<a class="internal" href="${href(i.page)}" style="font-weight:600">${e(i.title)}</a>`:`<b>${e(i.title)}</b>`)+
`<div style="font-size:.85rem;color:var(--darkgray)">${e(i.action)}: ${e(i.text)}</div></li>`).join('')+'</ul>'+
'<a href="/log" style="font-size:.8rem">Full log →</a>';});feed();
const go=()=>window.__mystashStatus(stb,feed);if(window.__mystashStatus)go();
else{const sc=document.createElement('script');sc.src='/graph/status.js';sc.onload=go;document.head.appendChild(sc);}}};
document.addEventListener('nav',add);add();})();</script>"""


# "Page was updated" banner + Reload button (the site is static and does not refresh itself).
REFRESH = '<script src="/graph/refresh.js" defer></script>'

LOG_RE = re.compile(r"^## \[(\d{4}-\d{2}-\d{2})(?: (\d{2}:\d{2}))?\] (\S+) \| (.+?)\n((?:- .*\n?)*)", re.M)
LINK_RE = re.compile(r"\[\[([^\]|#]+)(?:[|#][^\]]*)?\]\]")


def recent_changes(content: Path, limit: int = 15) -> list[dict]:
    """Latest entries from all log.md files (root + projects), newest first."""
    items = []
    for log in [content / "log.md", *sorted(content.glob("projects/*/log.md"))]:
        if not log.is_file():
            continue
        text = log.read_text(encoding="utf-8", errors="ignore")
        for order, m in enumerate(LOG_RE.finditer(text)):
            date, time, action, target, body = m.groups()
            link = LINK_RE.search(target)
            line = (body.strip().splitlines() or ["- "])[0][2:].strip()
            author = ""
            am = re.search(r"\(([^()]*(?:\([^()]*\)[^()]*)*)\)\s*$", line)
            if am:
                author, line = am.group(1), line[:am.start()].strip()
            items.append({
                "date": date, "time": time or "", "action": action,
                "page": link.group(1).strip() if link else "",
                "title": (link.group(1).split("/")[-1] if link else target.strip("` ")),
                "text": line, "author": author,
                "_key": (date, time or "", order),
            })
    items.sort(key=lambda i: i["_key"], reverse=True)
    items = items[:limit]
    for i in items:
        del i["_key"]
        f = content / f"{i['page']}.md"
        if i["page"] and f.is_file():
            tm = re.search(r"(?m)^title:\s*[\"']?(.+?)[\"']?\s*$", f.read_text(encoding="utf-8", errors="ignore")[:2000])
            h1 = re.search(r"(?m)^# (.+)$", f.read_text(encoding="utf-8", errors="ignore"))
            if tm or h1:
                i["title"] = (tm or h1).group(1).strip()
    return items


def page_attachments(content: Path) -> dict[str, list[str]]:
    """Images embedded in pages: {relative .md path: [image paths]} – for attachment nodes in the graph."""
    result: dict[str, list[str]] = {}
    if not content.is_dir():
        return result
    for md in content.rglob("*.md"):
        rel = md.relative_to(content)
        if any(part.startswith(".") for part in rel.parts):
            continue
        try:
            text = md.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        imgs = sorted({(m.group(1) or m.group(2)).strip().lstrip("./") for m in IMG_RE.finditer(text)})
        imgs = [i for i in imgs if "://" not in i]
        if imgs:
            result[rel.as_posix()] = imgs
    return result


def create_web(s: Settings | None = None) -> Starlette:
    cfg = s or default_settings
    root: Path = cfg.public

    def resolve(path: str) -> Path | None:
        base = root.resolve()
        rel = path.strip("/")
        for cand in (rel, f"{rel}.html", f"{rel}/index.html") if rel else ("index.html",):
            p = (base / cand).resolve()
            if (p == base or base in p.parents) and p.is_file():
                return p
        return None

    async def serve(request: Request):
        p = resolve(request.path_params.get("path", ""))
        if p and p.suffix == ".html":
            html = p.read_text(encoding="utf-8", errors="replace")
            if "</body>" in html:
                html = html.replace("</body>", GRAPH_LINK + REFRESH + "</body>", 1)
            return HTMLResponse(html)
        if p:
            return FileResponse(p)
        not_found = root / "404.html"
        if not_found.is_file():
            return FileResponse(not_found, status_code=404)
        if not (root / "index.html").is_file():
            return HTMLResponse(PLACEHOLDER)
        return HTMLResponse("Not found", 404)

    async def graph(request: Request):
        return FileResponse(STATIC / "graph.html")

    async def graph_lib(request: Request):
        return FileResponse(STATIC / "force-graph.min.js", media_type="application/javascript")

    async def graph_attachments(request: Request):
        return JSONResponse(page_attachments(cfg.content))

    async def recent(request: Request):
        return JSONResponse(recent_changes(cfg.content, int(request.query_params.get("limit", 15))))

    async def status_js(request: Request):
        return FileResponse(STATIC / "status.js", media_type="application/javascript",
                            headers={"Cache-Control": "no-cache"})

    async def refresh_js(request: Request):
        return FileResponse(STATIC / "refresh.js", media_type="application/javascript",
                            headers={"Cache-Control": "no-cache"})

    async def monitor_js(request: Request):
        return FileResponse(STATIC / "monitor.js", media_type="application/javascript",
                            headers={"Cache-Control": "no-cache"})

    async def metrics(request: Request):
        m = read_state(cfg.state_dir, "metrics")
        return JSONResponse({"now": time.time(), "bucket_s": m.get("bucket_s", 300), "buckets": m.get("buckets", []),
                             "capacity": capacity(cfg.content, read_state(cfg.state_dir, "rebuild"))},
                            headers={"Cache-Control": "no-store"})

    async def status(request: Request):
        top = recent_changes(cfg.content, 1)
        latest = "|".join([top[0]["date"], top[0]["time"], top[0]["page"], top[0]["text"]]) if top else ""
        return JSONResponse({"now": time.time(), "rebuild": read_state(cfg.state_dir, "rebuild"),
                             "snapshot": read_state(cfg.state_dir, "snapshot"), "latest_log": latest},
                            headers={"Cache-Control": "no-store"})

    return Starlette(routes=[
        Route("/graph", graph), Route("/graph/", graph),
        Route("/graph/force-graph.min.js", graph_lib),
        Route("/graph/attachments.json", graph_attachments),
        Route("/graph/recent.json", recent),
        Route("/graph/status.json", status),
        Route("/graph/status.js", status_js),
        Route("/graph/refresh.js", refresh_js),
        Route("/graph/monitor.js", monitor_js),
        Route("/graph/metrics.json", metrics),
        Route("/", serve), Route("/{path:path}", serve),
    ])


def run() -> None:
    uvicorn.run(create_web(), host=default_settings.host, port=default_settings.web_port)


if __name__ == "__main__":
    run()
