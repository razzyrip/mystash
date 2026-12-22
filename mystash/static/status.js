// myStash – update countdown on the landing page (above "New in myStash").
// window.__mystashStatus(box, onChange): renders 2 bars (site+search rebuild, history snapshot),
// polls /graph/status.json every 5 s, ticks the countdown every second; onChange() on a new write / finished rebuild.
(() => {
  let timers = [];
  const fmt = s => { s = Math.max(0, Math.round(s)); return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0'); };
  const hm = t => new Date(t * 1000).toLocaleTimeString(undefined, {hour: '2-digit', minute: '2-digit'});
  const bar = (id, label) => `<div style="margin:0 0 .7rem"><div style="display:flex;justify-content:space-between;gap:.5rem;font-size:.78rem;color:var(--darkgray)">
    <span>${label}</span><span id="${id}-t" style="white-space:nowrap;font-variant-numeric:tabular-nums"></span></div>
    <div style="height:6px;border-radius:3px;background:var(--lightgray);overflow:hidden;margin-top:3px">
    <div id="${id}-b" style="height:100%;width:0;border-radius:3px;transition:width 1s linear,background .3s"></div></div>
    <div id="${id}-s" style="font-size:.7rem;color:var(--gray);margin-top:2px"></div></div>`;
  const set = (box, id, pct, color, text, sub) => {
    const b = box.querySelector('#' + id + '-b'); if (!b) return;
    b.style.width = Math.max(0, Math.min(100, pct)) + '%'; b.style.background = color;
    box.querySelector('#' + id + '-t').textContent = text; box.querySelector('#' + id + '-s').textContent = sub || '';
  };
  window.__mystashStatus = (box, onChange) => {
    timers.forEach(clearInterval); timers = [];
    box.innerHTML = '<h3>Updates</h3>' + bar('lw-rb', '🔄 Site and search') + bar('lw-sn', '🕓 History snapshot');
    let st = null, offset = 0, lastKey = null;
    const tick = () => {
      if (!st || !box.isConnected) return;
      const now = Date.now() / 1000 + offset, r = st.rebuild || {}, est = r.last_duration_s || 30;
      if (r.phase === 'waiting' && r.due_at) {
        const total = (r.due_at - r.scheduled_at) + est, left = (r.due_at - now) + est;
        set(box, 'lw-rb', 100 * (1 - left / total), '#e0a020', 'in ~' + fmt(left),
          `New write (${r.pending || 1}) waiting for rebuild – then it will be on the site and in search`);
      } else if (r.phase === 'running') {
        const left = (r.started_at + est) - now;
        set(box, 'lw-rb', 100 * (1 - Math.max(left, 0) / est), '#3a7bd5', left > 0 ? 'in ~' + fmt(left) : 'a moment…',
          'Rebuild in progress (snapshot, search index, site)');
      } else {
        set(box, 'lw-rb', 100, '#3fa34d', r.finished_at ? 'up to date ✓' : '—',
          r.finished_at ? `Last rebuild ${hm(r.finished_at)}${r.last_duration_s ? ` (took ${Math.round(r.last_duration_s)} s)` : ''}` : 'No rebuild yet');
      }
      const s = st.snapshot || {};
      if (s.last_at) {
        const iv = s.interval_s || 900, left = s.last_at + iv - now;
        set(box, 'lw-sn', 100 * (1 - Math.max(left, 0) / iv), '#8a6fd1', left > 0 ? 'in ' + fmt(left) : 'any moment',
          `Last ${hm(s.last_at)} · backup every ${Math.round(iv / 60)} min`);
      } else set(box, 'lw-sn', 0, '#8a6fd1', '—', 'No periodic snapshot yet');
    };
    const poll = () => {
      if (!box.isConnected) { timers.forEach(clearInterval); timers = []; return; }
      fetch('/graph/status.json', {cache: 'no-store'}).then(r => r.json()).then(j => {
        offset = j.now - Date.now() / 1000; st = j;
        const key = [j.latest_log, (j.rebuild || {}).finished_at].join('|');
        if (lastKey !== null && key !== lastKey && onChange) onChange();
        lastKey = key; tick();
      }).catch(() => {});
    };
    poll(); timers.push(setInterval(poll, 5000), setInterval(tick, 1000));
  };
})();
