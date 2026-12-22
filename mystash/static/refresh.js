// myStash – "Page was updated" banner on every page of the site.
// The site is static (Quartz) – an open page does not change after a write. Every 10 s the script reads /graph/status.json:
// shows progress of a pending/running rebuild and, once done, offers a Reload button (and what changed).
(() => {
  if (window.__mystashRefresh) return;
  window.__mystashRefresh = true;
  const POLL_MS = 10000;
  const key = i => [i.date, i.time, i.page, i.text].join('|');
  const esc = s => String(s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'})[c]);
  const fmt = s => { s = Math.max(0, Math.round(s)); return s >= 60 ? Math.floor(s / 60) + ' min ' + (s % 60) + ' s' : s + ' s'; };
  let baseBuild, baseLog, dismissedBuild = null, offset = 0;

  const el = document.createElement('div');
  el.id = 'mystash-refresh';
  el.style.cssText = 'position:fixed;right:16px;bottom:16px;z-index:9999;max-width:min(440px,calc(100vw - 32px));display:none;'
    + 'font:14px/1.4 system-ui,sans-serif;color:#fff;border-radius:10px;padding:10px 14px;box-shadow:0 6px 24px #0006';
  document.documentElement.appendChild(el);
  const hide = () => { el.style.display = 'none'; };
  const show = (bg, html) => { el.style.background = bg; el.innerHTML = html; el.style.display = 'block'; };
  const btn = (id, label, primary) => `<button id="${id}" style="margin:8px 8px 0 0;padding:4px 12px;border-radius:6px;cursor:pointer;font:inherit;`
    + (primary ? 'border:0;background:#fff;color:#1f6f33;font-weight:600' : 'border:1px solid #fff8;background:transparent;color:#fff') + `">${label}</button>`;

  const changesSince = items => {
    const out = [];
    for (const i of items) { if (key(i) === baseLog) break; out.push(i); }
    return out;
  };

  const showDone = (st, items) => {
    const slug = (document.body && document.body.dataset.slug) || '';
    const changed = changesSince(items);
    const here = changed.some(i => i.page && (i.page === slug || i.page.replace(/\/(index|_index)$/, '') === slug.replace(/\/(index|_index)$/, '')));
    const list = changed.slice(0, 4).map(i => `<li>${esc(i.time)} · <b>${esc(i.title)}</b> <span style="opacity:.8">(${esc(i.action)})</span></li>`).join('');
    const more = changed.length > 4 ? `<li style="opacity:.8">… and ${changed.length - 4} more</li>` : '';
    show(here ? '#b5651d' : '#1f6f33',
      `<b>${here ? '✎ This page was changed' : '✓ myStash was updated'}</b>`
      + (changed.length ? `<ul style="margin:6px 0 0;padding-left:18px">${list}${more}</ul>` : '')
      + `<div>${btn('lw-rf-go', '⟳ Reload page', true)}${btn('lw-rf-x', 'Later', false)}</div>`);
    el.querySelector('#lw-rf-go').onclick = () => location.reload();
    el.querySelector('#lw-rf-x').onclick = () => { dismissedBuild = st.rebuild.finished_at; hide(); };
  };

  const poll = () => {
    if (document.hidden) return;
    fetch('/graph/status.json', {cache: 'no-store'}).then(r => r.json()).then(st => {
      const r = st.rebuild || {};
      offset = st.now - Date.now() / 1000;
      if (baseBuild === undefined) { baseBuild = r.finished_at || 0; baseLog = st.latest_log || ''; }
      const now = Date.now() / 1000 + offset, est = r.last_duration_s || 30;
      if (r.phase === 'waiting' && r.due_at) {
        show('#8a6a10', `⏳ New changes in myStash – the site will update in ~${fmt(r.due_at - now + est)}`);
      } else if (r.phase === 'running') {
        show('#2f5f9e', `⏳ Updating site and search… (~${fmt((r.started_at || now) + est - now)})`);
      } else if ((r.finished_at || 0) > baseBuild && r.finished_at !== dismissedBuild) {
        fetch('/graph/recent.json?limit=20', {cache: 'no-store'}).then(x => x.json()).then(items => showDone(st, items))
          .catch(() => showDone(st, []));
      } else hide();
    }).catch(() => {});
  };
  poll();
  setInterval(poll, POLL_MS);
  document.addEventListener('visibilitychange', poll);
})();
