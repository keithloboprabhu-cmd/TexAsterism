// Capital flow: investor location -> metro arcs, and region -> metro -> industry -> stage.
// Everything here counts participations (one investor joining one round, or one portfolio link). Dollars are
// shown only for whole rounds, because the split between investors is almost never public.
import { D, F, css, esc, group, href, indName, metroName, num, sel, stageName, still, sum, uniq, usd, pct } from '../core.js';
import { bars, head, kpis, openLedger, opener, panel } from '../ui.js';
let usP; const NS = 'http://www.w3.org/2000/svg';
const REG = { Texas: '--flare', 'Bay Area': '--bonnet', 'New York': '--violet', Boston: '--sage', Unknown: '--ink-3' };
const color = r => css(REG[r] || '--steel');

export async function render(main) {
  usP ||= fetch('geo/us-albers.json').then(r => r.json()).then(lower48); const us = await usP;
  const s = sel(), page = document.createElement('div'); page.className = 'page'; main.append(page); const open = opener(page);
  const pairs = uniq(s.links), known = pairs.filter(l => l.inv.region !== 'Unknown'), out = known.filter(l => !l.inv.tx), tx = known.filter(l => l.inv.tx);
  const r0 = s.equity, named = r0.filter(r => r.investors.length), un = r0.filter(r => !r.investors.length);
  page.innerHTML = head('Capital flow', 'Where the investors in tracked Texas startups are based, and what they back.')
    + kpis(open, [{ n: known.length ? pct(out.length / known.length) : 'n/a', l: 'of known investor links come from outside Texas', s: `${num(out.length)} of ${num(known.length)} links`, open: () => openLedger('links', out, 'Links from out-of-state investors') },
      { n: num(tx.length), l: 'links from Texas investors', open: () => openLedger('links', tx, 'Links from Texas investors') }, { n: usd(sum(named, r => r.amount)), l: 'in rounds that name an investor', s: `${num(named.length)} equity rounds, full size`, open: () => openLedger('rounds', named, 'Rounds with a named investor') },
      { n: usd(sum(un, r => r.amount)), l: 'in rounds that name none', s: `${num(un.length)} equity rounds, mostly Form D`, open: () => openLedger('rounds', un, 'Rounds with no investor named', 'Form D never lists the investors') }])
    + '<p class="note-box"><b>Read this first.</b> Arcs and bands count links, not dollars. Portfolio pages are read where they can be fetched, not chosen at random, and many investors named in the news have no sourced headquarters. Treat the out-of-state share as indicative.</p><div data-c class="stack"></div>';
  const box = page.querySelector('[data-c]');
  if (!known.length) { box.innerHTML = '<div class="empty">No sourced investor links match these filters.</div>'; return; }
  const placed = new Set(known.filter(l => l.inv.lat).map(l => l.inv.region)), loc = known.filter(l => l.co.metroKey && (l.inv.lat || !l.inv.tx && l.inv.region !== 'International' && placed.has(l.inv.region))), arcs = [...group(loc, l => `${l.inv.tx ? l.inv.metroKey : l.inv.region}|${l.co.metroKey}`)].map(([k, ls]) => { const [a, b] = k.split('|'); return { a, b, ls, tx: ls[0].inv.tx, lon: d3.mean(ls, l => l.inv.lon || undefined), lat: d3.mean(ls, l => l.inv.lat || undefined) }; }).filter(x => x.a !== x.b && x.lat).sort((x, y) => y.ls.length - x.ls.length);
  panel(box, { id: 'arcs', title: 'From investor location to Texas metro', cap: `Line width shows the number of links. ${num(known.length - loc.length)} links to investors outside the U.S. or without a mapped city are in the table below.`, wide: true,
    head: ['From', 'To', 'Links'], rows: arcs.map(x => [x.tx ? metroName(x.a) : x.a, metroName(x.b), x.ls.length]), draw: f => drawArcs(f, us, arcs.slice(0, 70)) });
  matrixPanel(box, pairs, { id: 'region-metro', title: 'Where each metro’s investors are based', key: l => l.co.metroKey, name: metroName, take: 6, all: 'All metros',
    cap: 'Investor and startup pairs, by the investor’s home region and the startup’s metro. A darker cell is a larger share of that metro’s column. “Unknown” means the investor was named in the news with no sourced headquarters.' });
  matrixPanel(box, pairs, { id: 'region-industry', title: 'What investors from each region back', key: l => l.co.inds, name: indName, take: 8, all: 'All industries',
    cap: 'The same pairs, by each industry the startup is tagged with, so the columns overlap. A darker cell is a larger share of that industry’s column.' });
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
  const fs = Math.max(12, Math.min(28, 12 * 960 / (f.clientWidth || 960))), s = sv('svg', { viewBox: '8 0 960 604', style: `--fs:${fs}px`, role: 'img', 'aria-label': 'Arcs from investor regions into Texas metros', class: 'arcs' }, f), gp = d3.geoPath(), pr = d3.geoAlbersUsa().scale(1300).translate([487.5, 305]);
  sv('path', { d: gp(us.nation), class: 'us' }, s); sv('path', { d: gp(us.tx), class: 'us-tx' }, s); sv('path', { d: gp(us.states), class: 'us-l' }, s);
  const mx = Math.max(...arcs.map(a => a.ls.length)), w = d3.scaleSqrt([0, mx], [.4, 13]), mpos = k => { const m = D.metros.find(x => x.key === k); return m && m.lat ? pr([m.lon, m.lat]) : null; }, g = sv('g', {}, s), tip = document.createElement('div'); tip.className = 'tip'; tip.hidden = true; f.append(tip);
  const src = new Map();
  [...arcs].reverse().forEach((a, i) => {
    const p = a.tx ? mpos(a.a) : pr([a.lon, a.lat]), q = mpos(a.b); if (!p || !q) return; const dx = q[0] - p[0], dy = q[1] - p[1], L = Math.hypot(dx, dy), lift = a.tx ? .35 : .22, c = [p[0] + dx / 2 + dy * lift * (dx > 0 ? 1 : -1) * .6, p[1] + dy / 2 - L * lift];
    const d = `M${p}Q${c} ${q}`, col = color(a.tx ? 'Texas' : a.a), base = sv('path', { d, fill: 'none', stroke: col, 'stroke-width': w(a.ls.length), 'stroke-opacity': .38, 'stroke-linecap': 'round', class: 'arc', tabindex: 0, role: 'button', 'aria-label': `${a.tx ? metroName(a.a) : a.a} to ${metroName(a.b)}: ${a.ls.length} links` }, g);
    const txt = `${a.tx ? metroName(a.a) : a.a} to ${metroName(a.b)}: ${num(a.ls.length)} ${a.ls.length === 1 ? 'link' : 'links'}`, go = () => openLedger('links', a.ls, txt);
    base.onpointermove = e => { const r = f.getBoundingClientRect(); tip.hidden = false; tip.textContent = txt; tip.style.left = Math.min(r.width - 220, e.clientX - r.left + 12) + 'px'; tip.style.top = e.clientY - r.top - 34 + 'px'; base.setAttribute('stroke-opacity', .85); }; base.onpointerleave = () => { tip.hidden = true; base.setAttribute('stroke-opacity', .38); }; base.onclick = go; base.onkeydown = e => { if (e.key === 'Enter') go(); };
    if (!a.tx) { const t = src.get(a.a) || { n: 0, x: 0, y: 0 }; t.x += p[0] * a.ls.length; t.y += p[1] * a.ls.length; t.n += a.ls.length; src.set(a.a, t); }
  });
  const put = []; // largest first; a label that would land on another moves below its dot or is dropped
  for (const [k, t] of [...src].sort((a, b) => b[1].n - a[1].n)) {
    const x = t.x / t.n, y = t.y / t.n, txt = `${k} ${num(t.n)}`, w = txt.length * fs * .56, an = x + w / 2 > 960 ? 'end' : x - w / 2 < 14 ? 'start' : 'middle', x0 = an === 'end' ? x - w : an === 'start' ? x : x - w / 2;
    sv('circle', { cx: x, cy: y, r: 3, fill: color(k) }, s); if (t.n < 12) continue;
    const yy = [y - 9, y + fs + 6, y - 9 - fs * 1.2].find(q => !put.some(b => x0 < b[0] + b[2] && b[0] < x0 + w && Math.abs(q - b[1]) < fs * 1.15)); if (yy === undefined) continue;
    put.push([x0, yy, w]); sv('text', { x, y: yy, 'text-anchor': an, class: 'lbl' }, s).textContent = txt;
  }
  D.metros.filter(m => m.lat && arcs.some(a => a.b === m.key)).slice(0, 5).forEach(m => { const p = pr([m.lon, m.lat]); sv('circle', { cx: p[0], cy: p[1], r: 3.4, fill: css('--flare') }, s); });
}
// Investor region down the side, a startup attribute across the top. Each cell opens its links.
function matrixPanel(box, pairs, { id, title, cap, key, name, take, all }) {
  const regs = [...group(pairs, l => l.inv.region)].sort((a, b) => (a[0] === 'Unknown') - (b[0] === 'Unknown') || b[1].length - a[1].length);
  const by = new Map(), cell = new Map(), add = (m, k, l) => (m.get(k) || m.set(k, []).get(k)).push(l); for (const l of pairs) for (const k of [key(l)].flat()) { add(by, k, l); add(cell, l.inv.region + '|' + k, l); }
  const cols = [...by].sort((a, b) => b[1].length - a[1].length).slice(0, take);
  panel(box, { id, wide: true, title, cap, head: ['Investor region', ...cols.map(c => name(c[0])), all], rows: regs.map(([r, ls]) => [r, ...cols.map(c => (cell.get(r + '|' + c[0]) || []).length), ls.length]), draw: f => {
    const o = opener(f);
    f.innerHTML = `<div class="xscroll"><table class="matrix"><thead><tr><th></th>${cols.map(c => `<th scope="col">${esc(name(c[0]))}</th>`).join('')}<th scope="col">${all}</th></tr></thead><tbody>${regs.map(([r, ls]) => `<tr><th scope="row">${esc(r)}</th>${cols.map(c => {
      const list = cell.get(r + '|' + c[0]) || []; if (!list.length) return '<td class="nil">·</td>';
      return `<td><button style="--a:${Math.round(5 + 60 * list.length / c[1].length)}%" ${o(() => openLedger('links', list, `${r} to ${name(c[0])}`))} aria-label="${esc(r)} to ${esc(name(c[0]))}: ${list.length} links, ${pct(list.length / c[1].length)} of the column. Open them">${num(list.length)}</button></td>`; }).join('')}<td class="nil" style="color:var(--ink-2)">${num(ls.length)}</td></tr>`).join('')}</tbody></table></div>`;
  } });
}
