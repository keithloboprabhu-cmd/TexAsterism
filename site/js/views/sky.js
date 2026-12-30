// The night sky: every tracked startup is a star above the Texas horizon.
//   across      metros, west to east
//   up          equity raised so far, on a log scale
//   brightness  how recently it has a dated fact
//   ring        acquired, public, closed or moved away
// An investor's tracked portfolio draws as a constellation. So does what the filters leave, when there are few enough
// stars to read: a figure for each industry or metro picked. The year control replays the sky filling in.
import { D, F, HASH, badge, css, dateText, esc, group, href, indName, metroName, num, sel, still, sum, typeLabel, uniq, usd } from '../core.js';
import { openLedger } from '../ui.js';

const PROFILE = [[0, 30], [.2, 30], [.215, 20], [.27, 20], [.285, 11], [.5, 11], [.512, 6], [.74, 6], [.752, 2], [1, 2]];   // the caprock, stepping down to the coast
const ground = u => { for (let i = 1; i < PROFILE.length; i++) if (u <= PROFILE[i][0]) { const [a, b] = PROFILE[i - 1], [c, d] = PROFILE[i]; return b + (d - b) * (u - a) / (c - a || 1); } return 2; };
const SERIES = ['--bonnet', '--sage', '--violet'], FIGURE = ['--flare', '--sage', '--violet'], LO = 5, GONE = new Set(['acquired', 'public', 'shut_down', 'moved_out', 'exited']);
const frac = x => x - Math.floor(x), rnd = (i, k) => frac(Math.sin(i * 12.9898 + k * 78.233) * 43758.5453);
const gauss = (i, k) => Math.sqrt(-2 * Math.log(rnd(i, k) + 1e-9)) * Math.cos(2 * Math.PI * rnd(i, k + 1));

let root, canvas, g, W = 0, H = 0, year, timer, raf, ro, S, stars = [], byI = new Map(), cols = [], members = new Map();
let hover = null, picked = null, pins = [], peek = null, tab = 'con', find = '', played = false, geo = {}, figs = [], crowd = [], born = 0;

// ---- data ------------------------------------------------------------------------------------------
// Where every star sits. Shared by the full sky and the small skies on other pages.
function place(S) {
  const eq = group(S.equity, r => r.co.i), n = new Map(); S.companies.forEach(c => n.set(c.metroKey, (n.get(c.metroKey) || 0) + 1));
  const shown = D.metros.filter(m => m.key !== 'rest-of-texas' && m.lon != null && n.get(m.key)).sort((a, b) => a.lon - b.lon);
  const wt = shown.map(m => 1 + Math.sqrt(n.get(m.key)) / 7), tot = wt.reduce((a, b) => a + b, 0) || 1;
  let at = 0; const cols = shown.map((m, i) => { const w = wt[i] / tot, c = { m, n: n.get(m.key), x: at + w / 2, w }; at += w; return c; });
  const colOf = new Map(cols.map(c => [c.m.key, c]));
  const lonX = lon => {                       // startups outside a metro sit between their neighbours, by longitude
    if (lon <= cols[0].m.lon) return cols[0].x - cols[0].w * .4; const z = cols.at(-1); if (lon >= z.m.lon) return z.x + z.w * .4;
    for (let i = 1; i < cols.length; i++) if (lon <= cols[i].m.lon) { const a = cols[i - 1], b = cols[i]; return a.x + (b.x - a.x) * (lon - a.m.lon) / (b.m.lon - a.m.lon || 1); }
    return z.x;
  };
  const stars = !cols.length ? [] : S.companies.map(c => {
    const col = colOf.get(c.metroKey); let u;
    if (col) u = col.x + Math.max(-.47, Math.min(.47, gauss(c.i, 1) * .215)) * col.w; else if (c.lon != null) u = lonX(c.lon) + gauss(c.i, 1) * .005; else return null;
    let t = 0; const cum = (eq.get(c.i) || []).slice().sort((a, b) => a.year - b.year).map(r => [r.year, t += r.amount]);
    const yrs = c._yrs ||= [...new Set([...c.rounds, ...c.grantRows].map(x => x.year).filter(Boolean))].sort((a, b) => a - b);
    return { c, u: Math.max(.004, Math.min(.996, u)), cum, yrs, haze: rnd(c.i, 5), y: null, a: 0 };
  }).filter(Boolean);
  const byI = new Map(stars.map(s => [s.c.i, s]));
  const members = new Map(); uniq(S.links).forEach(l => { if (!byI.has(l.co.i)) return; if (!members.has(l.inv.i)) members.set(l.inv.i, new Set()); members.get(l.inv.i).add(l.co.i); });
  return { cols, stars, byI, members };
}
function build() {
  S = sel(); ({ cols, stars, byI, members } = place(S));
  pins = pins.filter(i => members.has(i)); if (picked && !byI.has(picked.c.i)) picked = null; else if (picked) picked = byI.get(picked.c.i); hover = null;
}
const eqAt = s => { let v = 0; for (const [y, t] of s.cum) { if (y > year) break; v = t; } return v; };
function aim(animate) {
  const top = Math.log10(Math.max(1e9, ...stars.map(s => s.cum.at(-1)?.[1] || 0)) * 2.2), sc = Math.min(1, H / 520);
  geo = { l: W < 600 ? 50 : 58, r: 16, top: W < 600 ? 104 : 132, base: H - 44, sc, lg: top }; geo.floor = geo.base - 30 * sc - 26; geo.span = geo.floor - geo.top;
  geo.x = u => geo.l + u * (W - geo.l - geo.r); geo.y = v => geo.floor - (Math.log10(v) - LO) / (top - LO) * geo.span; geo.g = u => geo.base - ground(u) * sc;
  let moving = false;
  for (const s of stars) {
    const c = s.c, on = (c.first_seen ?? 0) <= year, e = on ? eqAt(s) : 0, gy = geo.g(s.u); let last = 0; for (const y of s.yrs) { if (y > year) break; last = y; }
    const age = last ? year - last : 99;
    s.x = geo.x(s.u); s.e = e; s.on = on; s.ty = e > 0 ? geo.y(Math.max(1e5, e)) : gy - 5 - s.haze * 15; s.ta = !on ? 0 : age <= 1 ? 1 : age <= 3 ? .62 : .34;
    s.r = (e > 0 ? .9 + (Math.log10(Math.max(1e5, e)) - LO) * .46 : .8) * (W < 600 ? .7 : 1); s.hot = age <= 1 && e >= 1e8;
    s.gone = on && GONE.has(c.statusName) && (!c.exits.some(x => x.year) || c.exits.some(x => x.year && x.year <= year));
    if (s.y == null || !animate) { s.y = s.ty; s.a = s.ta; } else { if (s.a < .02 && s.ta > 0) s.y = gy - 3; moving = true; }
  }
  cancelAnimationFrame(raf);
  if (moving) { const step = () => { let far = 0; for (const s of stars) { s.y += (s.ty - s.y) * .2; s.a += (s.ta - s.a) * .22; far = Math.max(far, Math.abs(s.ty - s.y), Math.abs(s.ta - s.a) * 20); } draw(); if (far > .4) raf = requestAnimationFrame(step); else { for (const s of stars) { s.y = s.ty; s.a = s.ta; } draw(); } }; raf = requestAnimationFrame(step); }
  else draw();
}
// The figures the filters draw. Whether they are readable is judged on the final year, so a replay never starts a
// figure it would have to abandon.
function figures() {
  figs = []; crowd = []; const inv = F.investor && D.invById.get(F.investor); if (!W || !(inv || F.inds.size || F.metros.size || F.stages.size)) return;
  const at = s => { const e = s.cum.at(-1)?.[1] || 0; return e > 0 && { s, x: geo.x(s.u), y: geo.y(Math.max(1e5, e)) }; }, all = stars.map(at).filter(Boolean);
  const inds = D.industries.map((d, i) => ({ d, i })).filter(x => F.inds.has(x.d.key)), mets = D.metros.filter(m => F.metros.has(m.key)), where = mets.length && mets.length < 3 ? ` in ${mets.map(m => metroName(m.key)).join(' and ')}` : '';
  const sets = inv ? [[inv.name, () => true]] : inds.length ? inds.map(x => [indName(x.i) + where, s => s.c.inds.includes(x.i)]) : mets.length ? mets.map(m => [metroName(m.key), s => s.c.metroKey === m.key]) : [['Startups in these filters', () => true]];
  if (sets.length > 3) { crowd = [['these filters', all.length]]; return; }
  const got = sets.map(([name, f], k) => ({ name, col: inv ? '--bonnet' : FIGURE[k], pts: all.filter(p => f(p.s)) })).filter(x => x.pts.length > 2);
  const small = W < 600, cap = small ? 40 : 64, fits = x => { if (x.pts.length > cap) return false; const d = tree(x.pts).map(([a, b]) => Math.hypot(a.x - b.x, a.y - b.y)).sort((a, b) => a - b); return d[d.length >> 1] >= (small ? 7 : 12); };
  let used = 0; const ok = new Set([...got].sort((a, b) => a.pts.length - b.pts.length).filter(x => fits(x) && (used += x.pts.length) <= cap * 1.5));
  figs = got.filter(x => ok.has(x)).map(x => ({ ...x, pts: x.pts.map(p => p.s) })); crowd = got.filter(x => !ok.has(x)).map(x => [x.name, x.pts.length]);
}
function legend() {
  const say = []; if (figs.length) say.push(`Lines join ${F.investor ? 'the tracked startups of ' : 'tracked startups in '}${figs.map(f => f.name).join(', ')} with a known raise. ${F.investor ? '' : 'They show a match, not a partnership.'}`);
  if (crowd.length) say.push(`${crowd.map(([n, k]) => `${n === 'these filters' ? 'These filters leave' : n + ' has'} ${num(k)} stars`).join(', ')}: too many to join. Add a filter to draw ${crowd.length > 1 ? 'them' : 'it'}.`);
  root.querySelector('.night-note').textContent = say.join(' ') || 'Choose up to three investors, or filter by industry or metro, to join startups as constellations.';
}
function reveal() {                            // a new figure draws itself once, star to star
  born = still() ? 0 : performance.now(); if (!figs.length || !born) return; const step = () => { if (!root?.isConnected) return; draw(); if (performance.now() - born < 900) requestAnimationFrame(step); }; requestAnimationFrame(step);
}

// ---- drawing ---------------------------------------------------------------------------------------
function tree(pts) {                           // shortest set of lines joining a portfolio's stars, like a constellation figure
  if (pts.length < 2) return []; const inT = new Set([0]), d = pts.map(() => Infinity), from = pts.map(() => 0), out = [];
  const upd = k => pts.forEach((p, j) => { if (inT.has(j)) return; const q = (p.x - pts[k].x) ** 2 + (p.y - pts[k].y) ** 2; if (q < d[j]) { d[j] = q; from[j] = k; } }); upd(0);
  while (inT.size < pts.length) { let b = -1; d.forEach((v, j) => { if (!inT.has(j) && (b < 0 || v < d[b])) b = j; }); inT.add(b); out.push([pts[from[b]], pts[b]]); upd(b); }
  return out;
}
// The tree, plus the short links that close a loop: two stars join when no third star is nearer to both. This is what
// gives a figure its shape. Large sets keep the plain tree.
function figure(pts) {
  if (pts.length > 64 || pts.length < 3) return tree(pts); const out = [], d = (a, b) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
  for (let i = 0; i < pts.length; i++) for (let j = i + 1; j < pts.length; j++) { const q = d(pts[i], pts[j]); if (!pts.some((r, k) => k !== i && k !== j && d(pts[i], r) < q && d(pts[j], r) < q)) out.push([pts[i], pts[j]]); }
  return out;
}
function lines(g, pts, grow = 1, gap = 3.5) {  // lines stop short of each star, as on a printed chart
  g.beginPath(); for (const [a, b] of figure(pts)) { const dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy), s = a.r + gap, e = d - b.r - gap; if (e - s < 2) continue; const t = s + (e - s) * grow; g.moveTo(a.x + dx * s / d, a.y + dy * s / d); g.lineTo(a.x + dx * t / d, a.y + dy * t / d); } g.stroke();
}
function draw() {
  if (!g || !W) return; const v = css, dpr = Math.min(2, devicePixelRatio || 1);
  g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, W, H);
  const ink3 = v('--ink-3'), ink2 = v('--ink-2'), ink = v('--ink'), star = v('--star'), hot = v('--flare-hot'), line = v('--line'), bg = v('--bg'), sans = 'Inter, system-ui, sans-serif';
  // altitude lines
  g.font = `12px ${sans}`; g.textBaseline = 'middle'; g.lineWidth = 1;
  for (const a of [1e5, 1e6, 1e7, 1e8, 1e9, 1e10]) { const y = Math.round(geo.y(a)) + .5; if (y < geo.top - 2) break; g.strokeStyle = line; g.beginPath(); g.moveTo(geo.l, y); g.lineTo(W - geo.r, y); g.stroke(); g.fillStyle = ink3; g.textAlign = 'right'; g.fillText(usd(a), geo.l - 10, y); }
  g.textAlign = 'right'; g.fillStyle = ink3; g.fillText('none known', geo.l - 10, geo.floor + 16); g.textAlign = 'left'; g.fillText('Equity raised', geo.l, geo.top - 14);
  // constellations
  const shown = [...pins, ...(peek != null && !pins.includes(peek) ? [peek] : [])], member = new Set();
  shown.forEach(i => {
    const col = v(pins.includes(i) ? SERIES[pins.indexOf(i) % 3] : '--ink-2'), pts = [...(members.get(i) || [])].map(k => byI.get(k)).filter(s => s && s.a > .05);
    g.strokeStyle = col; g.globalAlpha = .75; g.lineWidth = 1; lines(g, pts.filter(s => s.e > 0), 1, 5);
    g.globalAlpha = 1; pts.forEach(s => { member.add(s); g.beginPath(); g.arc(s.x, s.y, s.r + 3.2, 0, 7); g.stroke(); });
    if (pts.length) { const t = pts.reduce((a, b) => b.y < a.y ? b : a), name = D.investors[i].name; g.font = `600 12.5px ${sans}`; g.fillStyle = col; g.textAlign = t.x > W - 160 ? 'right' : 'left'; g.textBaseline = 'alphabetic'; g.fillText(name, t.x + (t.x > W - 160 ? -8 : 8), t.y - 12); }
  });
  const boxes = [];
  if (!shown.length) figs.forEach(f => {
    const pts = f.pts.filter(s => s.a > .05 && s.e > 0); if (pts.length < 2) return; const col = v(f.col), p = Math.min(1, (performance.now() - born) / 900), grow = 1 - (1 - p) ** 3;
    g.strokeStyle = col; g.globalAlpha = .8; g.lineWidth = W < 600 ? .9 : 1.1; lines(g, pts, grow, W < 600 ? 2 : 3.5); g.globalAlpha = 1; f.live = pts;
  });
  // stars: quiet ones first, so the bright ones sit on top
  const dim = shown.length > 0;
  for (const pass of [0, 1]) for (const s of stars) {
    if (s.a < .02 || (s.a >= .9) !== !!pass) continue;
    g.globalAlpha = s.a * (dim && !member.has(s) ? .28 : 1); g.fillStyle = g.strokeStyle = s.hot ? hot : star;
    g.beginPath(); g.arc(s.x, s.y, s.gone ? s.r + .7 : s.r, 0, 7); if (s.gone) { g.lineWidth = 1; g.stroke(); } else g.fill();
  }
  g.globalAlpha = 1;
  // the highest stars carry their names
  g.font = `12.5px ${sans}`; g.textBaseline = 'middle'; const cap = W < 600 ? 5 : 12;
  [...stars].filter(s => s.a > .05 && s.e > 0 && (!dim || member.has(s))).sort((a, b) => b.e - a.e).slice(0, 60).some(s => {
    const w = g.measureText(s.c.name).width, left = s.x + s.r + 7 + w > W - geo.r, bx = left ? s.x - s.r - 7 - w : s.x + s.r + 7, b = [bx - 3, s.y - 9, bx + w + 3, s.y + 9];
    if (bx < geo.l || boxes.some(o => b[0] < o[2] && b[2] > o[0] && b[1] < o[3] && b[3] > o[1])) return false;
    boxes.push(b); g.textAlign = 'left'; if (dim || figs.length) { g.strokeStyle = bg; g.lineWidth = 5; g.lineJoin = 'round'; g.strokeText(s.c.name, bx, s.y); } g.fillStyle = member.has(s) ? ink : ink2; g.fillText(s.c.name, bx, s.y); return boxes.length >= cap;
  });
  // each figure is named beside its highest star, clear of the names already there
  if (!shown.length) figs.forEach(f => {
    const t = (f.live || []).reduce((a, b) => !a || b.y < a.y ? b : a, null); if (!t) return; g.font = `600 13px ${sans}`; const w = g.measureText(f.name).width; let x = Math.max(geo.l + 4, Math.min(W - geo.r - w, t.x - w / 2)), y = t.y - 20;
    for (let k = 0; k < 6 && boxes.some(o => x - 4 < o[2] && x + w + 4 > o[0] && y - 9 < o[3] && y + 9 > o[1]); k++) y -= 16;
    boxes.push([x - 3, y - 9, x + w + 3, y + 9]); g.fillStyle = v(f.col === '--flare' ? '--flare-hot' : f.col); g.textAlign = 'left'; g.strokeStyle = bg; g.lineWidth = 5; g.strokeText(f.name, x, y); g.fillText(f.name, x, y);
  });
  // the ground
  g.beginPath(); g.moveTo(0, H); g.lineTo(0, geo.base - PROFILE[0][1] * geo.sc); for (const [u, h] of PROFILE) g.lineTo(geo.x(u), geo.base - h * geo.sc); g.lineTo(W, geo.base - 2 * geo.sc); g.lineTo(W, H); g.closePath(); g.fillStyle = v('--bg'); g.fill();
  g.beginPath(); g.moveTo(0, geo.base - PROFILE[0][1] * geo.sc); for (const [u, h] of PROFILE) g.lineTo(geo.x(u), geo.base - h * geo.sc); g.lineTo(W, geo.base - 2 * geo.sc); g.strokeStyle = v('--rock'); g.lineWidth = 1; g.stroke();
  // reticle on the star under the pointer or the one opened
  for (const s of [picked, hover]) if (s && s.a > .02) { const r = s.r + 7; g.strokeStyle = ink; g.lineWidth = 1; g.beginPath(); g.arc(s.x, s.y, r, 0, 7); for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) { g.moveTo(s.x + dx * (r + 2), s.y + dy * (r + 2)); g.lineTo(s.x + dx * (r + 7), s.y + dy * (r + 7)); } g.stroke(); }
}
function size() {
  const b = canvas.parentElement.getBoundingClientRect(), dpr = Math.min(2, devicePixelRatio || 1); W = Math.round(b.width); H = Math.round(b.height); if (!W || !H) return;
  canvas.width = W * dpr; canvas.height = H * dpr; aim(false); figures(); legend(); draw(); axis(); card();
}

// ---- the parts around the sky ----------------------------------------------------------------------
function axis() {
  const px = W - geo.l - geo.r, placed = []; g.font = '500 12.5px Inter, system-ui, sans-serif';
  const html = new Map(); [...cols].sort((a, b) => b.n - a.n).forEach(c => {
    const x = geo.l + c.x * px;
    for (const name of (c.n >= 10 ? [c.m.name, c.m.short] : [c.m.name]).filter(Boolean)) { const w = Math.max(g.measureText(name).width, 30) + 18, box = [x - w / 2, x + w / 2]; if (box[0] < 2 || box[1] > W - 2 || placed.some(p => box[0] < p[1] && box[1] > p[0])) continue;
      placed.push(box); html.set(c, `<button style="left:${x.toFixed(1)}px" data-m="${c.m.key}" aria-pressed="${F.metros.has(c.m.key)}" aria-label="${esc(c.m.name)}: ${num(c.n)} startups. Select to filter" title="${esc(c.m.name)}"><b>${esc(name)}</b><span>${num(c.n)}</span></button>`); break; }
  });
  root.querySelector('.sky-metros').innerHTML = cols.map(c => html.get(c) || '').join('');
}
function readout() {
  const vis = stars.filter(s => s.on), rs = S.equity.filter(r => r.year <= year && byI.has(r.co.i)), inv = [...members.keys()];
  root.dataset.year = year;
  root.querySelector('.stats').innerHTML = `<button data-o="c"><b>${num(vis.length)}</b><span>tracked startups${year < F.y1 ? ` by ${year}` : ''}</span></button><button data-o="r"><b>${usd(sum(rs, r => r.amount))}</b><span>equity raised, ${F.y0} to ${year}</span></button><button data-o="i"><b>${num(inv.length)}</b><span>investors linked to them</span></button>`;
  root.querySelector('.yr').textContent = year; root.querySelector('.scrub input').value = year;
  root.querySelectorAll('.scrub-bars i').forEach(b => b.classList.toggle('on', +b.dataset.y <= year));
  const fresh = vis.filter(s => s.c.first_seen === year).length;
  root.querySelector('.ct').textContent = `${num(fresh)} first seen, ${usd(sum(rs.filter(r => r.year === year), r => r.amount))} raised${year === D.maxYear ? ' so far' : ''}`;
  const apart = S.unstated.filter(r => r.year <= year && byI.has(r.co.i)), line = root.querySelector('.night-apart'); line.hidden = !apart.length;
  line.innerHTML = `<button class="linkbtn" data-o="u">${usd(sum(apart, r => r.amount))}</button> more has no source saying it was equity. It is not in the total.`;
  root._open = { u: () => openLedger('rounds', apart, 'Announced money, kind not stated', 'No source says equity or debt'), c: () => openLedger('companies', vis.map(s => s.c), 'Tracked startups in the sky', year < F.y1 ? `First seen by ${year}` : 'The same records as the stars'), r: () => openLedger('rounds', rs, 'Equity raised'), i: () => openLedger('investors', inv.map(i => D.investors[i]), 'Investors linked to these startups') };
}
function dock() {
  const list = root.querySelector('.night-list'), q = find.trim().toLowerCase();
  root.querySelectorAll('[data-tab]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.tab === tab)));
  root.querySelector('.night-find').hidden = tab !== 'con'; root.querySelector('.night-note').hidden = tab !== 'con' && !figs.length && !crowd.length;
  if (tab === 'con') {
    const rows = [...members].map(([i, set]) => ({ v: D.investors[i], n: set.size })).filter(x => !q || x.v.name.toLowerCase().includes(q)).sort((a, b) => b.n - a.n || a.v.name.localeCompare(b.v.name)).slice(0, 60);
    list.innerHTML = rows.map(({ v, n }) => { const k = pins.indexOf(v.i); return `<li><button class="row" data-v="${v.i}" aria-pressed="${k >= 0}">${k >= 0 ? `<i style="background:var(${SERIES[k % 3]})"></i>` : ''}<span><b>${esc(v.name)}</b><small>${esc([typeLabel[v.typeName], v.tx ? v.city || 'Texas' : v.region !== 'Unknown' ? v.region : ''].filter(Boolean).join(', '))}</small></span><em>${num(n)}</em></button></li>`; }).join('') || '<li class="muted none">No investor by that name has a link in these filters.</li>';
  } else {
    const rs = S.equity.filter(r => r.date && r.date <= D.meta.as_of && r.year <= year && byI.has(r.co.i)).sort((a, b) => b.date.localeCompare(a.date)).slice(0, 40);
    list.innerHTML = rs.map(r => `<li><button class="row" data-c="${r.co.i}"><span><b>${esc(r.co.name)}</b><small>${dateText(r)}</small></span><em>${usd(r.amount)}</em></button></li>`).join('') || '<li class="muted none">No dated raises in these filters.</li>';
  }
}
function card() {
  const el = root.querySelector('.night-card'), s = picked; if (!s || s.a < .02) { el.hidden = true; return; }
  const c = s.c, backers = [...new Set(c.links.map(l => l.inv))].filter(v => members.has(v.i)).sort((a, b) => members.get(b.i).size - members.get(a.i).size).slice(0, 6);
  el.innerHTML = `<div class="pc"><button class="x" aria-label="Close">×</button><h4>${esc(c.name)}</h4><div class="w">${esc([c.city, indName(c.inds[0])].filter(Boolean).join(', '))} ${c.label ? badge(c) : ''}</div>
    <div>${s.e ? `<b>${usd(s.e)}</b> raised by ${year}` : `No equity found by ${year}`}${s.gone ? ` · ${esc({ acquired: 'acquired', public: 'went public', shut_down: 'shut down', moved_out: 'left Texas', exited: 'exited' }[c.statusName])}` : ''}</div>
    ${backers.length ? `<div class="backers"><small>Draw a backer’s constellation</small>${backers.map(v => `<button class="linkbtn" data-v="${v.i}">${esc(v.name)}</button>`).join('')}</div>` : ''}
    <div class="go"><a class="btn small primary" href="${href('startup/' + c.id)}">Open profile</a><a class="btn small" href="${href('map', { at: c.id })}">Show on map</a></div></div>`;
  el.hidden = false; const w = el.offsetWidth, h = el.offsetHeight; el.style.left = Math.max(8, Math.min(W - w - 8, s.x + 16)) + 'px'; el.style.top = Math.max(8, Math.min(H - h - 52, s.y - h / 2)) + 'px';
}
function tip() {
  const el = root.querySelector('.night-tip'), s = hover; if (!s || s === picked) { el.hidden = true; return; }
  el.innerHTML = `<b>${esc(s.c.name)}</b> ${s.e ? usd(s.e) : 'no equity found'}<br><span>${esc([s.c.city, indName(s.c.inds[0])].filter(Boolean).join(', '))}</span>`; el.hidden = false;
  el.style.left = Math.max(4, Math.min(W - el.offsetWidth - 4, s.x + 14)) + 'px'; el.style.top = Math.max(4, s.y - el.offsetHeight - 10) + 'px';
}
const near = e => { const b = canvas.getBoundingClientRect(), x = e.clientX - b.left, y = e.clientY - b.top; let best = null, d = (e.pointerType === 'touch' ? 22 : 13) ** 2; for (const s of stars) { if (s.a < .02) continue; const q = (s.x - x) ** 2 + (s.y - y) ** 2; if (q < d) { d = q; best = s; } } return best; };
function pin(i) { const k = pins.indexOf(i); if (k >= 0) pins.splice(k, 1); else { pins.push(i); if (pins.length > 3) pins.shift(); } peek = null; history.replaceState(null, '', href('sky', pins.length ? { pin: pins.map(p => D.investors[p].id).join(',') } : {})); dock(); draw(); }
const stop = () => { clearInterval(timer); timer = null; const b = root?.querySelector('.play'); if (b) b.textContent = 'Play'; };
function setYear(y, animate = true) { year = y; aim(animate && !still()); readout(); if (tab === 'raise') dock(); card(); }
function play() { if (year >= F.y1) setYear(F.y0, false); root.querySelector('.play').textContent = 'Pause'; timer = setInterval(() => { if (year >= F.y1) return stop(); setYear(year + 1); }, still() ? 1500 : 650); }

export async function render(main) {
  main.innerHTML = `<div class="night"><h1 class="sr">Night sky: tracked Texas startups by metro, equity raised and recent activity</h1>
    <div class="night-sky"><canvas role="img" aria-label="Chart: each tracked startup as a point. Left to right are metros from west to east; higher points have raised more equity; brighter points were active more recently. The first total above opens the same records as a table."></canvas>
      <div class="sky-metros" role="group" aria-label="Metros, west to east. Select one to filter"></div>
      <div class="map-readout"><div class="stats" role="group" aria-label="Totals. Open any number to see its records"></div></div>
      <ul class="night-key"><li><i class="k1"></i>Higher: more equity raised</li><li><i class="k2"></i>Brighter: active more recently</li><li><i class="k3"></i>Ring: acquired, public or closed</li></ul>
      <div class="night-tip tip" hidden></div><div class="night-card" hidden></div></div>
    <aside class="dock night-dock" aria-label="Year, constellations and latest raises"><div class="dock-head">
      <div class="scrub"><div class="scrub-top"><span class="yr"></span><span class="ct" aria-live="polite"></span><button class="btn small play">Play</button></div><div class="scrub-bars" aria-hidden="true"></div><input type="range" aria-label="Year" min="${F.y0}" max="${F.y1}" step="1"><div class="scrub-axis"><span>${F.y0}</span><span>Equity raised by year</span><span>${F.y1}</span></div></div>
      <p class="night-apart" hidden></p>
      <div class="seg" role="group" aria-label="List"><button data-tab="con">Constellations</button><button data-tab="raise">Latest raises</button></div>
      <input class="find night-find" type="search" placeholder="Find an investor" aria-label="Find an investor">
      <p class="night-note" aria-live="polite"></p></div>
      <ol class="dock-list night-list"></ol></aside></div>`;
  root = main.firstElementChild; canvas = root.querySelector('canvas'); g = canvas.getContext('2d'); stars.forEach(s => { s.y = null; });
  pins = (HASH().q.get('pin') || '').split(',').map(id => D.invById.get(id)?.i).filter(i => i != null).slice(0, 3);
  build(); year = F.y1; bars();
  canvas.onpointermove = e => { const s = near(e); if (s !== hover) { hover = s; canvas.style.cursor = s ? 'pointer' : ''; draw(); tip(); } };
  canvas.onpointerleave = () => { hover = null; draw(); tip(); };
  canvas.onclick = e => { picked = near(e); hover = null; tip(); card(); draw(); };
  root.querySelector('.night-card').onclick = e => { if (e.target.closest('.x')) { picked = null; card(); draw(); } const b = e.target.closest('[data-v]'); if (b) { tab = 'con'; pin(+b.dataset.v); } };
  root.querySelector('.stats').onclick = root.querySelector('.night-apart').onclick = e => { const b = e.target.closest('[data-o]'); if (b) root._open[b.dataset.o](); };
  root.querySelector('.sky-metros').onclick = e => { const b = e.target.closest('[data-m]'); if (b) window.wc.setFilters(f => { f.metros.has(b.dataset.m) ? f.metros.delete(b.dataset.m) : f.metros.add(b.dataset.m); }); };
  const rng = root.querySelector('.scrub input'); rng.oninput = () => { stop(); setYear(+rng.value); };
  root.querySelector('.play').onclick = () => timer ? stop() : play();
  root.querySelector('.seg').onclick = e => { const b = e.target.closest('[data-tab]'); if (b) { tab = b.dataset.tab; dock(); } };
  root.querySelector('.night-find').oninput = e => { find = e.target.value; dock(); };
  const list = root.querySelector('.night-list');
  list.onclick = e => { const v = e.target.closest('[data-v]'), c = e.target.closest('[data-c]'); if (v) pin(+v.dataset.v); if (c) { picked = byI.get(+c.dataset.c) || null; card(); draw(); } };
  list.onpointerover = e => { const v = e.target.closest('[data-v]'), c = e.target.closest('[data-c]'); if (v && peek !== +v.dataset.v) { peek = +v.dataset.v; draw(); } if (c) { hover = byI.get(+c.dataset.c) || null; draw(); tip(); } };
  list.onpointerleave = () => { peek = null; hover = null; draw(); tip(); };
  list.onfocusin = e => { const v = e.target.closest('[data-v]'); if (v) { peek = +v.dataset.v; draw(); } };
  ro = new ResizeObserver(size); ro.observe(canvas.parentElement); size(); readout(); dock();
  document.fonts?.ready.then(() => root?.isConnected && draw());
  // once per visit, replay the sky filling in
  if (!played && !still() && F.y1 > F.y0 && !pins.length && !HASH().q.has('y')) { played = true; setYear(F.y0, false); setTimeout(() => root?.isConnected && !timer && year === F.y0 && play(), 500); }
}
function bars() {
  const by = group(S.equity, r => r.year), ys = []; for (let y = F.y0; y <= F.y1; y++) ys.push([y, sum(by.get(y) || [], r => r.amount)]);
  const mx = Math.max(1, ...ys.map(y => y[1])); root.querySelector('.scrub-bars').innerHTML = ys.map(([y, v]) => `<i data-y="${y}" style="height:${100 * v / mx}%" title="${y}: ${usd(v)}"></i>`).join('');
}
export function update() {
  stop(); const old = new Map(stars.map(s => [s.c.i, s])); build(); stars.forEach(s => { const o = old.get(s.c.i); if (o) { s.y = o.y; s.a = o.a; } });
  year = F.y1; const r = root.querySelector('.scrub input'); r.min = F.y0; r.max = F.y1; const ax = root.querySelectorAll('.scrub-axis span'); ax[0].textContent = F.y0; ax[2].textContent = F.y1;
  bars(); aim(!still()); figures(); legend(); reveal(); axis(); readout(); dock(); card();
}
export function leave() { stop(); cancelAnimationFrame(raf); ro?.disconnect(); root = null; g = null; stars.forEach(s => { s.y = null; }); }

// A small, still sky for other pages: every star faint, with chosen investors joined as constellations or one startup marked.
export function miniSky(el, { investors = [], company = null, h = 190 } = {}) {
  const P = place(sel()), W = el.clientWidth || 640, dpr = Math.min(2, devicePixelRatio || 1), c = document.createElement('canvas');
  c.width = W * dpr; c.height = h * dpr; c.style.cssText = `width:100%;height:${h}px;display:block`; c.setAttribute('role', 'img');
  c.setAttribute('aria-label', company ? `${company.name} among all tracked startups, placed by metro and equity raised` : `Tracked startups of ${investors.map(v => v.name).join(', ')}, joined as constellations, placed by metro and equity raised`);
  el.replaceChildren(c); const g = c.getContext('2d'); g.scale(dpr, dpr);
  const top = Math.log10(Math.max(1e9, ...P.stars.map(s => s.cum.at(-1)?.[1] || 0)) * 2.2), base = h - 8, floor = base - 14;
  const pts = new Map(P.stars.map(s => { const e = s.cum.at(-1)?.[1] || 0; return [s.c.i, { e, x: 6 + s.u * (W - 12), y: e > 0 ? floor - (Math.log10(Math.max(1e5, e)) - LO) / (top - LO) * (floor - 14) : base - 3 - s.haze * 8, r: e > 0 ? .7 + (Math.log10(Math.max(1e5, e)) - LO) * .3 : .6 }]; }));
  const star = css('--star'), on = investors.length || company;
  g.fillStyle = star; g.globalAlpha = on ? .2 : .6; for (const p of pts.values()) { g.beginPath(); g.arc(p.x, p.y, p.r, 0, 7); g.fill(); }
  g.globalAlpha = 1; g.strokeStyle = css('--line'); g.lineWidth = 1; g.beginPath(); g.moveTo(0, base + .5); g.lineTo(W, base + .5); g.stroke();
  investors.forEach((v, k) => {
    const mine = [...(P.members.get(v.i) || [])].map(i => pts.get(i)).filter(Boolean), col = css(SERIES[k % 3]);
    g.strokeStyle = col; g.globalAlpha = .8; lines(g, mine.filter(p => p.e > 0), 1, 2);
    g.globalAlpha = 1; g.fillStyle = star; mine.forEach(p => { g.beginPath(); g.arc(p.x, p.y, p.r + .5, 0, 7); g.fill(); });
  });
  const me = company && pts.get(company.i);
  if (me) { g.fillStyle = css('--flare-hot'); g.beginPath(); g.arc(me.x, me.y, me.r + 1.4, 0, 7); g.fill(); g.strokeStyle = css('--ink'); g.lineWidth = 1; const r = me.r + 8; g.beginPath(); g.arc(me.x, me.y, r, 0, 7); for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) { g.moveTo(me.x + dx * (r + 2), me.y + dy * (r + 2)); g.lineTo(me.x + dx * (r + 7), me.y + dy * (r + 7)); } g.stroke(); }
  return !!(me || investors.some(v => P.members.get(v.i)?.size));
}
