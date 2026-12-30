// The stars: every tracked startup of the default view, from data/sky.json (44 KB), and where each one stands.
//   across      metros west to east; inside a metro, startups keep their own west-to-east order
//   up          equity raised so far, log scale; startups with no known amount stand under the scale
//   brightness  how recently the startup has a dated fact
//   ring        an exit: acquired, public, closed, left Texas or listed as exited
export const SKY = { stars: [], metros: [], industries: [], byId: new Map(), asOf: '', funds: {} };
export const LO = 4.3;                                       // $20K, the foot of the scale
const slug = s => s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');
const frac = x => x - Math.floor(x);
export const rnd = (i, k) => frac(Math.sin(i * 12.9898 + k * 78.233) * 43758.5453);
// inverse of the normal curve (Acklam, central and tail parts), so a metro thins toward its edges
function normal(p) {
  if (p < .02425) { const q = Math.sqrt(-2 * Math.log(p)); return (((((-.007784894002430293 * q - .3223964580411365) * q - 2.400758277161838) * q - 2.549732539343734) * q + 4.374664141464968) * q + 2.938163982698783) / ((((.007784695709041462 * q + .3224671290700398) * q + 2.445134137142996) * q + 3.754408661907416) * q + 1); }
  if (p > 1 - .02425) return -normal(1 - p); const q = p - .5, r = q * q;
  return (((((-39.69683028665376 * r + 220.9460984245205) * r - 275.9285104469687) * r + 138.357751867269) * r - 30.66479806614716) * r + 2.506628277459239) * q / (((((-54.47609879822406 * r + 161.5858368580409) * r - 155.6989798598866) * r + 66.80131188771972) * r - 13.28068155288572) * r + 1);
}
export const bright = (ym, now) => { if (!ym) return .16; const age = Math.max(0, (now / 100 | 0) - (ym / 100 | 0) + (now % 100 - ym % 100) / 12); return .2 + .8 * Math.exp(-age / 3.1); };

let once;
export const loadSky = () => once ||= fetch('data/sky.json').then(r => r.json()).then(d => {
  const c = d.stars, now = +(d.as_of.slice(0, 4) + d.as_of.slice(5, 7)), per = new Map();
  SKY.asOf = d.as_of; SKY.metros = d.metros; SKY.industries = d.industries; SKY.funds = d.funds;
  SKY.stars = c.name.map((name, n) => {
    const m = c.metro[n], k = per.get(m) || 0; per.set(m, k + 1);
    return { n, id: c.id[n] || slug(name), name, m, metro: d.metros[m].key, k, city: d.cities[c.city[n]], eq: c.equity[n], last: c.last[n], gone: c.status[n] > 0, status: d.statuses[c.status[n]], inds: c.inds[n], label: c.label[n], round: c.round[n], lon: d.outside[n], b: bright(c.last[n], now), h: rnd(n, 5) };
  });
  SKY.stars.forEach(s => { s.q = Math.max(-1.18, Math.min(1.18, normal((s.k + .5) / per.get(s.m)) * .47)); SKY.byId.set(s.id, s); });
  SKY.cols = d.metros.map((m, i) => ({ m, i, n: per.get(i) || 0 })).filter(x => x.n && x.m.key !== 'rest-of-texas').sort((a, b) => a.m.lon - b.m.lon);
  return SKY;
});
// startups outside the default view (unconfirmed) join the sky only when a request asks for them
export function addStar(c, D) {
  if (SKY.byId.has(c.id)) return SKY.byId.get(c.id); const now = +(SKY.asOf.slice(0, 4) + SKY.asOf.slice(5, 7)), n = SKY.stars.length, h = rnd(c.i, 7);
  const s = { n, id: c.id, name: c.name, m: c.metro, metro: c.metroKey, q: Math.max(-1.18, Math.min(1.18, normal(.002 + h * .996) * .47)), city: c.city || '', eq: c.equity, last: c.last ? +(c.last.slice(0, 4) + c.last.slice(5, 7)) : 0, gone: c.status > 0, status: c.statusName, inds: c.inds, label: c.label, round: c.rounds.length ? 1 : 0, lon: D.metros[c.metro].key === 'rest-of-texas' ? c.lon : undefined, b: 0, h, extra: true };
  s.b = bright(s.last, now); SKY.stars.push(s); SKY.byId.set(c.id, s); return s;
}
// Column centres. A column is as wide as the square root of its count; what is left over goes to the real gaps in
// longitude, so West Texas stays as empty as it is. `full` is the share of the width given to columns.
const laid = new Map();
export function layout(full = .7) {
  if (laid.has(full)) return laid.get(full);
  const cols = SKY.cols, w = cols.map(c => 1.6 + Math.sqrt(c.n)), sum = w.reduce((a, b) => a + b, 0), hw = w.map(x => x / sum * full / 2);
  const run = g => { let x = hw[0]; const at = [x]; for (let i = 1; i < cols.length; i++) { x += Math.max((hw[i] + hw[i - 1]) * .94, g * (cols[i].m.lon - cols[i - 1].m.lon)); at.push(x); } return [at, x + hw.at(-1)]; };
  let lo = 0, hi = 1; for (let k = 0; k < 40; k++) { const g = (lo + hi) / 2; run(g)[1] > 1 ? hi = g : lo = g; }
  const [at, end] = run(lo), out = cols.map((c, i) => ({ ...c, x: at[i] / end, hw: hw[i] / end }));
  const byM = new Map(out.map(c => [c.i, c]));
  const lonX = lon => { if (lon <= out[0].m.lon) return out[0].x; for (let i = 1; i < out.length; i++) if (lon <= out[i].m.lon) { const a = out[i - 1], b = out[i]; return a.x + (b.x - a.x) * (lon - a.m.lon) / (b.m.lon - a.m.lon || 1); } return out.at(-1).x; };
  const L = { cols: out, byM, u: s => { const c = byM.get(s.m); return c ? c.x + s.q * c.hw : lonX(s.lon); } };
  laid.set(full, L); return L;
}
export const lv = eq => Math.log10(Math.max(10 ** LO, eq));
export const topV = () => SKY.top ||= Math.log10(Math.max(1e9, ...SKY.stars.map(s => s.eq))) + .16;
// Three to five for the night: tested comparisons first, then facts, one from each family of question so the pages differ.
export function choose(list, max = 5) {
  const out = [], fam = new Set(); for (const x of list) if (!fam.has(x.family) && out.length < max) { fam.add(x.family); out.push(x); }
  for (const x of list) if (out.length < Math.min(3, list.length) && !out.includes(x)) out.push(x);
  return out;
}
