// The tested findings: their data, their sentences with live numbers, and the lists behind those numbers.
import { SKY } from './sky.js';
import { records, shut, usd } from './records.js';

export const esc = s => String(s ?? '').replace(/[&<>"']/g, m => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[m])), num = n => Math.round(n).toLocaleString('en-US');
export const longDay = (s, w = true) => new Date(s + 'T12:00:00Z').toLocaleDateString('en-US', { ...(w ? { weekday: 'long' } : {}), year: 'numeric', month: 'long', day: 'numeric', timeZone: 'UTC' });
let INS, RECS, REJ, C0;
// `about`: the startups the headline speaks of: those in its count where it says "N of M", else each one it lists. The rest belong in the lists.
const about = x => { const all = new Set(x.records.companies), rows = ['a', 'b'].flatMap(k => x.sides?.[k]?.rows || []), hit = rows.filter(r => r[3] === 1), said = [...new Set((hit.length ? hit : rows).map(r => r[1]))].filter(c => all.has(c)); return said.length ? said : [...all]; };
export const loadInsights = () => INS ||= fetch('data/insights.json').then(r => r.json()).then(d => { d.insights.forEach(x => { x.about = about(x); }); C0 = d; return d; });
export const loadRecords = () => RECS ||= fetch('data/insights_records.json').then(r => r.json());
export const loadRejected = () => REJ ||= fetch('data/rejected.json').then(r => r.json()).catch(() => ({ rows: [] }));

export function live(text, x) {
  let html = esc(text).replace(/(January|February|March|April|May|June|July|August|September|October|November|December) (\d+), (\d{4})/g, '$1\u00a0$2, $3'); const used = new Set(), wrap = (t, side) => { if (!t || used.has(side)) return; const re = new RegExp(`(^|[^\\d,.$])(${t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')})(?![\\d%]|,\\d)`); if (re.test(html)) { used.add(side); html = html.replace(re, (m, a, b) => `<span class="nw">${a}<button class="num ${kindOf(x, side)}" data-side="${side}">${b}</button></span>`); } };
  const { a, b } = x.sides, N = x.numbers; if (N.x_a != null) { wrap(`${num(N.x_a)} of ${num(a.n)}`, 'a'); if (b) wrap(`${num(N.x_b)} of ${num(b.n)}`, 'b'); } else { if (a.n > 1) { wrap(num(a.n), 'a'); if (+x.filled?.n === N.n_pairs) wrap(x.filled.n, 'a'); else if (x.ranking && x.record_type === 'pairs' && x.filled?.n !== num(a.n)) wrap(x.filled?.n, 'top'); } if (b && b.n > 1) wrap(num(b.n), 'b'); }
  return html;
}
const kindOf = (x, side) => side === 'top' ? 'b' : !(x.record_type === 'funds' && side === 'a') && x.test !== 'count_ratio' && x.record_type !== 'investors' && x.record_type !== 'pairs' ? 'g' : 'b';
const GATE = { size: 'Large enough to matter', evidence: 'Enough records', noise: 'Unlikely to be noise', collecting: 'Not made by how it was collected', one_company: 'Not one company', time: 'Both periods counted at the same age', corrections: 'Survives corrections under way' };
const STATUS = { pass: 'Passed', not_applicable: 'Does not apply', disclosed: 'Limit stated in the sentence', fail: 'Failed' };
const STOPPED = [['size', 'Difference too small'], ['evidence', 'Too few records'], ['nothing_to_report', 'No record matched'], ['noise', 'Could be noise'], ['collecting', 'Could be made by the collecting'], ['one_company', 'Rested on one company'], ['time', 'Periods not alike'], ['corrections', 'Could flip with corrections']];
const pv = p => p < .001 ? p.toExponential(1).replace('e-', ' × 10⁻').replace(/⁻(\d+)/, (m, d) => '⁻' + [...d].map(c => '⁰¹²³⁴⁵⁶⁷⁸⁹'[c]).join('')) : p.toFixed(p < .01 ? 4 : 3);
function interval(x) {
  const e = x.effect; if (!e || e.low == null) return ''; const pts = e.unit === 'percentage_points', neg = e.value < 0, lo = pts ? Math.min(0, e.low) : Math.min(1, e.low), hi = pts ? Math.max(0, e.high) : Math.max(1, e.high), pad = (hi - lo) * .08, X = v => 100 * (v - lo + pad) / (hi - lo + 2 * pad), f = v => pts ? `${Math.abs(v).toFixed(0)}` : `${v.toFixed(2)}×`, zero = pts ? 0 : 1;
  const lowS = neg ? f(e.high) : f(e.low), highS = neg ? f(e.low) : f(e.high);
  return `<div class="ci" role="img" aria-label="The difference is ${f(e.value)}${pts ? ' points' : ''}, with an interval from ${lowS} to ${highS}"><i class="zero" style="left:${X(zero)}%"></i><i class="span" style="left:${X(e.low)}%;width:${X(e.high) - X(e.low)}%"></i><i class="dot" style="left:${X(e.value)}%"></i><span style="${X(zero) > 60 ? `right:${100 - X(zero)}%` : `left:${X(zero)}%`}">no difference</span></div>
  <p>The difference is <b>${pts ? `${f(e.value)} points` : f(e.value)}</b>. Allowing for all ${num(C0.counts.comparisons_tried)} comparisons tried, the interval is ${lowS} to ${highS}${pts ? ' points' : ''}, which leaves out “no difference”.${e.p != null ? ` On its own the chance of a difference this large with nothing behind it is p = ${pv(e.p)}${e.p_adjusted != null ? `; after allowing for the ${num(C0.counts.comparisons_tried)} tried it is ${pv(e.p_adjusted)}` : ''}.` : ''}</p>`;
}
const period = x => { const w = x.window; return w.recent ? `${longDay(w.recent[0], false)} to ${longDay(w.recent[1], false)}` : `through ${longDay(w.through || SKY.asOf, false)}`; };
const whoIs = id => { for (const x of C0?.insights || []) for (const r of x.ranking || []) { const i = r.investors?.indexOf(id); if (i >= 0 && r.names?.[i]) return r.names[i]; } return id.replace(/-/g, ' ').replace(/\b\w/g, c => c.toUpperCase()); };
const alsoName = k => cap(k.replace(/:(.*)$/, (m, id) => ' ' + whoIs(id)).replace(/_/g, ' '));
export function evidence(x) {
  const seen = x.seen, also = Object.entries(x.sides.also || {}).filter(([, s]) => s.rows?.length);
  return `<section><h2>${x.kind === 'comparison' ? 'How sure' : 'What kind of statement'}</h2>${x.kind === 'comparison' ? interval(x) : '<p>A single fact. It lists records that exist; it was not tested as a comparison and does not claim to be more than the list.</p>'}
    <dl><dt>Records</dt><dd>${['a', 'b'].filter(k => x.sides[k]).map(k => `<button class="plain" data-side="${k}">${sideName(x, k)}</button>`).concat(also.map(([k, s]) => `<button class="plain" data-side="also:${esc(k)}">${esc(alsoName(k))}: ${num(s.n ?? s.rows.length)}</button>`)).join('<br>')}</dd><dt>Period</dt><dd>${period(x)}</dd><dt>Sources</dt><dd>${x.sources.map(esc).join(', ')}</dd><dt>What it could see</dt><dd>${seen?.share != null ? `${Math.round(seen.share * 100)}%: ${num(seen.numerator)} of ${num(seen.denominator)} ${esc(seen.what)}` : esc(cap(seen?.what))}</dd></dl></section>
    <section><h2>What else could explain it</h2><ul>${x.alternatives.map(k => `<li>${esc(C0.alternatives[k])}</li>`).join('')}</ul></section>
    <section><h2>The seven tests</h2><ol class="gates">${C0.gates.map(k => [k, x.tests[k]]).filter(t => t[1]).map(([k, t]) => `<li><span>${GATE[k] || esc(k)}</span><em class="${t.status}">${STATUS[t.status] || esc(t.status)}</em><p>${esc(t.detail)}</p></li>`).join('')}</ol></section>
    <p class="fine">Nothing here gives a cause, a forecast or advice. Method version ${esc(x.method_version)}.</p>`;
}
const sideName = (x, k) => { const s = x.sides[k]; return x.record_type === 'investors' ? `${num(s.n)} investor and startup pairings` : x.record_type === 'pairs' ? `${num(s.n)} pair and startup records` : x.test ? `${esc(cap(s.label))}: ${num(s.n)}` : `${num(s.n)} ${esc(s.label)}`; };
const cap = s => s ? s[0].toUpperCase() + s.slice(1) : '';

// ---- the lists
// The third value of a row is money, except in these two lists, where it is the days from one raise to the next.
const inDays = (x, k) => x.id.startsWith('again.') || k === 'also:gaps_measured';
const rowItem = (R, flagged, x, k) => r => {
  const s = R.funds[r[0]] ? null : SKY.byId.get(r[1]) || SKY.byId.get(r[0]), rd = R.rounds[r[0]], fd = R.funds[r[0]], iv = R.investors[r[0]], pr = r[0].includes('|') && r[0].split('|').map(i => R.investors[i] || i).join(' and '), group = flagged ? (r[3] === 1 ? 'In the count' : 'In the total only') : undefined;
  if (fd) { const a = r[2] ?? fd[3]; return { group, name: fd[0], meta: [fd[1], fd[2] && `first filed ${fd[2]}`].filter(Boolean).join(', '), amount: a == null ? 'not stated' : a === 0 ? '$0 sold when it filed' : `${usd(a)} sold`, n: a, url: fd[4] }; }
  if (pr || iv) return { group, name: pr || iv, href: iv ? `#/investor/${r[0]}` : '', meta: `in ${s?.name || R.companies[r[1]] || r[1]}` };
  if (rd) { const days = inDays(x, k), a = days ? rd[2] : r[2] ?? rd[2]; return { group, name: s?.name || R.companies[rd[0]], href: `#/startup/${rd[0]}`, meta: days && r[2] != null ? `${rd[1]}, next raise ${num(r[2])} days later` : rd[1], amount: a ? usd(a) : 'not stated', n: a, url: rd[3], rk: `${rd[0]}|${rd[1]}` }; }
  return { group, name: s?.name || R.companies[r[1]] || r[1], href: `#/startup/${r[1]}`, meta: [s?.city, SKY.industries[s?.inds[0]]?.label].filter(Boolean).join(', '), amount: r[2] ? usd(r[2]) + (x.id.startsWith('awards') ? ' in awards' : '') : '', n: r[2] ?? null };
};
async function openSide(x, k, key) {
  const R = await loadRecords(); const alsoK = k.startsWith('also:') && k.slice(5), top = k === 'top' && x.ranking?.[0].investors.join('|');
  const side = alsoK ? { ...x.sides.also[alsoK], label: alsoName(alsoK) } : top ? { label: x.ranking[0].names.join(' and '), rows: x.sides.a.rows.filter(r => r[0] === top) } : x.sides[k]; if (!side?.rows) return shut();
  const flagged = side.rows.some(r => r[3] === 1), dated = r => (R.rounds[r[0]]?.[1]) || R.funds[r[0]]?.[2] || '', sort = [...side.rows].sort((a, b) => (b[3] || 0) - (a[3] || 0) || (b[2] || 0) - (a[2] || 0) || dated(b).localeCompare(dated(a)));
  const items = sort.map(rowItem(R, flagged, x, k)), on = side.rows.filter(r => r[3] === 1).length, zero = items.some(i => i.n === 0 && R.funds[sort[items.indexOf(i)][0]]);
  records(cap(side.label), x.finding, items, { key, groups: flagged ? [['In the count', ''], ['In the total only', '']] : null,
    note: [flagged ? `${num(on)} of these ${num(side.rows.length)} are in the count the sentence gives; they come first. The other ${num(side.rows.length - on)} are in the total only.` : '', flagged || items.some(i => i.n) ? 'Largest first.' : '', zero ? '$0 means the filing reported nothing sold yet on the day it was made, not that nothing was raised.' : ''].filter(Boolean).join(' ') });
}
export async function openList(x, key) {
  if (key.startsWith('rej')) { const J = await loadRejected(), g = key.split(':')[1], rows = J.rows.filter(r => !g || r[7] === g), name = Object.fromEntries(STOPPED);
    return records(g ? `Stopped: ${name[g].toLowerCase()}` : 'Every question that did not hold', 'Each is named as the engine names it: what was measured, where, and over how many months. The test that stopped it comes with its figures.', rows.map(r => ({ group: name[r[7]] || r[7], name: r[0], meta: [r[1].replace(/_/g, ' '), r[3] && `${r[2]} ${r[3]}`, r[4] && `${r[4]} months`, r[5] != null ? `${num(r[5])}${r[6] != null ? ` against ${num(r[6])}` : ''} records` : ''].filter(Boolean).join(', ') + '. ' + r[8] })), { key, groups: g ? null : STOPPED.map(([, l]) => [l, '']), csv: [J.cols, ...rows] }); }
  if (x && (x.sides[key] || key === 'top' || key.startsWith('also:'))) return openSide(x, key, key); shut();
}
