// Capital flow: investor location -> metro arcs, and region -> metro -> industry -> stage.
// Everything here counts participations (one investor joining one round, or one portfolio link). Dollars are
// shown only for whole rounds, because the split between investors is almost never public.
import { D, F, css, esc, group, href, indName, metroName, num, sel, stageName, still, sum, uniq, usd, pct } from '../core.js';
import { bars, head, kpis, openLedger, opener, panel } from '../ui.js';
let usP, skP; const NS = 'http://www.w3.org/2000/svg';
const REG = { Texas: '--flare', 'Bay Area': '--bonnet', 'New York': '--violet', Boston: '--sage', Unknown: '--ink-3' };
const color = r => css(REG[r] || '--steel');
const lib = () => skP ||= new Promise((ok, no) => { const s = document.createElement('script'); s.src = 'vendor/d3-sankey.min.js'; s.onload = ok; s.onerror = no; document.head.append(s); });

export async function render(main) {
  usP ||= fetch('geo/us-albers.json').then(r => r.json()).then(lower48); const [us] = await Promise.all([usP, lib()]);
  const s = sel(), page = document.createElement('div'); page.className = 'page'; main.append(page); const open = opener(page);
  const pairs = uniq(s.links), known = pairs.filter(l => l.inv.region !== 'Unknown'), out = known.filter(l => !l.inv.tx), tx = known.filter(l => l.inv.tx);
  const r0 = s.rounds.filter(r => r.kind !== 'debt' && r.kind !== 'grant'), named = r0.filter(r => r.investors.length), un = r0.filter(r => !r.investors.length);
  page.innerHTML = head('Capital flow', 'Where the investors in tracked Texas startups are based, and what they back.')
    + kpis(open, [{ n: known.length ? pct(out.length / known.length) : 'n/a', l: 'of known investor links come from outside Texas', s: `${num(out.length)} of ${num(known.length)} links`, open: () => openLedger('links', out, 'Links from out-of-state investors') },
      { n: num(tx.length), l: 'links from Texas investors', open: () => openLedger('links', tx, 'Links from Texas investors') }, { n: usd(sum(named, r => r.amount)), l: 'in rounds that name an investor', s: `${num(named.length)} rounds, full size`, open: () => openLedger('rounds', named, 'Rounds with a named investor') },
      { n: usd(sum(un, r => r.amount)), l: 'in rounds that name none', s: `${num(un.length)} rounds, mostly Form D`, open: () => openLedger('rounds', un, 'Rounds with no investor named', 'Form D never lists the investors') }])
    + '<p class="note-box"><b>Read this first.</b> Arcs and bands count links, not dollars. Portfolio pages are read where they can be fetched, not chosen at random, and many investors named in the news have no sourced headquarters. Treat the out-of-state share as indicative.</p><div data-c class="stack"></div>';
  const box = page.querySelector('[data-c]');
  if (!known.length) { box.innerHTML = '<div class="empty">No sourced investor links match these filters.</div>'; return; }
  const loc = known.filter(l => l.inv.lat && l.co.metroKey), arcs = [...group(loc, l => `${l.inv.tx ? l.inv.metroKey : l.inv.region}|${l.co.metroKey}`)].map(([k, ls]) => { const [a, b] = k.split('|'); return { a, b, ls, tx: ls[0].inv.tx, lon: d3.mean(ls, l => l.inv.lon), lat: d3.mean(ls, l => l.inv.lat) }; }).filter(x => x.a !== x.b).sort((x, y) => y.ls.length - x.ls.length);
  panel(box, { id: 'arcs', title: 'From investor location to Texas metro', cap: `Line width shows the number of links. ${num(known.length - loc.length)} links to investors outside the U.S. or without a mapped city are in the table below.`, wide: true,
    head: ['From', 'To', 'Links'], rows: arcs.map(x => [x.tx ? metroName(x.a) : x.a, metroName(x.b), x.ls.length]), draw: f => drawArcs(f, us, arcs.slice(0, 70)) });
  sankeyPanel(box, pairs);
  const reg = [...group(pairs, l => l.inv.region)].sort((a, b) => b[1].length - a[1].length), g = document.createElement('div'); g.className = 'cols'; box.append(g);
  panel(g, { title: 'Links by investor region', cap: 'Unknown means we found the name in news but no sourced headquarters.', head: ['Region', 'Links'], rows: reg.map(([k, v]) => [k, v.length]), draw: f => { const o = opener(f); f.innerHTML = bars(o, reg.map(([k, v]) => ({ l: k, v: v.length, t: num(v.length), open: () => openLedger('links', v, `Links from ${k}`) })), 'b'); } });
  const mm = D.metros.map(m => { const ls = known.filter(l => l.co.metroKey === m.key), o = ls.filter(l => !l.inv.tx); return { m, ls, o }; }).filter(x => x.ls.length >= 15).sort((a, b) => b.o.length / b.ls.length - a.o.length / a.ls.length);
  panel(g, { title: 'Out-of-state share by metro', cap: 'Share of known-location links. Metros with fewer than 15 links are left out.', head: ['Metro', 'Out-of-state links', 'Known links', 'Share'], rows: mm.map(x => [x.m.name, x.o.length, x.ls.length, x.o.length / x.ls.length]), draw: f => { const o = opener(f); f.innerHTML = bars(o, mm.map(x => ({ l: x.m.name, v: x.o.length / x.ls.length, t: `${pct(x.o.length / x.ls.length)} of ${num(x.ls.length)}`, open: () => openLedger('links', x.o, `Out-of-state links to ${x.m.name}`) })), 'b'); } });
}
// Alaska and Hawaii sit where Texas arcs need room, and no tracked investor is based there.
const inset = r => { const x = d3.mean(r, p => p[0]), y = d3.mean(r, p => p[1]); return x < 380 && y > 470; };
export function lower48(us) {
  const g = o => o.type === 'FeatureCollection' ? { ...o, features: o.features.map(g) } : o.type === 'Feature' ? { ...o, geometry: g(o.geometry) } : o.type === 'GeometryCollection' ? { ...o, geometries: o.geometries.map(g) }
    : o.type === 'MultiPolygon' ? { ...o, coordinates: o.coordinates.filter(p => !inset(p[0])) } : o.type === 'MultiLineString' ? { ...o, coordinates: o.coordinates.filter(l => !inset(l)) } : o;
  return { ...us, nation: g(us.nation), states: g(us.states) };
}
const sv = (t, a, p) => { const e = document.createElementNS(NS, t); for (const k in a) e.setAttribute(k, a[k]); p?.append(e); return e; };
export function drawArcs(f, us, arcs) {
  const fs = Math.max(11, Math.min(26, 11 * 960 / (f.clientWidth || 960))), s = sv('svg', { viewBox: '8 0 960 604', style: `--fs:${fs}px`, role: 'img', 'aria-label': 'Arcs from investor regions into Texas metros', class: 'arcs' }, f), gp = d3.geoPath(), pr = d3.geoAlbersUsa().scale(1300).translate([487.5, 305]);
  sv('path', { d: gp(us.nation), class: 'us' }, s); sv('path', { d: gp(us.tx), class: 'us-tx' }, s); sv('path', { d: gp(us.states), class: 'us-l' }, s);
  const mx = Math.max(...arcs.map(a => a.ls.length)), w = d3.scaleSqrt([0, mx], [.4, 13]), mpos = k => { const m = D.metros.find(x => x.key === k); return m && m.lat ? pr([m.lon, m.lat]) : null; }, g = sv('g', {}, s), tip = document.createElement('div'); tip.className = 'tip'; tip.hidden = true; f.append(tip);
  const src = new Map();
  [...arcs].reverse().forEach((a, i) => {
    const p = a.tx ? mpos(a.a) : pr([a.lon, a.lat]), q = mpos(a.b); if (!p || !q) return; const dx = q[0] - p[0], dy = q[1] - p[1], L = Math.hypot(dx, dy), lift = a.tx ? .35 : .22, c = [p[0] + dx / 2 + dy * lift * (dx > 0 ? 1 : -1) * .6, p[1] + dy / 2 - L * lift];
    const d = `M${p}Q${c} ${q}`, col = color(a.tx ? 'Texas' : a.a), base = sv('path', { d, fill: 'none', stroke: col, 'stroke-width': w(a.ls.length), 'stroke-opacity': .38, 'stroke-linecap': 'round', class: 'arc', tabindex: 0, role: 'button', 'aria-label': `${a.tx ? metroName(a.a) : a.a} to ${metroName(a.b)}: ${a.ls.length} links` }, g);
    if (!still()) { const m = sv('path', { d, fill: 'none', stroke: col, 'stroke-width': Math.max(1.2, w(a.ls.length) * .5), 'stroke-dasharray': `${10} ${Math.max(60, L)}`, 'stroke-linecap': 'round', class: 'pulse', 'pointer-events': 'none' }, g); m.style.animationDuration = `${2.2 + (i % 7) * .3}s`; m.style.setProperty('--len', -(10 + Math.max(60, L))); }
    const txt = `${a.tx ? metroName(a.a) : a.a} to ${metroName(a.b)}: ${num(a.ls.length)} ${a.ls.length === 1 ? 'link' : 'links'}`, go = () => openLedger('links', a.ls, txt);
    base.onpointermove = e => { const r = f.getBoundingClientRect(); tip.hidden = false; tip.textContent = txt; tip.style.left = Math.min(r.width - 220, e.clientX - r.left + 12) + 'px'; tip.style.top = e.clientY - r.top - 34 + 'px'; base.setAttribute('stroke-opacity', .85); }; base.onpointerleave = () => { tip.hidden = true; base.setAttribute('stroke-opacity', .38); }; base.onclick = go; base.onkeydown = e => { if (e.key === 'Enter') go(); };
    if (!a.tx) { const t = src.get(a.a) || { n: 0, x: 0, y: 0 }; t.x += p[0] * a.ls.length; t.y += p[1] * a.ls.length; t.n += a.ls.length; src.set(a.a, t); }
  });
  const put = []; // largest first; a label that would land on another moves below its dot or is dropped
  for (const [k, t] of [...src].sort((a, b) => b[1].n - a[1].n)) {
    const x = t.x / t.n, y = t.y / t.n, txt = `${k} ${num(t.n)}`, w = txt.length * fs * .52, an = x > 820 ? 'end' : x < 90 ? 'start' : 'middle', x0 = an === 'end' ? x - w : an === 'start' ? x : x - w / 2;
    sv('circle', { cx: x, cy: y, r: 3, fill: color(k) }, s); if (t.n < 12) continue;
    const yy = [y - 9, y + fs + 6, y - 9 - fs * 1.2].find(q => !put.some(b => x0 < b[0] + b[2] && b[0] < x0 + w && Math.abs(q - b[1]) < fs * 1.15)); if (yy === undefined) continue;
    put.push([x0, yy, w]); sv('text', { x, y: yy, 'text-anchor': an, class: 'lbl' }, s).textContent = txt;
  }
  D.metros.filter(m => m.lat && arcs.some(a => a.b === m.key)).slice(0, 5).forEach(m => { const p = pr([m.lon, m.lat]); sv('circle', { cx: p[0], cy: p[1], r: 3.4, fill: css('--flare') }, s); });
}
function sankeyPanel(box, pairs) {
  const st = l => l.roundRow ? stageName(l.roundRow.stage) : 'No dated round', top = (f, n) => new Set([...group(pairs, f)].sort((a, b) => b[1].length - a[1].length).slice(0, n).map(x => x[0]));
  const tr = top(l => l.inv.region, 7), tm = top(l => l.co.metroKey, 5), ti = top(l => l.co.inds[0], 8);
  const cols = [l => tr.has(l.inv.region) ? l.inv.region : 'Other regions', l => tm.has(l.co.metroKey) ? metroName(l.co.metroKey) : 'Other metros', l => ti.has(l.co.inds[0]) ? indName(l.co.inds[0]) : 'Other industries', st];
  const nodes = new Map(), links = new Map(); const node = (i, n) => { const k = i + n; if (!nodes.has(k)) nodes.set(k, { key: k, name: n, col: i, ls: [] }); return nodes.get(k); };
  pairs.forEach(l => { const p = cols.map((f, i) => node(i, f(l))); p.forEach(n => n.ls.push(l)); for (let i = 0; i < 3; i++) { const k = p[i].key + '>' + p[i + 1].key + '|' + p[0].name; if (!links.has(k)) links.set(k, { source: p[i].key, target: p[i + 1].key, ls: [], region: p[0].name }); links.get(k).ls.push(l); } });
  const rows = [...links.values()].map(l => [l.region, nodes.get(l.source).name, nodes.get(l.target).name, l.ls.length]).sort((a, b) => b[3] - a[3]);
  panel(box, { id: 'sankey', wide: true, title: 'Region, metro, industry, stage', cap: 'Each investor and startup pair is counted once, under the startup’s main industry. “No dated round” means the link comes from a portfolio page.', head: ['Investor region', 'From', 'To', 'Links'], rows, draw: f => {
    const W = Math.max(720, Math.min(1180, f.clientWidth || 1000)), H = 560, wrap = document.createElement('div'); wrap.className = 'xscroll'; f.append(wrap);
    const s = sv('svg', { viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: 'img', 'aria-label': 'Flow of investor links from region to metro to industry to stage' }, wrap);
    const g = d3.sankey().nodeId(d => d.key).nodeWidth(11).nodePadding(11).nodeAlign(d3.sankeyLeft).extent([[4, 8], [W - 132, H - 8]])({ nodes: [...nodes.values()].map(n => ({ ...n })), links: [...links.values()].map(l => ({ ...l, value: l.ls.length })) });
    g.links.forEach(l => { const p = sv('path', { d: d3.sankeyLinkHorizontal()(l), fill: 'none', stroke: color(l.region), 'stroke-opacity': .32, 'stroke-width': Math.max(1, l.width), class: 'sk' }, s); sv('title', {}, p).textContent = `${l.region}: ${l.source.name} to ${l.target.name}, ${l.ls.length} links`; p.onclick = () => openLedger('links', l.ls, `${l.source.name} to ${l.target.name}`, `Investors from ${l.region}`); });
    g.nodes.forEach(n => { const r = sv('rect', { x: n.x0, y: n.y0, width: n.x1 - n.x0, height: Math.max(1.5, n.y1 - n.y0), fill: n.col === 0 ? color(n.name) : css('--ink-2'), class: 'sk', tabindex: 0, role: 'button', 'aria-label': `${n.name}: ${n.ls.length} links` }, s), go = () => openLedger('links', n.ls, n.name); r.onclick = go; r.onkeydown = e => { if (e.key === 'Enter') go(); }; if (n.y1 - n.y0 > 7) { const t = sv('text', { x: n.x1 + 6, y: (n.y0 + n.y1) / 2 + 4, class: 'lbl' }, s); t.textContent = `${n.name} ${num(n.ls.length)}`; } });
  } });
}
export const update = async main => { const y = main.scrollTop; main.innerHTML = ''; await render(main); main.scrollTop = y; };
