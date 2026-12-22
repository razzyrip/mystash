// myStash – monitoring on the landing page: load over time (/graph/metrics.json) + estimated usage against limits.
// window.__mystashMonitor(box): renders and refreshes every minute; range 24 h (5 min buckets) / 7 days (1 h buckets).
(() => {
  const KINDS = [['search', 'search', '#3a7bd5'], ['read', 'read', '#3fa34d'], ['write', 'write', '#e0a020'], ['other', 'other', '#9aa0a6']];
  const RANGES = {'24h': {span: 86400, step: 300, label: '24 h'}, '7d': {span: 7 * 86400, step: 3600, label: '7 days'}};
  const e = s => String(s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'})[c]);
  const hm = t => new Date(t * 1000).toLocaleTimeString(undefined, {hour: '2-digit', minute: '2-digit'});
  const dhm = t => new Date(t * 1000).toLocaleString(undefined, {day: 'numeric', month: 'numeric', hour: '2-digit', minute: '2-digit'});
  const num = n => n == null ? '?' : Number(n).toLocaleString();
  const gaugeColor = p => p == null ? 'var(--gray)' : p < 60 ? '#3fa34d' : p < 85 ? '#e0a020' : '#d9534f';
  let timer = null, range = '24h';

  const aggregate = (j) => {
    const {span, step} = RANGES[range], end = Math.ceil(j.now / step) * step, start = end - span;
    const slots = Array.from({length: span / step}, (_, i) => ({t: start + i * step, search: 0, read: 0, write: 0, other: 0,
      errors: 0, ms_sum: 0, ms_max: 0, rebuilds: 0, rebuild_s: 0}));
    for (const b of j.buckets || []) {
      const i = Math.floor((b.t - start) / step);
      if (i < 0 || i >= slots.length) continue;
      const s = slots[i];
      for (const k of ['search', 'read', 'write', 'other', 'errors', 'ms_sum', 'rebuilds', 'rebuild_s']) s[k] += b[k] || 0;
      s.ms_max = Math.max(s.ms_max, b.ms_max || 0);
    }
    slots.forEach(s => { s.total = s.search + s.read + s.write + s.other; });
    return slots;
  };

  const chart = (slots) => {
    const W = 1000, H = 110, n = slots.length, bw = W / n, max = Math.max(1, ...slots.map(s => s.total));
    const unit = RANGES[range].step === 300 ? '5 min' : 'hour';
    let svg = `<svg viewBox="0 0 ${W} ${H + 8}" preserveAspectRatio="none" style="width:100%;height:130px;display:block">`;
    for (const f of [0.5, 1]) svg += `<line x1="0" x2="${W}" y1="${H - H * f}" y2="${H - H * f}" stroke="var(--lightgray)" stroke-width="1" vector-effect="non-scaling-stroke"/>`;
    slots.forEach((s, i) => {
      const x = i * bw, tip = `${dhm(s.t)}\n${s.total} calls / ${unit}` +
        KINDS.map(([k, l]) => s[k] ? `\n  ${l}: ${s[k]}` : '').join('') +
        (s.total ? `\navg. latency ${Math.round(s.ms_sum / s.total)} ms, max ${s.ms_max} ms` : '') +
        (s.errors ? `\nerrors: ${s.errors}` : '') + (s.rebuilds ? `\nrebuild: ${s.rebuilds}x (${Math.round(s.rebuild_s)} s)` : '');
      svg += `<g><title>${e(tip)}</title><rect x="${x}" y="0" width="${bw}" height="${H + 8}" fill="transparent"/>`;
      let y = H;
      for (const [k, , c] of KINDS) {
        if (!s[k]) continue;
        const h = H * s[k] / max; y -= h;
        svg += `<rect x="${x + bw * 0.1}" y="${y}" width="${Math.max(bw * 0.8, 1)}" height="${h}" fill="${c}"/>`;
      }
      if (s.rebuilds) svg += `<rect x="${x}" y="${H + 2}" width="${Math.max(bw, 2)}" height="6" fill="#8a6fd1"/>`;
      if (s.errors) svg += `<rect x="${x}" y="0" width="${Math.max(bw, 2)}" height="3" fill="#d9534f"/>`;
      svg += '</g>';
    });
    svg += '</svg>';
    const ticks = [0, 0.25, 0.5, 0.75, 1].map(f => slots[Math.min(n - 1, Math.round(f * (n - 1)))].t);
    const fmtT = range === '24h' ? hm : dhm;
    return `<div style="position:relative">${svg}<div style="position:absolute;top:0;left:4px;font-size:.68rem;color:var(--gray)">max ${max} / ${unit}</div></div>
      <div style="display:flex;justify-content:space-between;font-size:.68rem;color:var(--gray);margin-top:2px">${ticks.map(t => `<span>${fmtT(t)}</span>`).join('')}</div>`;
  };

  const summary = (j, slots) => {
    const hourAgo = j.now - 3600, last = (j.buckets || []).filter(b => b.t >= hourAgo - 300);
    const sum = k => last.reduce((a, b) => a + (b[k] || 0), 0);
    const total = KINDS.reduce((a, [k]) => a + sum(k), 0), ms = sum('ms_sum');
    const peak = slots.reduce((p, s) => s.total > p.total ? s : p, {total: 0});
    const rb = slots.reduce((a, s) => a + s.rebuilds, 0), rbs = slots.reduce((a, s) => a + s.rebuild_s, 0);
    const busy = slots.filter(s => s.total).length;
    const item = (k, v) => `<div><div style="font-size:.7rem;color:var(--gray)">${k}</div><div style="font-weight:600">${v}</div></div>`;
    return `<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(95px,1fr));gap:.4rem 1rem;margin:.3rem 0 .6rem;font-size:.85rem">
      ${item('Last hour', `${num(total)} calls`)}
      ${item('Avg. latency (1 h)', total ? Math.round(ms / total) + ' ms' : '—')}
      ${item('Peak (' + RANGES[range].label + ')', peak.total ? `${peak.total} at ${(range === '24h' ? hm : dhm)(peak.t)}` : '—')}
      ${item('Active buckets', `${busy} / ${slots.length}`)}
      ${item('Rebuilds', rb ? `${rb}x, avg. ${Math.round(rbs / rb)} s` : '—')}
      ${item('Errors / rejections', num(slots.reduce((a, s) => a + s.errors, 0)))}</div>`;
  };

  const gauges = (cap) => `<div style="font-size:.78rem;font-weight:600;margin:.8rem 0 .3rem">Usage (estimate against architecture limits)</div>
    <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:.5rem 1.5rem">` +
    (cap || []).map(c => `<div title="${e(c.why)}${c.detail ? ' (' + e(c.detail) + ')' : ''}">
      <div style="display:flex;justify-content:space-between;font-size:.75rem;color:var(--darkgray)"><span>${e(c.label)}</span>
      <span style="font-variant-numeric:tabular-nums">${num(c.value)} / ~${num(c.limit)}${c.key === 'rebuild_s' ? ' s' : ''} · <b>${c.pct == null ? '?' : c.pct + ' %'}</b></span></div>
      <div style="height:6px;border-radius:3px;background:var(--lightgray);overflow:hidden;margin-top:3px">
      <div style="height:100%;width:${Math.min(100, c.pct || 0)}%;min-width:${c.pct ? 2 : 0}px;background:${gaugeColor(c.pct)};border-radius:3px"></div></div></div>`).join('') +
    `</div><div style="font-size:.68rem;color:var(--gray);margin-top:.4rem">Limits are estimates – above ~85 % consider a different setup (e.g. splitting the stash).</div>`;

  window.__mystashMonitor = (box) => {
    if (timer) clearInterval(timer);
    let last = null;
    const render = () => {
      if (!last) return;
      const slots = aggregate(last);
      box.innerHTML = `<div style="border:1px solid var(--lightgray);border-radius:10px;padding:.7rem .9rem">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:.5rem;flex-wrap:wrap">
        <b>📈 myStash load</b>
        <span style="font-size:.72rem;color:var(--gray);display:flex;gap:.7rem;align-items:center;flex-wrap:wrap">
        ${KINDS.map(([, l, c]) => `<span><i style="display:inline-block;width:9px;height:9px;background:${c};border-radius:2px"></i> ${l}</span>`).join('')}
        <span><i style="display:inline-block;width:9px;height:4px;background:#8a6fd1"></i> rebuild</span>
        ${Object.entries(RANGES).map(([k, r]) => `<button data-r="${k}" style="font-size:.72rem;padding:1px 8px;border-radius:6px;cursor:pointer;border:1px solid var(--lightgray);background:${k === range ? 'var(--secondary)' : 'transparent'};color:${k === range ? 'var(--light)' : 'var(--darkgray)'}">${r.label}</button>`).join('')}
        </span></div>${summary(last, slots)}${chart(slots)}${gauges(last.capacity)}</div>`;
      box.querySelectorAll('button[data-r]').forEach(b => b.onclick = () => { range = b.dataset.r; render(); });
    };
    const poll = () => {
      if (!box.isConnected) { clearInterval(timer); timer = null; return; }
      fetch('/graph/metrics.json', {cache: 'no-store'}).then(r => r.json()).then(j => { last = j; render(); }).catch(() => {});
    };
    poll(); timer = setInterval(poll, 60000);
  };
})();
