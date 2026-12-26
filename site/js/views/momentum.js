// A transparent momentum score with adjustable weights, backtested against simple baselines.
// Every input is an event dated on or before the cutoff, so a backtest cannot see the future.
import { el, num, money } from '../util.js';
import { D, filtered } from '../data.js';

export const FEATURES = [
  ['fresh', 'How recent the last raise is', 3],
  ['count', 'Equity raises in the last 24 months', 2],
  ['amount', 'Amount raised in the last 24 months (log)', 1],
  ['backers', 'Named investors joining in the last 24 months', 1],
  ['grants', 'Research and state awards in the last 24 months', 1],
  ['accel', 'More raises than in the 24 months before', 1],
];
const WINDOW = 24;
const CUTOFFS = ['2019-12', '2021-12', '2023-12'];
const month = (d) => (d ? Number(d.slice(0, 4)) * 12 + Number(d.slice(5, 7) || 1) - 1 : null);

let events = null;
function eventIndex() {
  if (events) return events;
  events = D.companies.map(() => ({ raises: [], grants: [] }));
  for (const r of D.rounds) if (r.kind === 'equity' && r.date) events[r.c].raises.push({ m: month(r.date), amount: r.amount || 0, investors: r.investors });
  for (const g of D.grants) if (g.date) events[g.c].grants.push(month(g.date));
  return events;
}

export function features(i, T) {
  const e = eventIndex()[i];
  const past = e.raises.filter((r) => r.m <= T);
  const grants = e.grants.filter((m) => m <= T);
  if (!past.length && !grants.length) return null;
  const recent = past.filter((r) => r.m > T - WINDOW);
  const before = past.filter((r) => r.m <= T - WINDOW && r.m > T - 2 * WINDOW);
  const last = past.length ? Math.max(...past.map((r) => r.m)) : null;
  return {
    fresh: last == null ? 0 : Math.max(0, 1 - (T - last) / 36),
    count: recent.length,
    amount: Math.log10(1 + recent.reduce((s, r) => s + r.amount, 0)),
    backers: new Set(recent.flatMap((r) => r.investors)).size,
    grants: grants.filter((m) => m > T - WINDOW).length,
    accel: Math.max(0, recent.length - before.length),
    last, total: past.reduce((s, r) => s + r.amount, 0),
  };
}

function scored(list, T, weights) {
  const rows = [];
  for (const c of list) { const f = features(c.i, T); if (f) rows.push({ c, f }); }
  const cap = {};
  for (const [k] of FEATURES) cap[k] = d3.quantile(rows.map((r) => r.f[k]).filter((v) => v > 0).sort(d3.ascending), 0.95) || 1;
  for (const r of rows) {
    r.parts = FEATURES.map(([k]) => weights[k] * Math.min(1, r.f[k] / cap[k]));
    r.score = d3.sum(r.parts) / Math.max(1e-9, d3.sum(FEATURES, ([k]) => weights[k]));
  }
  return rows.sort((a, b) => b.score - a.score || a.c.name.localeCompare(b.c.name));
}

// share of companies ranked higher among (raised, did not) pairs; 0.5 is a coin toss
function auc(rows, value, hit) {
  const sorted = [...rows].sort((a, b) => value(a) - value(b));
  let rankSum = 0; let pos = 0; let i = 0;
  while (i < sorted.length) {
    let j = i; while (j < sorted.length && value(sorted[j]) === value(sorted[i])) j += 1;
    const rank = (i + j + 1) / 2;
    for (let k = i; k < j; k += 1) if (hit(sorted[k])) { rankSum += rank; pos += 1; }
    i = j;
  }
  const neg = sorted.length - pos;
  return pos && neg ? (rankSum - (pos * (pos + 1)) / 2) / (pos * neg) : null;
}

export function backtest(list, weights) {
  return CUTOFFS.map((cut) => {
    const T = month(cut);
    const rows = scored(list, T, weights);
    const hit = (r) => eventIndex()[r.c.i].raises.some((x) => x.m > T && x.m <= T + WINDOW);
    const top = (value) => { const s = [...rows].sort((a, b) => value(b) - value(a) || a.c.name.localeCompare(b.c.name)).slice(0, 100); return s.filter(hit).length / Math.max(1, s.length); };
    const methods = { score: (r) => r.score, recent: (r) => r.f.last ?? -1, total: (r) => r.f.total };
    return { cut, n: rows.length, base: rows.filter(hit).length / Math.max(1, rows.length),
      results: Object.fromEntries(Object.entries(methods).map(([k, v]) => [k, { top: top(v), auc: auc(rows, v, hit) }])) };
  });
}

export function momentumView(root) {
  const weights = Object.fromEntries(FEATURES.map(([k, , w]) => [k, w]));
  const page = el('div', { class: 'page' });
  root.append(page);
  let filters;
  const pct = (v) => (v == null ? 'n/a' : `${Math.round(v * 100)}%`);
  const paint = () => {
    const list = filtered(filters);
    const now = month(D.meta.as_of);
    const rows = scored(list, now, weights).filter((r) => r.score > 0).slice(0, 40);
    const test = list.length >= 200 ? backtest(list, weights) : null;
    const beats = test ? test.filter((t) => t.results.score.top > Math.max(t.results.recent.top, t.results.total.top)).length : 0;
    const aucBeats = test ? test.filter((t) => t.results.score.auc > t.results.recent.auc + 0.01).length : 0;
    const overall = !test ? '' : aucBeats === test.length ? ' It also ranks the whole list better than sorting by last raise.'
      : aucBeats ? ` Across the whole list it beats sorting by last raise at only ${aucBeats} of ${test.length} dates.` : ' Across the whole list (AUC) it is no better than simply sorting by last raise.';
    const sectors = D.industries.map((x, i) => {
      if (x.key === 'other') return null;
      const ids = new Set(list.filter((c) => c.inds[0] === i).map((c) => c.i));
      const n = (from, to) => D.rounds.filter((r) => ids.has(r.c) && r.kind === 'equity' && r.date && month(r.date) > from && month(r.date) <= to).length;
      return { label: x.label, now: n(now - 24, now), before: n(now - 48, now - 24) };
    }).filter((s) => s && s.before >= 20).map((s) => ({ ...s, change: s.now / s.before - 1 })).sort((a, b) => b.change - a.change);
    const all = { now: d3.sum(sectors, (s) => s.now), before: d3.sum(sectors, (s) => s.before) };
    const table = (head, body) => el('div', { class: 'tbl-wrap' }, el('table', { class: 'tbl' }, el('thead', {}, el('tr', {}, head.map((h, i) => el('th', { class: i ? 'num' : '' }, h)))), el('tbody', {}, body.map((r) => el('tr', {}, r.map((v, i) => el('td', { class: i ? 'num' : '' }, v)))))));
    page.replaceChildren(
      el('div', { class: 'page-head' }, el('div', {}, el('h1', {}, 'Momentum'), el('p', { class: 'lede' }, 'Which tracked companies have had the most recent activity in public records. It is a description of the record, not a forecast or investment advice.'))),
      el('div', { class: 'note-box' }, el('b', {}, !test ? 'Too few companies under these filters to test the score.' : beats === test.length ? 'Among its top 100, this score beat both simple baselines at every test date.' : beats ? `Among its top 100, this score beat both simple baselines at ${beats} of ${test.length} test dates.` : 'With these weights the score did not beat the simple baselines among its top 100.'),
        overall,
        ' The companies tested are those tracked today, so firms that vanished early are under-represented and every method looks better than it would have at the time.'),
      el('div', { class: 'weights', role: 'group', 'aria-label': 'Score weights' }, FEATURES.map(([k, label]) => {
        const input = el('input', { type: 'range', min: 0, max: 5, step: 1, value: weights[k], 'aria-label': label });
        input.addEventListener('change', () => { weights[k] = Number(input.value); paint(); page.querySelector(`input[aria-label="${label}"]`)?.focus(); });
        return el('label', {}, el('span', {}, label), input, el('b', {}, weights[k]));
      })),
      test ? el('div', {}, el('h2', { class: 'sec' }, 'Backtest: did the top 100 raise again within 24 months?'),
        table(['Scored as of', 'Companies', 'Any company', 'This score', 'Latest raise first', 'Most raised first', 'AUC: score', 'AUC: latest', 'AUC: most raised'],
          test.map((t) => [t.cut, num(t.n), pct(t.base), pct(t.results.score.top), pct(t.results.recent.top), pct(t.results.total.top), t.results.score.auc?.toFixed(2), t.results.recent.auc?.toFixed(2), t.results.total.auc?.toFixed(2)])),
        el('p', { class: 'muted' }, 'Columns under the three methods are the share of each method’s top 100 that had another equity raise. “Any company” is the share across everyone. AUC of 0.50 is a coin toss.')) : null,
      el('h2', { class: 'sec' }, 'Highest scores now'),
      table(['Company', 'Score', 'Raises, 24 months', 'Raised, 24 months', 'Investors named', 'Awards'], rows.map((r) => [el('a', { class: 'name', href: `#/startups/${r.c.id}` }, r.c.name), r.score.toFixed(2), num(r.f.count), r.f.amount ? money(10 ** r.f.amount - 1) : '', num(r.f.backers), num(r.f.grants)])),
      el('h2', { class: 'sec' }, 'Sectors: raises in the last 24 months against the 24 before'),
      el('p', { class: 'muted' }, `Recent filings and announcements are still arriving, so compare each sector with the total (${pct(all.now / Math.max(1, all.before) - 1)}), not with zero. Sectors with fewer than 20 raises before are left out.`),
      table(['Sector', 'Last 24 months', '24 before', 'Change'], sectors.map((s) => [s.label, num(s.now), num(s.before), `${s.change > 0 ? '+' : ''}${Math.round(s.change * 100)}%`])),
    );
  };
  return { update(f) { filters = f; paint(); } };
}
