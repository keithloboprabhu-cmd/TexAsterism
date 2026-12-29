// Round benchmarks: where a round sits among tracked rounds of the same stated stage, industry and period.
// One rule for who is compared, used by the startup page, by Explore and by the tests. Equity only: debt, grants and
// money whose kind no source states never enter, and a round whose source states no stage cannot be compared.
import { D, day, esc, indName, num, stageName, usd } from './core.js';

export const MIN = 20;                                       // fewer than this is too few to compare
const VAGUE = new Set(['unstated', 'other']);
export const fits = r => r.kind === 'equity' && r.amount > 0 && !!r.date && r.date <= D.meta.as_of && r.co.label < 2 && !VAGUE.has(r.stage);
// g: { stage, ind (an industry key, or 'any'), from, to }. A startup in two industries counts in both.
export const pool = g => D.rounds.filter(r => fits(r) && r.stage === g.stage && r.date >= g.from && r.date <= g.to && (g.ind === 'any' || r.co.inds.some(i => D.industries[i].key === g.ind)));
// the value a share q of the way up an ordered list, halfway between two rounds when it falls between them
export const quantile = (xs, q) => { const k = (xs.length - 1) * q, i = Math.floor(k); return xs[i] + (xs[Math.min(i + 1, xs.length - 1)] - xs[i]) * (k - i); };
export function sizes(rs) {
  const rows = [...rs].sort((a, b) => a.amount - b.amount || a.date.localeCompare(b.date)), v = rows.map(r => r.amount), n = rows.length;
  return n ? { n, rows, q1: quantile(v, .25), median: quantile(v, .5), q3: quantile(v, .75) } : { n, rows };
}
// the period of one round: its own year with the year before and the year after
export const around = y => ({ from: `${y - 1}-01-01`, to: `${y + 1}-12-31` });
const main = c => D.industries[c.inds[0]]?.key, known = k => k && k !== 'other';
export const groupOf = r => ({ stage: r.stage, ind: known(main(r.co)) ? main(r.co) : 'any', ...around(r.year) });

// ---- words -------------------------------------------------------------------------------------------
export function period(g) {
  const last = D.meta.as_of, a = g.from, b = g.to > last ? last : g.to, whole = a.endsWith('-01-01') && (b.endsWith('-12-31') || b === last), ya = a.slice(0, 4), yb = b.slice(0, 4);
  return whole ? ya === yb ? `in ${ya}` : `from ${ya} to ${yb}` : `from ${day(a)} to ${day(b)}`;
}
export const industry = g => g.ind === 'any' ? 'any industry' : D.industries.find(i => i.key === g.ind)?.label || g.ind;
export const groupName = g => `${stageName(g.stage)} rounds in ${industry(g)} ${period(g)}`;
export const groupKey = g => [g.stage, g.ind, g.from, g.to].join('.');
export function readGroup(s) {
  const [stage, ind, from, to] = String(s || '').split('.'), iso = /^\d{4}-\d\d-\d\d$/;
  return D.stages.some(x => x.key === stage) && !VAGUE.has(stage) && (ind === 'any' || D.industries.some(i => i.key === ind)) && iso.test(from) && iso.test(to) && from <= to ? { stage, ind, from, to } : null;
}
export const sizesHref = (g, at) => `#/explore?a.subject=rounds&a.stage=${g.stage}${g.ind === 'any' ? '' : `&a.industry=${g.ind}`}&a.date=${g.from}..${g.to > D.meta.as_of ? '' : g.to}&lens=sizes&size=${groupKey(g)}${at ? `&at=${encodeURIComponent(at)}` : ''}`;

// ---- records -----------------------------------------------------------------------------------------
const place = (s, r) => r.amount < s.q1 ? 'Below the middle half' : r.amount > s.q3 ? 'Above the middle half' : 'In the middle half';
export const benchItem = (r, group) => ({ name: r.co.name, href: `#/startup/${r.co.id}`, meta: [day(r.date), stageName(r.stage), indName(r.co.inds[0])].join(', '), amount: usd(r.amount), n: r.amount, url: r.url, rk: `${r.co.id}|${r.date}`, group });
// what each number opens: [title, items, note, groups]
export function benchRecords(which, g, s, r) {
  const down = [...s.rows].reverse(), name = groupName(g);
  if (which === 'half') return [`The middle half of ${name}`, down.filter(x => x.amount >= s.q1 && x.amount <= s.q3).map(x => benchItem(x)), 'About a quarter of the rounds are smaller than these and about a quarter are larger. Largest first.'];
  if (which === 'median') { const G = ['Above the median', 'At the median', 'Below the median']; return [`${name}, either side of the median`, down.map(x => benchItem(x, G[x.amount > s.median ? 0 : x.amount < s.median ? 2 : 1])), `The median is ${usd(s.median)}: as many rounds are larger as are smaller.${s.n % 2 ? '' : ' With an even count it is halfway between the two in the middle.'}`, G.map(x => [x, ''])]; }
  if (which === 'under' && r) return [`${name} smaller than this one`, down.filter(x => x.amount < r.amount).map(x => benchItem(x)), 'Largest first.'];
  return [name, down.map(x => benchItem(x, s.n >= MIN ? place(s, x) : undefined)), 'Equity rounds of tracked startups with a stated stage, an amount and a date. Largest first.', s.n >= MIN ? ['Above the middle half', 'In the middle half', 'Below the middle half'].map(x => [x, '']) : null];
}

// ---- the figure: one point for each round, heaped where its size falls on a log scale -------------------
export function strip(s, { w = 640, lit = () => false, self = null, pick = false } = {}) {
  const L = 8, R = 8, v = s.rows.map(r => r.amount).concat(self ? [self.amount] : []), a = Math.log10(Math.min(...v)), b = Math.log10(Math.max(...v)), pad = Math.max(.06, (b - a) * .03), lo = a - pad, hi = b + pad, X = n => L + (Math.log10(n) - lo) / (hi - lo) * (w - L - R);
  let p = Math.min(11, w / 40), col; for (; p > 3; p -= .5) { col = new Map(); for (const r of s.rows) { const c = Math.floor(X(r.amount) / p); (col.get(c) || col.set(c, []).get(c)).push(r); } if (Math.max(...[...col.values()].map(c => c.length)) * p <= 110) break; }
  const tall = Math.max(...[...col.values()].map(c => c.length)) * p, top = 24, base = top + Math.max(tall, 26) + 6, h = base + 26, rad = p * .36, x1 = X(s.q1), x2 = X(s.q3), xm = X(s.median), f = n => n.toFixed(1);
  const dots = [...col].flatMap(([c, rs]) => [...rs].sort((m, n) => lit(n) - lit(m)).map((r, i) => `<circle class="${lit(r) ? 'on' : ''}" ${pick ? `data-at="${esc(r.co.id)}"` : ''} cx="${f((c + .5) * p)}" cy="${f(base - 4 - (i + .5) * p)}" r="${f(rad)}"><title>${esc(`${r.co.name}, ${usd(r.amount)}, ${day(r.date)}`)}</title></circle>`)).join('');
  const ticks = []; for (let d = 3; d <= 11; d++) for (const m of [1, 2, 5]) { const n = m * 10 ** d; if (Math.log10(n) >= lo && Math.log10(n) <= hi) ticks.push(n); } const shown = []; for (const t of ticks.filter(t => /^1/.test(String(t))).concat(ticks.filter(t => !/^1/.test(String(t))))) if (X(t) > 14 && X(t) < w - 14 && shown.every(o => Math.abs(X(o) - X(t)) > 46)) shown.push(t);
  const right = xm > w * .7, mine = self ? X(self.amount) : 0;
  return `<svg class="strip" viewBox="0 0 ${w} ${f(h)}" role="img" aria-label="${esc(`${num(s.n)} rounds by size. Median ${usd(s.median)}, middle half ${usd(s.q1)} to ${usd(s.q3)}${self ? `, this round ${usd(self.amount)}` : ''}.`)}"><rect class="half" x="${f(x1)}" y="${top - 4}" width="${f(Math.max(1, x2 - x1))}" height="${f(base - top + 4)}"/><line class="base" x1="0" x2="${w}" y1="${f(base)}" y2="${f(base)}"/>${dots}<line class="mid" x1="${f(xm)}" x2="${f(xm)}" y1="${top - 4}" y2="${f(base)}"/><text class="ml" x="${f(xm + (right ? -6 : 6))}" y="12" ${right ? 'text-anchor="end"' : ''}>median ${usd(s.median)}</text>${self ? `<path class="me" d="M${f(mine)} ${f(base + 1)}l5 8h-10z"><title>${esc(`${self.co.name}, ${usd(self.amount)}`)}</title></path>` : ''}${shown.map(t => `<text x="${f(X(t))}" y="${f(base + 20)}" text-anchor="middle">${usd(t)}</text>`).join('')}</svg>`;
}
export const RULE = () => { const eq = D.rounds.filter(r => r.kind === 'equity' && r.co.label < 2 && r.amount > 0 && r.date && r.date <= D.meta.as_of); return `Equity rounds of tracked startups only. Debt, and money whose kind no source states, are left out. ${num(eq.filter(fits).length)} of ${num(eq.length)} dated equity rounds with an amount state a stage; a Form D filing never does.`; };

// ---- the startup page: each of its rounds that states a stage, newest first --------------------------------
export function benches(c) {
  return c.rounds.filter(fits).sort((a, b) => b.date.localeCompare(a.date)).map(r => { const g = groupOf(r); return { r, g, s: sizes(pool(g).filter(x => x !== r)) }; });
}
// num(key, text): the caller's button that opens a list
export function benchHtml(c, btn, w) {
  const bs = benches(c); if (!bs.length) return c.rounds.some(r => r.kind === 'equity' && r.co.label < 2) ? '<section class="benches"><h2>How its rounds compare</h2><p class="soft">No source states the stage of any of its equity rounds, so there is nothing fair to compare them with.</p></section>' : '';
  return `<section class="benches"><h2>How its rounds compare</h2>${bs.map(({ r, g, s }, i) => {
    const head = `<h3>${esc(stageName(r.stage))}, ${usd(r.amount)} <span>${day(r.date)}</span></h3>`, who = `<a href="#/match?stage=${g.stage}${g.ind === 'any' ? '' : `&industry=${g.ind}`}&size=${Math.round(r.amount)}">Who invests in rounds like it</a>`, among = `other ${esc(stageName(g.stage))} ${s.n === 1 ? 'round' : 'rounds'} in ${esc(industry(g))} ${esc(period(g))}`;
    if (s.n >= MIN) { const under = s.rows.filter(x => x.amount < r.amount).length; return `<div class="bench">${head}<p>Larger than ${under ? btn(`${i}.under`, num(under)) : 'none'} of the ${btn(`${i}.all`, num(s.n))} ${among}. The median is ${btn(`${i}.median`, usd(s.median))}; the middle half runs from ${btn(`${i}.half`, `${usd(s.q1)} to ${usd(s.q3)}`)}. ${who}</p>${strip(s, { w, self: r })}</div>`; }
    return `<div class="bench few">${head}<p>${s.n ? `Only ${btn(`${i}.all`, num(s.n))} ${among}: too few to compare. ${s.n === 1 ? 'It is' : 'They are'} ${[...s.rows].reverse().map(x => `<span class="nb"><a href="#/startup/${x.co.id}">${esc(x.co.name)}</a> ${usd(x.amount)}</span>`).join(', ')}.` : `No ${among}, so there is nothing to compare it with.`}${g.ind === 'any' ? '' : ` <a href="${sizesHref({ ...g, ind: 'any' }, c.id)}">See it among every industry</a>.`} ${who}</p></div>`; }).join('')}<p class="soft">${RULE()}${bs.some(b => b.s.n >= MIN) ? ' Each point is one round, by size on a log scale; the band is the middle half and the pointer is this round.' : ''}</p></section>`;
}
// a record list opened from that section: key is "<round>.<which>"
export function benchOpen(c, key) { const [i, which] = key.split('.'), b = benches(c)[+i]; return b && b.s.n ? benchRecords(which, b.g, b.s, b.r) : null; }

// ---- the group an Explore answer is set among -------------------------------------------------------------
const commonest = xs => { const m = new Map(); for (const x of xs) m.set(x, (m.get(x) || 0) + 1); return [...m].sort((a, b) => b[1] - a[1] || String(a[0]).localeCompare(String(b[0])))[0]?.[0]; };
// f: the filters of the request; rounds: the equity rounds of its answer. What the request names is kept; what it
// leaves open is taken from the answer: its latest stage-stated year, then its commonest stage, then industry.
export function groupFor(f, rounds) {
  let rs = rounds.filter(fits); if (!rs.length) return null; const as = D.meta.as_of, one = (l, ok = () => true) => l?.length === 1 && ok(l[0]) ? l[0] : null;
  const last = Math.max(...rs.map(r => r.year)), span = f.date ? { from: f.date.from || rs.map(r => r.date).sort()[0].slice(0, 4) + '-01-01', to: f.date.to || `${as.slice(0, 4)}-12-31` } : { from: `${last - 2}-01-01`, to: `${last}-12-31` };
  const near = rs.filter(r => r.date >= span.from && r.date <= span.to); if (near.length) rs = near;
  const stage = one(f.stages, s => !VAGUE.has(s)) || commonest(rs.map(r => r.stage)), at = rs.filter(r => r.stage === stage), ind = one(f.inds, known) || commonest(at.map(r => main(r.co)).filter(known)) || 'any';
  return { stage, ind, ...span };
}
