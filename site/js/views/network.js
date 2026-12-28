// Co-investment graph. Starts with one investor and grows only when a node is opened.
import { D, HASH, css, esc, group, href, num, sel, still, usd, coLink, invLink, indName } from '../core.js';
import { head } from '../ui.js';
const LIMIT = 140; let sim;
export async function render(main, id) {
  const s = sel(), page = document.createElement('div'); page.className = 'page net'; main.append(page);
  const byInv = group(s.links, l => l.inv), byCo = group(s.links, l => l.co), nCo = v => new Set((byInv.get(v) || []).map(l => l.co)).size;
  const shared = v => { let n = 0; new Set((byInv.get(v) || []).map(l => l.co)).forEach(c => { if (new Set(byCo.get(c).map(l => l.inv)).size > 1) n++; }); return n; };
  const ranked = [...byInv.keys()].map(v => [v, shared(v)]).filter(x => x[1]).sort((a, b) => b[1] - a[1]);
  const start = D.invById.get(id) || D.byId.get(id) || ranked[0]?.[0];
  page.innerHTML = head('Network', 'Who backs the same companies. Start with one investor, then open any circle or diamond to bring in its links.', `<select id="pick" aria-label="Start from an investor">${ranked.slice(0, 60).map(([v, n]) => `<option value="${esc(v.id)}" ${v === start ? 'selected' : ''}>${esc(v.name)} · ${n} shared</option>`).join('')}</select><button class="btn" id="reset">Start over</button>`)
    + '<div class="netbox"><div class="netfig"></div><aside class="side-card netside" aria-live="polite"></aside></div>';
  if (!start) { page.querySelector('.netbox').innerHTML = '<div class="empty">No linked investors match these filters.</div>'; return; }
  const fig = page.querySelector('.netfig'), side = page.querySelector('.netside');
  page.querySelector('#pick').onchange = e => { location.hash = href('network/' + e.target.value); }; page.querySelector('#reset').onclick = () => boot();
  const W = () => fig.clientWidth || 800, H = Math.max(420, Math.min(680, innerHeight - 230));
  let nodes, links, opened, note = '';
  const isCo = n => n.co, key = x => (x.lat !== undefined && 'equity' in x ? 'c:' : 'i:') + x.id;
  const nd = x => { const k = key(x); let n = nodes.get(k); if (!n) { n = { k, x: W() / 2 + Math.random() * 60 - 30, y: H / 2 + Math.random() * 60 - 30, co: k[0] === 'c', d: x, name: x.name }; nodes.set(k, n); } return n; };
  function expand(n) {
    opened.add(n.k); note = ''; const ls = n.co ? byCo.get(n.d) || [] : byInv.get(n.d) || [];
    let other = [...new Set(ls.map(l => n.co ? l.inv : l.co))];
    if (!n.co) other = other.sort((a, b) => (new Set((byCo.get(b) || []).map(l => l.inv)).size - new Set((byCo.get(a) || []).map(l => l.inv)).size) || b.equity - a.equity); else other.sort((a, b) => nCo(b) - nCo(a));
    const room = Math.max(6, Math.min(n.co ? (W() < 600 ? 8 : 14) : (W() < 600 ? 10 : 24), LIMIT - nodes.size)), cut = other.length - room; if (cut > 0) note = `Showing ${room} of ${other.length}, the best connected first.`;
    other.slice(0, room).forEach(o => { const m = nd(o); if (m.x === undefined) { m.x = n.x; m.y = n.y; } const lk = [n.k, m.k].sort().join('|'); if (!links.has(lk)) links.set(lk, { source: n, target: m }); });
    // connect what is already on screen
    nodes.forEach(m => { if (m.co) (byCo.get(m.d) || []).forEach(l => { const v = nodes.get('i:' + l.inv.id); if (v) { const lk = [v.k, m.k].sort().join('|'); if (!links.has(lk)) links.set(lk, { source: v, target: m }); } }); });
  }
  function boot() { nodes = new Map(); links = new Map(); opened = new Set(); const n = nd(start); n.fx = null; expand(n); if (!n.co) [...nodes.values()].filter(m => m.co).slice(0, 6).forEach(m => { const x = [...new Set(byCo.get(m.d).map(l => l.inv))].filter(v => v !== start).sort((a, b) => nCo(b) - nCo(a)).slice(0, W() < 600 ? 2 : 4); x.forEach(v => { const q = nd(v); const lk = [q.k, m.k].sort().join('|'); if (!links.has(lk)) links.set(lk, { source: q, target: m }); }); }); draw(); info(n); }
  function info(n) {
    const ls = n.co ? byCo.get(n.d) || [] : byInv.get(n.d) || [], o = [...new Set(ls.map(l => n.co ? l.inv : l.co))];
    side.innerHTML = `<h3 style="font-size:15px">${n.co ? coLink(n.d) : invLink(n.d)}</h3><p class="src">${n.co ? `${esc(n.d.city || '')} · ${esc(n.d.inds.map(indName).join(', '))}${n.d.equity ? ` · ${usd(n.d.equity)} raised` : ''}` : `${esc(n.d.city || 'HQ not known')} · ${num(nCo(n.d))} tracked startups`}</p>
      ${opened.has(n.k) ? '' : `<button class="btn small primary" data-x>Bring in its ${n.co ? 'investors' : 'startups'}</button>`}${note ? `<p class="src" style="margin-top:8px">${note}</p>` : ''}<h3 style="margin-top:14px">${n.co ? 'Investors' : 'Startups'} <span class="muted">${o.length}</span></h3><div class="kv-list netlist">${o.slice(0, 40).map(x => `<a href="${href((n.co ? 'investor/' : 'startup/') + x.id)}"><b>${esc(x.name)}</b></a>`).join('')}</div>`;
    const b = side.querySelector('[data-x]'); if (b) b.onclick = () => { expand(n); draw(); info(n); };
  }
  function draw() {
    sim?.stop(); const w = W(), N = [...nodes.values()], L = [...links.values()], deg = new Map(); L.forEach(l => { deg.set(l.source, (deg.get(l.source) || 0) + 1); deg.set(l.target, (deg.get(l.target) || 0) + 1); });
    const r = n => n.co ? 4 + Math.min(6, (deg.get(n) || 1)) : 6 + Math.min(9, Math.sqrt(nCo(n.d)) * 1.3);
    fig.innerHTML = ''; const svg = d3.select(fig).append('svg').attr('width', w).attr('height', H).attr('role', 'group').attr('aria-label', 'Network of investors and startups'), g = svg.append('g');
    svg.call(d3.zoom().scaleExtent([.4, 4]).on('zoom', e => g.attr('transform', e.transform)));
    const ln = g.append('g').attr('stroke', css('--line')).selectAll('line').data(L).join('line').attr('stroke-width', 1.2);
    const nn = g.append('g').selectAll('g').data(N).join('g').attr('class', 'nn').attr('tabindex', 0).attr('role', 'button').attr('aria-label', n => `${n.co ? 'Startup' : 'Investor'} ${n.name}`)
      .on('click', (e, n) => { if (!opened.has(n.k)) { expand(n); draw(); } info(n); }).on('keydown', (e, n) => { if (e.key === 'Enter') { if (!opened.has(n.k)) { expand(n); draw(); } info(n); side.querySelector('a')?.focus(); } })
      .on('mouseenter', (e, n) => { const on = new Set([n]); L.forEach(l => { if (l.source === n) on.add(l.target); if (l.target === n) on.add(l.source); }); nn.classed('dim', m => !on.has(m)); ln.classed('hot', l => l.source === n || l.target === n); }).on('mouseleave', () => { nn.classed('dim', false); ln.classed('hot', false); })
      .call(d3.drag().on('start', (e, n) => { if (!e.active) sim.alphaTarget(.2).restart(); n.fx = n.x; n.fy = n.y; }).on('drag', (e, n) => { n.fx = e.x; n.fy = e.y; }).on('end', (e, n) => { if (!e.active) sim.alphaTarget(0); n.fx = n.fy = null; }));
    nn.append('path').attr('d', n => d3.symbol(n.co ? d3.symbolCircle : d3.symbolDiamond, n.co ? Math.PI * r(n) ** 2 : r(n) ** 2 * 2.4)()).attr('fill', n => css(n.co ? '--flare' : '--bonnet')).attr('stroke', css('--bg')).attr('stroke-width', 1.5);
    const big = new Set([...N].sort((a, b) => (b.co ? 0 : 50) + (deg.get(b) || 0) - (a.co ? 0 : 50) - (deg.get(a) || 0)).slice(0, w < 600 ? 7 : 26));
    nn.append('text').attr('x', n => r(n) + 4).attr('y', 4).attr('class', n => 'nl' + (big.has(n) || opened.has(n.k) ? '' : ' faint')).text(n => n.name.length > 26 ? n.name.slice(0, 25) + '…' : n.name);
    const lab = nn.select('text');
    const place = () => { N.forEach(n => { n.x = Math.max(14, Math.min(w - 20, n.x)); n.y = Math.max(14, Math.min(H - 14, n.y)); }); ln.attr('x1', l => l.source.x).attr('y1', l => l.source.y).attr('x2', l => l.target.x).attr('y2', l => l.target.y); nn.attr('transform', n => `translate(${n.x},${n.y})`); lab.attr('text-anchor', n => n.x > w - 130 ? 'end' : 'start').attr('x', n => (r(n) + 4) * (n.x > w - 130 ? -1 : 1)); };
    sim = d3.forceSimulation(N).force('l', d3.forceLink(L).distance(w < 600 ? 62 : 92).strength(.45)).force('c', d3.forceManyBody().strength(w < 600 ? -190 : -420)).force('x', d3.forceX(w / 2).strength(.03)).force('y', d3.forceY(H / 2).strength(.05)).force('k', d3.forceCollide(n => r(n) + (w < 600 ? 9 : 18))).on('tick', place);
    sim.stop(); sim.tick(still() ? 260 : 130); place(); if (!still()) sim.alpha(.25).restart();
  }
  boot();
}
export const leave = () => sim?.stop();
export const update = async (main, id) => { sim?.stop(); main.innerHTML = ''; await render(main, id); };
