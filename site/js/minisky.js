// A small, still sky for the older pages: every star faint, chosen investors joined as figures, or one startup marked.
import { D, F, css, group, sel, uniq } from './core.js';
const PROFILE = [[0, 30], [.2, 30], [.215, 20], [.27, 20], [.285, 11], [.5, 11], [.512, 6], [.74, 6], [.752, 2], [1, 2]];   // the caprock, stepping down to the coast
const ground = u => { for (let i = 1; i < PROFILE.length; i++) if (u <= PROFILE[i][0]) { const [a, b] = PROFILE[i - 1], [c, d] = PROFILE[i]; return b + (d - b) * (u - a) / (c - a || 1); } return 2; };
const SERIES = ['--bonnet', '--sage', '--violet'], FIGURE = ['--flare', '--sage', '--violet'], LO = 5, GONE = new Set(['acquired', 'public', 'shut_down', 'moved_out', 'exited']);
const frac = x => x - Math.floor(x), rnd = (i, k) => frac(Math.sin(i * 12.9898 + k * 78.233) * 43758.5453);
const gauss = (i, k) => Math.sqrt(-2 * Math.log(rnd(i, k) + 1e-9)) * Math.cos(2 * Math.PI * rnd(i, k + 1));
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
function tree(pts) {                           // shortest set of lines joining a portfolio's stars, like a constellation figure
  if (pts.length < 2) return []; const inT = new Set([0]), d = pts.map(() => Infinity), from = pts.map(() => 0), out = [];
  const upd = k => pts.forEach((p, j) => { if (inT.has(j)) return; const q = (p.x - pts[k].x) ** 2 + (p.y - pts[k].y) ** 2; if (q < d[j]) { d[j] = q; from[j] = k; } }); upd(0);
  while (inT.size < pts.length) { let b = -1; d.forEach((v, j) => { if (!inT.has(j) && (b < 0 || v < d[b])) b = j; }); inT.add(b); out.push([pts[from[b]], pts[b]]); upd(b); }
  return out;
}
function figure(pts) {
  if (pts.length > 64 || pts.length < 3) return tree(pts); const out = [], d = (a, b) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
  for (let i = 0; i < pts.length; i++) for (let j = i + 1; j < pts.length; j++) { const q = d(pts[i], pts[j]); if (!pts.some((r, k) => k !== i && k !== j && d(pts[i], r) < q && d(pts[j], r) < q)) out.push([pts[i], pts[j]]); }
  return out;
}
function lines(g, pts, grow = 1, gap = 3.5) {  // lines stop short of each star, as on a printed chart
  g.beginPath(); for (const [a, b] of figure(pts)) { const dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy), s = a.r + gap, e = d - b.r - gap; if (e - s < 2) continue; const t = s + (e - s) * grow; g.moveTo(a.x + dx * s / d, a.y + dy * s / d); g.lineTo(a.x + dx * t / d, a.y + dy * t / d); } g.stroke();
}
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
    const raised = mine.filter(p => p.e > 0), many = raised.length > 64;      // a very large portfolio is colored, not joined: its lines would be a net, not a figure
    g.strokeStyle = col; g.globalAlpha = .8; if (!many) lines(g, raised, 1, 2);
    g.globalAlpha = 1; g.fillStyle = many ? col : star; mine.forEach(p => { g.beginPath(); g.arc(p.x, p.y, p.r + .5, 0, 7); g.fill(); });
  });
  const me = company && pts.get(company.i);
  if (me) { g.fillStyle = css('--flare-hot'); g.beginPath(); g.arc(me.x, me.y, me.r + 1.4, 0, 7); g.fill(); g.strokeStyle = css('--ink'); g.lineWidth = 1; const r = me.r + 8; g.beginPath(); g.arc(me.x, me.y, r, 0, 7); for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) { g.moveTo(me.x + dx * (r + 2), me.y + dy * (r + 2)); g.lineTo(me.x + dx * (r + 7), me.y + dy * (r + 7)); } g.stroke(); }
  return !!(me || investors.some(v => P.members.get(v.i)?.size));
}
