// Tonight: one dated page. A finding in large type over the empty west, its stars lit in the sky, and the next page.
// "Count them" takes the same stars out of the chart and stands them in ranks (js/figures.js), with the evidence.
// A star opens in place, beside the claim. Every count, list and star has its own address.
import { load as starred } from '../star.js';
import { SKY, choose, layout, loadSky, LO } from '../sky.js';
import { stage, fullCam, py, starTip, tip } from '../stage.js';
import { counted, fundMarks, inSky, usd } from '../figures.js';
import { bare, openRec, recKey, records, shut } from '../records.js';
import { cite, citeBtn } from '../cite.js';

const esc = s => String(s ?? '').replace(/[&<>"']/g, m => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[m])), num = n => Math.round(n).toLocaleString('en-US');
export const longDay = (s, w = true) => new Date(s + 'T12:00:00Z').toLocaleDateString('en-US', { ...(w ? { weekday: 'long' } : {}), year: 'numeric', month: 'long', day: 'numeric', timeZone: 'UTC' });
let INS, RECS, REJ, root, at = 0, open = false, plates = [], fig = null, shown = '', gone = '', star = null, was = '', pushedStar = false, CARD = null, zoomed = false;
// `about`: the startups the sentence itself counts. The records also hold those it left out, which belong in the lists, not behind "Explore these".
const about = x => { const all = new Set(x.records.companies), said = [...new Set(['a', 'b'].flatMap(k => (x.sides?.[k]?.rows || []).map(r => r[1])))].filter(c => all.has(c)); return said.length ? said : [...all]; };
export const loadInsights = () => INS ||= fetch('data/insights.json').then(r => r.json()).then(d => { d.insights.forEach(x => { x.about = about(x); }); return d; });
export const loadRecords = () => RECS ||= fetch('data/insights_records.json').then(r => r.json());
const loadRejected = () => REJ ||= fetch('data/rejected.json').then(r => r.json()).catch(() => ({ rows: [] }));
const core = () => import('../app.js').then(m => m.core());

// Words a reader may not know. The engine's own `terms` come first; this is the fallback for the one the site leans on most.
const GLOSS = { tracked: 'found in public sources: SEC filings, news, award records and investors’ own pages. A startup that none of them shows is not here.', 'Form D': 'the notice a company files with the SEC after it sells shares privately. It states the sum sold and never names the investors.' };
function terms(x) {
  const t = x.terms, list = !t ? [] : Array.isArray(t) ? t.map(e => Array.isArray(e) ? e : [e.term ?? e.word ?? e.name, e.text ?? e.means ?? e.meaning ?? e.definition ?? e.explanation]) : Object.entries(t);
  const said = `${x.headline || ''} ${x.finding}`; for (const [k, v] of Object.entries(GLOSS)) if (said.includes(k) && !list.some(e => String(e[0]).toLowerCase() === k.toLowerCase())) list.push([k, v]);
  // Form D is explained in the open, since it is no everyday word; the others open on demand, so the claim and its buttons keep the room.
  const line = ([k, v]) => `<p class="term"><b>${esc(k[0].toUpperCase() + k.slice(1))}</b>: ${esc(String(v).replace(/^[A-Z](?=[a-z])/, m => m.toLowerCase()))}</p>`, all = list.filter(e => e[0] && e[1]), open = all.filter(e => e[0] === 'Form D'), rest = all.filter(e => e[0] !== 'Form D');
  const names = rest.map(e => `“${esc(e[0])}”`), said2 = names.length > 1 ? names.slice(0, -1).join(', ') + ' and ' + names.at(-1) : names[0];
  return open.map(line).join('') + (rest.length ? `<details class="words"><summary>What ${said2} mean${rest.length > 1 ? '' : 's'} here</summary>${rest.map(line).join('')}</details>` : '');
}
const split = s => { const m = s.match(/^(.+?[.!?])\s+(?=[A-Z0-9])(.*)$/s); return m && m[1].length > 40 ? [m[1], m[2]] : [s, '']; };
// The counts inside the sentence open their records. The words are never changed.
function live(text, x) {
  let html = esc(text).replace(/(January|February|March|April|May|June|July|August|September|October|November|December) (\d+), (\d{4})/g, '$1\u00a0$2, $3'); const used = new Set(), wrap = (t, side) => { if (!t || used.has(side)) return; const re = new RegExp(`(^|[^\\d,.$])(${t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')})(?![\\d%]|,\\d)`); if (re.test(html)) { used.add(side); html = html.replace(re, (m, a, b) => `<span class="nw">${a}<button class="num ${kindOf(x, side)}" data-side="${side}">${b}</button></span>`); } };
  const { a, b } = x.sides, N = x.numbers; if (N.x_a != null) { wrap(`${num(N.x_a)} of ${num(a.n)}`, 'a'); if (b) wrap(`${num(N.x_b)} of ${num(b.n)}`, 'b'); } else { if (a.n > 1) { wrap(num(a.n), 'a'); if (+x.filled?.n === N.n_pairs) wrap(x.filled.n, 'a'); else if (x.ranking && x.record_type === 'pairs') wrap(x.filled?.n, 'top'); } if (b && b.n > 1) wrap(num(b.n), 'b'); }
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
  <p>The difference is <b>${pts ? `${f(e.value)} points` : f(e.value)}</b>. Allowing for all ${num(INS.c.comparisons_tried)} comparisons tried, the interval is ${lowS} to ${highS}${pts ? ' points' : ''}, which leaves out “no difference”.${e.p != null ? ` On its own the chance of a difference this large with nothing behind it is p = ${pv(e.p)}${e.p_adjusted != null ? `; after allowing for the ${num(INS.c.comparisons_tried)} tried it is ${pv(e.p_adjusted)}` : ''}.` : ''}</p>`;
}
const period = x => { const w = x.window; return w.recent ? `${longDay(w.recent[0], false)} to ${longDay(w.recent[1], false)}` : `through ${longDay(w.through || SKY.asOf, false)}`; };
const whoIs = id => { for (const x of INS?.insights || []) for (const r of x.ranking || []) { const i = r.investors?.indexOf(id); if (i >= 0 && r.names?.[i]) return r.names[i]; } return id.replace(/-/g, ' ').replace(/\b\w/g, c => c.toUpperCase()); };
const alsoName = k => cap(k.replace(/:(.*)$/, (m, id) => ' ' + whoIs(id)).replace(/_/g, ' '));
function evidence(x) {
  const seen = x.seen, also = Object.entries(x.sides.also || {}).filter(([, s]) => s.rows?.length);
  return `<section><h2>${x.kind === 'comparison' ? 'How sure' : 'What kind of statement'}</h2>${x.kind === 'comparison' ? interval(x) : '<p>A single fact. It lists records that exist; it was not tested as a comparison and does not claim to be more than the list.</p>'}
    <dl><dt>Records</dt><dd>${['a', 'b'].filter(k => x.sides[k]).map(k => `<button class="plain" data-side="${k}">${sideName(x, k)}</button>`).concat(also.map(([k, s]) => `<button class="plain" data-side="also:${esc(k)}">${esc(alsoName(k))}: ${num(s.n ?? s.rows.length)}</button>`)).join('<br>')}</dd><dt>Period</dt><dd>${period(x)}</dd><dt>Sources</dt><dd>${x.sources.map(esc).join(', ')}</dd><dt>What it could see</dt><dd>${seen?.share != null ? `${Math.round(seen.share * 100)}%: ${num(seen.numerator)} of ${num(seen.denominator)} ${esc(seen.what)}` : esc(cap(seen?.what))}</dd></dl></section>
    <section><h2>What else could explain it</h2><ul>${x.alternatives.map(k => `<li>${esc(INS.alternatives[k])}</li>`).join('')}</ul></section>
    <section><h2>The seven tests, with their figures</h2><ol class="gates">${INS.gates.map(k => [k, x.tests[k]]).filter(t => t[1]).map(([k, t]) => `<li><span>${GATE[k] || esc(k)}</span><em class="${t.status}">${STATUS[t.status] || esc(t.status)}</em><p>${esc(t.detail)}</p></li>`).join('')}</ol></section>
    <p class="fine">Nothing here gives a cause, a forecast or advice. Method version ${esc(x.method_version)}.</p>
    <section><h2>How this finding was chosen</h2><p>${esc(how())}</p><p><button class="plain" data-side="rej">The ${num(INS.c.rejected)} questions that did not hold, with the test that stopped each</button></p></section>`;
}
const sideName = (x, k) => { const s = x.sides[k]; return x.record_type === 'investors' ? `${num(s.n)} investor and startup pairings` : x.record_type === 'pairs' ? `${num(s.n)} pair and startup records` : x.test ? `${esc(cap(s.label))}: ${num(s.n)}` : `${num(s.n)} ${esc(s.label)}`; };
const cap = s => s ? s[0].toUpperCase() + s.slice(1) : '';
const how = () => { const t = INS.thresholds, c = INS.c; return `The same fixed list of questions is put to the records at every build: ${num(c.tried)} this time. A comparison is kept only when it passes seven tests in order. The difference must be at least ${t.ratio} times or ${t.points} points. Each side needs at least ${t.min_records_each_side} records. It must be unlikely to be chance after allowing for all ${num(c.comparisons_tried)} comparisons tried (a false discovery rate of ${t.false_discovery_rate}). It must not be made by how the records were collected, must not rest on one company, must count both periods at the same age, and must survive the corrections under way. A single fact is a list of records; it is labelled as one and is not tested. Nothing is chosen by hand. Method version ${INS.method_version}.`; };

// ---- records ---------------------------------------------------------------------------------------------------
const rowItem = (R, flagged) => r => {
  const s = R.funds[r[0]] ? null : SKY.byId.get(r[1]) || SKY.byId.get(r[0]), rd = R.rounds[r[0]], fd = R.funds[r[0]], iv = R.investors[r[0]], pr = r[0].includes('|') && r[0].split('|').map(i => R.investors[i] || i).join(' and '), group = flagged ? (r[3] === 1 ? 'In the count' : 'In the total only') : undefined;
  if (fd) { const a = r[2] ?? fd[3]; return { group, name: fd[0], meta: [fd[1], fd[2] && `first filed ${fd[2]}`].filter(Boolean).join(', '), amount: a == null ? 'not stated' : a === 0 ? '$0 sold when it filed' : `${usd(a)} sold`, n: a, url: fd[4] }; }
  if (pr || iv) return { group, name: pr || iv, href: iv ? `#/investor/${r[0]}` : '', meta: `in ${s?.name || R.companies[r[1]] || r[1]}` };
  if (rd) { const a = r[2] ?? rd[2]; return { group, name: s?.name || R.companies[rd[0]], href: `#/tonight/${shown || plates[at]?.id}?at=${rd[0]}`, meta: rd[1], amount: a ? usd(a) : 'not stated', n: a, url: rd[3], rk: `${rd[0]}|${rd[1]}` }; }
  return { group, name: s?.name || R.companies[r[1]] || r[1], href: `#/startup/${r[1]}`, meta: [s?.city, SKY.industries[s?.inds[0]]?.label].filter(Boolean).join(', '), amount: r[2] ? usd(r[2]) + ((shownX() || {}).id?.startsWith('awards') ? ' in awards' : '') : '', n: r[2] ?? null };
};
const shownX = () => plates[at];
async function openSide(x, k, key) {
  const R = await loadRecords(); if (!root) return; const alsoK = k.startsWith('also:') && k.slice(5), top = k === 'top' && x.ranking?.[0].investors.join('|');
  const side = alsoK ? { ...x.sides.also[alsoK], label: alsoName(alsoK) } : top ? { label: x.ranking[0].names.join(' and '), rows: x.sides.a.rows.filter(r => r[0] === top) } : x.sides[k]; if (!side?.rows) return shut();
  const flagged = side.rows.some(r => r[3] === 1), dated = r => (R.rounds[r[0]]?.[1]) || R.funds[r[0]]?.[2] || '', sort = [...side.rows].sort((a, b) => (b[3] || 0) - (a[3] || 0) || (b[2] || 0) - (a[2] || 0) || dated(b).localeCompare(dated(a)));
  const items = sort.map(rowItem(R, flagged)), on = side.rows.filter(r => r[3] === 1).length, zero = items.some(i => i.n === 0 && R.funds[sort[items.indexOf(i)][0]]);
  records(cap(side.label), x.finding, items, { key, groups: flagged ? [['In the count', ''], ['In the total only', '']] : null,
    note: [flagged ? `${num(on)} of these ${num(side.rows.length)} are in the count the sentence gives; they come first. The other ${num(side.rows.length - on)} are in the total only.` : '', flagged || items.some(i => i.n) ? 'Largest first.' : '', zero ? '$0 means the filing reported nothing sold yet on the day it was made, not that nothing was raised.' : ''].filter(Boolean).join(' ') });
}
async function openOther(key) {
  if (key === 'newest') { const C = await core(), D = C.D, rs = D.rounds.filter(r => r.date && r.date <= D.meta.as_of && r.co.label < 2 && r.kind !== 'grant').sort((a, b) => b.date.localeCompare(a.date) || (b.amount || 0) - (a.amount || 0)).slice(0, 80); if (!root) return;
    return records('Newest rounds', `The ${rs.length} most recent dated rounds of tracked Texas startups, newest first. A Form D filing can arrive weeks after the sale, so the last weeks are thin.`, rs.map(r => ({ name: r.co.name, href: `#/tonight/${plates[at]?.id || 'all'}?at=${r.co.id}`, meta: [C.day(r.date), r.co.city, r.stage !== 'unstated' && C.stageName(r.stage), r.kind === 'undisclosed' ? 'kind not stated' : r.kind === 'equity' ? '' : r.kind].filter(Boolean).join(', '), amount: r.amount ? C.usd(r.amount) : 'not stated', n: r.amount ?? null, url: r.url, rk: `${r.co.id}|${r.date}` })), { key }); }
  if (key.startsWith('rej')) { const J = await loadRejected(), g = key.split(':')[1], rows = J.rows.filter(r => !g || r[7] === g), name = Object.fromEntries(STOPPED); if (!root) return;
    return records(g ? `Stopped: ${name[g].toLowerCase()}` : 'Every question that did not hold', 'Each is named as the engine names it: what was measured, where, and over how many months. The test that stopped it comes with its figures.', rows.map(r => ({ group: name[r[7]] || r[7], name: r[0], meta: [r[1].replace(/_/g, ' '), r[3] && `${r[2]} ${r[3]}`, r[4] && `${r[4]} months`, r[5] != null ? `${num(r[5])}${r[6] != null ? ` against ${num(r[6])}` : ''} records` : ''].filter(Boolean).join(', ') + '. ' + r[8] })), { key, groups: g ? null : STOPPED.map(([, l]) => [l, '']), csv: [J.cols, ...rows] }); }
  if (key.startsWith('fund:') || key.startsWith('pair:')) { const R = await loadRecords(), x = plates[at], id = key.slice(5), rows = x?.sides.a.rows.filter(r => r[0] === id) || []; if (!root || !rows.length) return shut(); const items = rows.map(rowItem(R, false)); return records(items[0].name, key.startsWith('fund') ? 'One mark in the count. The link goes to its filing.' : 'The startups where the two are named together.', items, { key }); }
  if (key.startsWith('card-') && star && CARD) { const C = await core(), got = CARD.cardRecords(C.D.byId.get(star), key.slice(5)); if (got && root) return records(got[0], got[1], got[2], { key }); }
  const x = plates[at]; if (x && (x.sides[key] || key === 'top' || key.startsWith('also:'))) return openSide(x, key, key); shut();
}

// ---- the page --------------------------------------------------------------------------------------------------
const link = (i, o) => `#/tonight/${i >= plates.length ? 'all' : plates[i].id}${o ? '?count=1' : ''}`;
const here = (ch = {}) => { const s = { count: open, at: star, ...ch }, p = new URLSearchParams(); if (s.count) p.set('count', '1'); if (s.at) p.set('at', s.at); const t = p.toString(); return `#/tonight/${at >= plates.length ? 'all' : plates[at].id}${t ? '?' + t : ''}`; };
const canCount = x => !!x.sides.b || x.sides.a.n >= 2;
const sample = x => { const s = x.sample || {}; return s.a == null ? '' : s.b != null ? `${num(s.a)} against ${num(s.b)} records` : `${num(s.a)} ${s.a === 1 ? 'record' : 'records'}`; };
const kindLine = x => `<p class="kind">${x.label ? `<b>${esc(x.label)}</b>, not tested as a comparison` : `<b>Tested comparison</b>, one of ${num(INS.c.comparisons_shipped)} that held out of ${num(INS.c.comparisons_tried)}`}<span>${sample(x)}</span></p>`;
const listOf = xs => `<ol>${xs.map(y => `<li><a href="#/tonight/${y.id}">${esc(y.headline || split(y.finding)[0])}</a><span>${y.label ? esc(y.label) : 'Tested comparison'}, ${sample(y)}</span></li>`).join('')}</ol>`;
function page() {
  const x = plates[at], art = root.querySelector('.page'), pager = root.querySelector('.pager'), n = plates.length, date = `<p class="dateline">${longDay(SKY.asOf)}<button class="plain" data-newest>Newest rounds</button>${starred().length ? ' <a class="plain seelist" href="#/watch">Your watchlist</a>' : ''}</p>`;
  root.dataset.open = open; root.classList.toggle('last', !x); root.querySelector('.tried').hidden = !!x || !!gone;
  if (gone) {
    art.innerHTML = `${date}<div class="say"><h1 class="s2" tabindex="-1">That finding is no longer among the findings.</h1><p class="rest">The address asks for <code>${esc(gone)}</code>. Findings are worked out again at every build, and one that no longer passes its tests is taken down, so a link kept from an earlier day can point at a claim that is not made any more. Nothing is shown in its place. These hold today:</p></div><div class="also">${listOf(INS.insights.slice(0, 3))}</div><div class="acts"><a class="btn primary" href="#/tonight">Tonight’s first finding</a><a class="btn" href="#/tonight/all">All ${INS.insights.length} findings and what was tried</a></div>`;
  } else if (x) {
    const [first, rest] = x.headline ? [x.headline, ''] : split(x.finding), len = first.length, cos = x.about.length;
    art.innerHTML = `${date}${kindLine(x)}<div class="say"><h1 class="${x.headline ? (x.finding.length > 320 ? 's2' : 's1') : len > 230 ? 's4' : len > 170 ? 's3' : len > 120 ? 's2' : 's1'}" tabindex="-1">${live(first, x)}</h1>${x.headline ? `<p class="rest finding">${live(x.finding, x)}</p>` : rest ? `<p class="rest">${live(rest, x)}</p>` : ''}</div>
      <div class="acts"><a class="btn primary" href="${link(at, !open)}" data-count>${doit(x)}</a>${cos > 1 ? `<a class="btn" href="#/explore?finding=${encodeURIComponent(x.id)}">Explore these ${num(cos)} startups</a>` : ''}${citeBtn()}</div>${terms(x)}
      ${open ? `<div class="evidence">${evidence(x)}</div>` : ''}`;
  } else {
    const c = INS.c, rest = INS.insights.filter(y => !plates.includes(y));
    art.innerHTML = `${date}<div class="say"><h1 class="s2" tabindex="-1">${n ? `${num(c.tried)} questions were put to the records and ${num(c.shipped)} answers held.` : 'Nothing cleared the bar this week.'}</h1><p class="rest">${n ? '' : `${num(c.tried)} questions were put to the records. `}The other <button class="num b" data-side="rej">${num(c.rejected)}</button> were stopped by the first test they failed. Each is listed with the test that stopped it and its figures, so you can check.</p></div>
      <div class="how"><h2>How findings are chosen</h2><p>${esc(how())}</p></div>
      ${rest.length ? `<div class="also"><h2>Also held</h2>${listOf(rest)}</div>` : ''}<div class="acts"><a class="btn primary" href="#/explore">Ask your own question</a><button class="btn" data-side="rej">All ${num(c.rejected)} that did not hold</button></div>`;
    const by = c.rejected_by_first_failed_gate, rows = [['', 'Held', c.shipped], ...STOPPED.map(([k, l]) => [k, l, by[k] || 0]).filter(r => r[2])], max = Math.max(...rows.map(r => r[2]));
    root.querySelector('.tried').innerHTML = `<h2 class="sr">Every question tried, by what became of it</h2>${rows.map(([k, l, v]) => `<${k ? `button data-side="rej:${k}"` : 'div'} class="trow${k ? '' : ' held'}"><span>${l}</span><svg viewBox="0 0 ${max * 6 + 2} 16" preserveAspectRatio="none" style="width:${(max * 6 + 2)}px" aria-hidden="true"><path d="${Array.from({ length: v }, (_, i) => `M${i * 6 + 1} 1V15`).join('')}"/></svg><b>${num(v)}</b></${k ? 'button' : 'div'}>`).join('')}<p>One tick for one question. A row opens its list.</p>`;
  }
  const next = plates[at + 1];
  pager.innerHTML = `<a class="turn" href="${link(Math.max(0, at - 1), open && at > 0)}" aria-label="Previous finding" ${at === 0 || gone ? 'aria-disabled="true" tabindex="-1"' : ''}>${arrow(-1)}</a>
    <ol>${[...plates, null].map((y, i) => `<li${y ? '' : ' class="end"'}><a href="${link(i)}" ${i === at && !gone ? 'aria-current="page"' : ''} aria-label="${y ? `Finding ${i + 1} of ${n}: ${esc(y.question)}` : 'What was tried, after the findings'}"></a></li>`).join('')}</ol>${x && !gone ? `<a class="btn primary pcount" href="${link(at, !open)}">${doit(x)}</a>` : ''}
    <a class="turn" href="${link(at + 1, open && !!next)}" aria-label="Next page" ${at >= n || gone ? 'aria-disabled="true" tabindex="-1"' : ''}>${arrow(1)}</a>
    <p>${gone ? `<a href="${link(0)}">Tonight’s first finding</a>` : x ? `<span>${at + 1} of ${n}</span> ${at < n ? `<a href="${link(at + 1, open && !!next)}">${next ? esc(next.question) : 'What was tried, and what did not hold'}</a>` : ''}` : `<span>What was tried</span><a href="${link(0)}">Back to the first finding</a>`}</p>`;
}
const doit = x => open ? 'Back to the sky' : canCount(x) ? 'Count them' : 'Show the evidence';
const arrow = d => `<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path d="${d > 0 ? 'M9 5l7 7-7 7' : 'M15 5l-7 7 7 7'}" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
function citeParts(x) {
  const pc = v => `${(100 * v).toFixed(0)}%`, N = x.numbers, sides = ['a', 'b'].filter(k => x.sides[k]).map(k => { const s = x.sides[k], xa = N['x_' + k]; return `${s.label}: ${xa != null ? `${num(xa)} of ${num(s.n)}${s.value != null ? ` (${pc(s.value)})` : ''}` : num(s.n)}`; }), e = x.effect;
  return { sentence: x.finding, numbers: [...sides, e?.low != null ? `difference ${e.unit === 'percentage_points' ? `${Math.abs(e.value).toFixed(1)} points` : `${e.value.toFixed(2)} times`}, interval ${Math.min(Math.abs(e.low), Math.abs(e.high)).toFixed(1)} to ${Math.max(Math.abs(e.low), Math.abs(e.high)).toFixed(1)} after allowing for ${num(INS.c.comparisons_tried)} comparisons` : ''],
    counted: `${x.label ? 'A single fact: a list of records, not tested as a comparison.' : `A tested comparison, one of ${num(INS.c.comparisons_shipped)} that held out of ${num(INS.c.comparisons_tried)} tried.`} Period: ${period(x)}. It could see ${x.seen?.share != null ? `${Math.round(x.seen.share * 100)}% (${num(x.seen.numerator)} of ${num(x.seen.denominator)} ${x.seen.what})` : x.seen?.what || 'the tracked records'}. Method version ${x.method_version}.`,
    sources: x.sources, asOf: INS.as_of || SKY.asOf, link: location.origin + location.pathname + `#/tonight/${x.id}` };
}

// ---- the sky ---------------------------------------------------------------------------------------------------
const tipFor = R => s => {
  if (s.kind === 'fund') { const f = R?.funds?.[s.id]; return f ? `<b>${esc(f[0])}</b><span>Fund, ${esc(f[1] || '')}, first filed ${esc(f[2])}</span><span>Press to open its filing</span>` : '<b>A venture fund manager</b>'; }
  if (s.kind === 'investor') return `<b>${esc(R?.investors?.[s.id] || s.id)}</b><span>Investor. Press for its dossier</span>`; if (s.kind === 'pair') return `<b>${esc(s.id.split('|').map(i => R?.investors?.[i] || i).join(' and '))}</b>`; if (s.kind) return `<b>${esc(s.name || '')}</b>`;
  return starTip(s);
};
// With a star open, its card stands over the east. The whole sky slides west just far enough to keep that star in view.
const slide = W => { if (!star || W < 860) return 0; const s = SKY.byId.get(star), x = s ? 40 + layout(.7).u(s) * (W - 132) : 0; return Math.max(0, Math.round(x - (W - 400 - 70))); };
function rects(W, H) {
  if (W < 860) return { sky: { l: 14, r: W - 60, t: 30, b: H - (plates[at]?.record_type === 'funds' ? 66 : 46) }, fig: { l: 20, r: W - 20, t: 8, b: H - 14 } };
  const d = slide(W); return { sky: { l: 40 - d, r: W - 92 - d, t: 44, b: H - 134 }, fig: { l: Math.max(560, W * .47), r: W - 64, t: Math.max(24, H * .05), b: H - 84 } };
}
// The figures under the city names, in the colours of their marks. When a finding sets one metro against the rest by
// where its records are, every city gets both shares; when its two groups are not places, the caption carries them.
function underCities(x) {
  if (x.test !== 'proportion' || x.scope?.type !== 'metro') return null; const L = layout(.7), metro = r => SKY.funds[r[0]] ?? (SKY.byId.get(r[1]) || SKY.byId.get(r[0]))?.m, kind = s => s.rows.some(r => SKY.funds[r[0]] != null) ? 'b' : 'g';
  const tally = s => { const m = new Map(); for (const r of s.rows) { const k = metro(r); if (k != null) m.set(k, (m.get(k) || 0) + 1); } return m; }, a = tally(x.sides.a), b = tally(x.sides.b), out = new Map(), pc = v => `${Math.round(100 * v)}%`;
  if (a.size > 1 && b.size > 1) for (const c of L.cols) { const pa = (a.get(c.i) || 0) / x.sides.a.n, pb = (b.get(c.i) || 0) / x.sides.b.n; if (pa || pb) out.set(c.i, `<i class="${kind(x.sides.a)}">${pc(pa)}</i><i class="${kind(x.sides.b)}">${pc(pb)}</i>`); }
  else { const c = L.cols.find(c => c.m.key === x.scope.key); if (c) out.set(c.i, `<i class="g">${esc(x.filled?.pa || pc(x.sides.a.value))}</i>`); }
  return out.size ? out : null;
}
async function scene(ms) {
  const x = gone ? null : plates[at], R = open || !x || star ? await loadRecords() : null, me = root; if (!root) return; const W = stage.T.W, H = stage.T.H, r = rects(W, H);
  const art = me.querySelector('.say').getBoundingClientRect(), base = me.querySelector('.sheet').getBoundingClientRect(), acts = me.querySelector('.acts').getBoundingClientRect(), cap = me.querySelector('.figcap'), quiet = W >= 860 ? [art.left - base.left - 24, art.top - base.top - 60, art.width + 48, acts.bottom - art.top + 100] : null;
  const picked = star ? SKY.byId.get(star) : null, C = picked && window.__wc, co = C?.D.byId.get(star), over = co && CARD && !open ? CARD.trail(co, picked) : null;
  const common = { mode: 'sky', full: W < 860 ? .86 : .7, rect: (w, h) => rects(w, h).sky, cam: zoomed && stage.T.cam ? stage.T.cam : fullCam(), quiet, tip: tipFor(R), onsize: () => { scene(0); }, picked, over, keepPick: true,
    onpick: s => { if (!s) { if (star) closeStar(); return; } if (s.kind === 'fund' || s.kind === 'pair') openRec(`${s.kind}:${s.id}`); else if (s.kind === 'investor') location.hash = `#/investor/${s.id}`; else if (!s.kind || SKY.byId.has(s.id)) openStar(s.id); },
    onmetro: k => { const c = layout(W < 860 ? .86 : .7).cols.find(c => c.m.key === k); if (!c) return; const w = Math.min(1, c.hw * 3.2); zoomed = true; stage.zoomTo({ u0: c.x - w / 2, u1: c.x + w / 2, v0: LO, v1: fullCam().v1 }, 700); home(); } };
  if (!x) { cap.textContent = ''; stage.show({ ...common, lit: new Set(), faint: gone ? .3 : .06, haze: !!gone, frame: !!gone, over: null }, ms); return; }
  const lit = inSky(x, H);
  if (open && canCount(x)) { const live0 = stage.T.scene; if (!live0) { stage.T.scene = common; stage.T.cam = fullCam(); } fig = counted(x, r.fig, R); if (!live0) stage.T.scene = null; stage.show({ ...common, cam: fullCam(), frame: false, lit, faint: .05, quiet: null, haze: false, ...fig, names: false }, ms); cap.textContent = fig.says; return; }
  stage.T.scene = stage.T.scene || common; const c = stage.T.cam; stage.T.cam = fullCam(); const was0 = stage.T.scene; stage.T.scene = common; const foot = py(LO) + (W < 700 ? 26 : 36), blue = fundMarks(x, foot, common.full); stage.T.scene = was0; stage.T.cam = c || fullCam();
  const few = lit.size > 0 && lit.size <= 60, f = x.filled || {}, two = W >= 860 && x.test === 'proportion' && x.sides.b && x.scope?.type !== 'metro' ? ` ${esc(cap0(x.sides.a.label))} ${esc(f.pa || '')}, against ${esc(f.pb || '')} of ${esc(x.sides.b.label)}.` : '';
  // the subject is side a; a few of its startups may have no star, and the caption says why
  const subj = new Set(x.sides.a.rows.map(r => r[1]).filter(c => x.about.includes(c))).size, dark = subj > lit.size ? subj - lit.size : 0;
  cap.innerHTML = (lit.size ? `<i class="dot g"></i>Lit: ${dark > 0 ? `${num(lit.size)} of the ${num(subj)} startups` : lit.size === 1 ? 'the startup' : `the ${num(lit.size)} startups`} this is about.${dark > 0 ? ` The other${dark > 1 ? 's' : ''} left Texas or ha${dark > 1 ? 've' : 's'} no known city.` : ''}${two}${blue.length ? ` <i class="dot b"></i>Blue: ${blueSay(x, blue)}.` : ''}` : blue.length ? `<i class="dot b"></i>Blue, under the horizon: ${blueSay(x, blue)}.` : 'The whole sky.') + '<button class="plain" data-home hidden>All of Texas</button>'; home();
  stage.show({ ...common, lit: lit.size ? lit : null, faint: .34, extras: blue, drop: blue.length ? 24 : 0, names: W < 860 ? (few ? 4 : 3) : few ? 12 : 9, figures: null, boost: few ? 1.5 : 1.2, cityFigs: underCities(x), interactive: zoomed, oncam: home, get avoid() { return over && picked?.x ? [[picked.x - 48, 0, picked.x + 8, stage.T.H]] : []; } }, ms);
}
const cap0 = s => s ? s[0].toUpperCase() + s.slice(1) : '';
const home = () => { const b = root?.querySelector('[data-home]'), c = stage.T.cam; if (b) b.hidden = !zoomed || !c || c.u1 - c.u0 > .98; };
const blueSay = (x, blue) => { const n = x.sides.a.n, miss = n - blue.length; return `${num(n)} ${x.sides.a.label.startsWith('the') ? 'fund managers' : x.sides.a.label} under their own metro${miss > 0 ? `, less ${num(miss)} with no metro on record` : ''}`; };

// ---- a star, opened in place -------------------------------------------------------------------------------------
function openStar(id) { if (id === star) return closeStar(); if (star) { history.replaceState(null, '', here({ at: id })); return dispatchEvent(new HashChangeEvent('hashchange')); } pushedStar = true; location.hash = here({ at: id }); }
function closeStar() { const to = here({ at: null }); if (pushedStar && history.length > 1) { pushedStar = false; history.back(); } else { history.replaceState(null, '', to); dispatchEvent(new HashChangeEvent('hashchange')); } }
async function card(focus) {
  const el = root.querySelector('.tcard'); root.classList.toggle('carded', !!star); if (!star) { const had = !el.hidden; el.hidden = true; el.innerHTML = ''; if (had && focus) { const s = SKY.byId.get(focus); stage.canvas.focus({ preventScroll: true }); if (s) { stage.T.focus = s; stage.redraw(); } } return; }
  const id = star, me = root, [C, K] = await Promise.all([core(), CARD || import('../card.js')]); CARD = K; if (root !== me || star !== id) return; const c = C.D.byId.get(id); if (!c) { star = null; return card(); }
  const S = await fetch('data/round_sources.json').then(r => r.json()).catch(() => null); if (root !== me || star !== id) return;
  el.hidden = false; el.innerHTML = K.cardHtml(c, S); el.scrollTop = 0; if (focus !== false) el.querySelector('h2').focus({ preventScroll: true });
  C.detail('company', c.id).then(d => { const e = el.querySelector('.desc'); if (d?.description && star === id && e) { const t = d.description.replace(/\s+/g, ' ').trim(); e.textContent = t.length > 200 ? t.slice(0, t.lastIndexOf(' ', 200)) + ' …' : t; e.hidden = false; } }).catch(() => {});
  scene(0);
}

function locate(id, q) {
  plates = choose(INS.insights); open = q.get('count') === '1'; shown = id || ''; gone = ''; at = !id ? 0 : id === 'all' ? plates.length : plates.findIndex(x => x.id === id);
  if (at < 0) { const x = INS.insights.find(y => y.id === id); if (x) { plates = [...plates, x]; at = plates.length - 1; } else { gone = id; at = 0; open = false; } }   // any finding has its own page, chosen for the night or not
  if (at >= plates.length) open = false; const a = q.get('at'); star = a && SKY.byId.has(a) && !gone ? a : null; if (!star) pushedStar = false;
}
export async function render(main, id, q) {
  const [ins] = await Promise.all([loadInsights(), loadSky()]); INS = ins; INS.c = ins.counts;
  main.innerHTML = `<section class="tonight"><div class="sheet"></div><article class="page"></article><div class="tried" hidden></div><aside class="tcard card" hidden aria-label="The startup you opened"></aside><footer class="foot"><nav class="pager" aria-label="Tonight’s findings"></nav><p class="figcap" aria-live="polite"></p></footer></section>`; root = main.firstElementChild;
  locate(id, q); zoomed = false; page(); stage.mount(root.querySelector('.sheet'), 'The night sky. Each point is a tracked startup: left to right are metros from west to east, higher has raised more equity, brighter was active more recently, a ring is an exit. Arrow keys move between stars, N goes to the next largest, Enter opens one.'); scene(0); was = bare();
  document.fonts?.ready.then(() => root && !stage.T.dur && scene(0)); if (star) card(false); if (recKey()) openOther(recKey());
  root.onclick = e => {
    const b = e.target.closest('[data-side]'), t = e.target.closest('button, a'); if (e.target.closest('[aria-disabled="true"]')) return e.preventDefault();
    if (b) openRec(b.dataset.side); else if (!t) return; else if ('newest' in t.dataset) openRec('newest'); else if ('shut' in t.dataset) closeStar(); else if (t.dataset.card) openRec('card-' + t.dataset.card);
    else if ('home' in t.dataset) { zoomed = false; stage.home(); t.hidden = true; }
    else if ('cite' in t.dataset) { const inCard = t.closest('.tcard'); if (inCard) core().then(C => cite(t, CARD.cardCite(C.D.byId.get(star), location.origin + location.pathname + here()))); else if (plates[at]) cite(t, citeParts(plates[at])); }
  };
  let sx = 0, sy = 0, ok = false; root.ontouchstart = e => { ok = !e.target.closest('.tcard, textarea') && e.touches.length === 1 && !zoomed; sx = e.touches[0].clientX; sy = e.touches[0].clientY; }; root.ontouchend = e => { const dx = e.changedTouches[0].clientX - sx, dy = e.changedTouches[0].clientY - sy; if (ok && Math.abs(dx) > 60 && Math.abs(dy) < 40) turn(dx < 0 ? 1 : -1); };
  document.addEventListener('keydown', keys);
}
const turn = d => { const n = at + d; if (!gone && n >= 0 && n <= plates.length) location.hash = link(n, open && n < plates.length); };
function keys(e) { if (!root || e.metaKey || e.ctrlKey || e.altKey || /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName) || document.querySelector('dialog[open]')) return; if (e.key === 'Escape' && star) { e.preventDefault(); closeStar(); } else if (e.key === 'ArrowRight') turn(1); else if (e.key === 'ArrowLeft') turn(-1); else if (e.key === 'c' && plates[at] && !gone) location.hash = link(at, !open); }
export function update(main, id, q) {
  const now = bare(), rk = recKey(); if (now === was) { rk ? openOther(rk) : shut(); return; } was = now;
  const pAt = at, wo = open, ps = star; locate(id, q); if (pAt !== at) zoomed = false; page(); tip(null); root.querySelector('.page').scrollTop = 0; if (pAt !== at) { main.scrollTop = 0; }
  if (ps !== star) card(ps); scene(pAt === at && wo === open ? (ps !== star ? 500 : 0) : wo !== open || open ? 1100 : 800); if (document.activeElement === document.body && !star) root.querySelector('h1').focus({ preventScroll: true }); rk ? openOther(rk) : shut();
}
export function leave() { document.removeEventListener('keydown', keys); root = null; stage.leave(); }
