// Tonight: one dated page. A finding in large type over the empty west, its stars lit in the sky, and the next page.
// "Count them" takes the same stars out of the chart and stands them in ranks (js/figures.js), with the evidence.
import { SKY, loadSky, LO } from '../sky.js';
import { stage, fullCam, py, tip } from '../stage.js';
import { counted, fundMarks, inSky, usd } from '../figures.js';
import { records } from '../records.js';

const esc = s => String(s ?? '').replace(/[&<>"']/g, m => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[m])), num = n => Math.round(n).toLocaleString('en-US');
export const longDay = (s, w = true) => new Date(s + 'T12:00:00Z').toLocaleDateString('en-US', { ...(w ? { weekday: 'long' } : {}), year: 'numeric', month: 'long', day: 'numeric', timeZone: 'UTC' });
let INS, RECS, root, at = 0, open = false, plates = [], fig = null, shown = '';
export const loadInsights = () => INS ||= fetch('data/insights.json').then(r => r.json());
export const loadRecords = () => RECS ||= fetch('data/insights_records.json').then(r => r.json());

// Three to five for the night: tested comparisons first, then facts, one from each family of question so the pages differ.
export function choose(list, max = 5) {
  const out = [], fam = new Set(); for (const x of list) if (!fam.has(x.family) && out.length < max) { fam.add(x.family); out.push(x); }
  for (const x of list) if (out.length < Math.min(3, list.length) && !out.includes(x)) out.push(x);
  return out;
}
const split = s => { const m = s.match(/^(.+?[.!?])\s+(?=[A-Z])(.*)$/s); return m && m[1].length > 40 ? [m[1], m[2]] : [s, '']; };
// The counts inside the sentence open their records. The words are never changed.
function live(text, x) {
  let html = esc(text).replace(/(January|February|March|April|May|June|July|August|September|October|November|December) (\d+), (\d{4})/g, '$1\u00a0$2, $3'); const used = new Set(), wrap = (t, side) => { if (!t || used.has(side)) return; const re = new RegExp(`(^|[^\\d,.$])(${t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')})(?![\\d%]|,\\d)`); if (re.test(html)) { used.add(side); html = html.replace(re, (m, a, b) => `<span class="nw">${a}<button class="num ${kindOf(x, side)}" data-side="${side}">${b}</button></span>`); } };
  const { a, b } = x.sides, N = x.numbers; if (N.x_a != null) { wrap(`${num(N.x_a)} of ${num(a.n)}`, 'a'); if (b) wrap(`${num(N.x_b)} of ${num(b.n)}`, 'b'); } else { if (a.n > 1) { wrap(num(a.n), 'a'); if (+x.filled?.n === N.n_pairs) wrap(x.filled.n, 'a'); else if (x.ranking && x.record_type === 'pairs') wrap(x.filled?.n, 'top'); } if (b && b.n > 1) wrap(num(b.n), 'b'); }
  return html;
}
const kindOf = (x, side) => side === 'top' ? 'b' : !(x.record_type === 'funds' && side === 'a') && x.test !== 'count_ratio' && x.record_type !== 'investors' && x.record_type !== 'pairs' ? 'g' : 'b';
const GATE = { size: 'Large enough to matter', evidence: 'Enough records', noise: 'Unlikely to be noise', collecting: 'Not made by how it was collected', one_company: 'Not one company', time: 'Both periods counted at the same age', corrections: 'Survives corrections under way' };
const STATUS = { pass: 'Passed', not_applicable: 'Does not apply', disclosed: 'Limit stated in the sentence', fail: 'Failed' };

function interval(x) {
  const e = x.effect; if (!e || e.low == null) return ''; const pts = e.unit === 'percentage_points', neg = e.value < 0, lo = pts ? Math.min(0, e.low) : Math.min(1, e.low), hi = pts ? Math.max(0, e.high) : Math.max(1, e.high), pad = (hi - lo) * .08, X = v => 100 * (v - lo + pad) / (hi - lo + 2 * pad), f = v => pts ? `${Math.abs(v).toFixed(0)}` : `${v.toFixed(2)}×`, zero = pts ? 0 : 1;
  const lowS = neg ? f(e.high) : f(e.low), highS = neg ? f(e.low) : f(e.high);
  return `<div class="ci" role="img" aria-label="The difference is ${f(e.value)}${pts ? ' points' : ''}, with an interval from ${lowS} to ${highS}"><i class="zero" style="left:${X(zero)}%"></i><i class="span" style="left:${X(e.low)}%;width:${X(e.high) - X(e.low)}%"></i><i class="dot" style="left:${X(e.value)}%"></i><span style="${X(zero) > 60 ? `right:${100 - X(zero)}%` : `left:${X(zero)}%`}">no difference</span></div>
  <p>The difference is <b>${pts ? `${f(e.value)} points` : f(e.value)}</b>. Allowing for all ${num(INS.c.comparisons_tried)} comparisons tried, the interval is ${lowS} to ${highS}${pts ? ' points' : ''}, which leaves out “no difference”.</p>`;
}
function evidence(x) {
  const w = x.window, from = w.recent ? `${longDay(w.recent[0], false)} to ${longDay(w.recent[1], false)}` : `through ${longDay(w.through || SKY.asOf, false)}`, seen = x.seen;
  return `<section><h2>${x.kind === 'comparison' ? 'How sure' : 'What kind of statement'}</h2>${x.kind === 'comparison' ? interval(x) : '<p>A single fact. It lists records that exist; it was not tested as a comparison and does not claim to be more than the list.</p>'}
    <dl><dt>Records</dt><dd>${['a', 'b'].filter(k => x.sides[k]).map(k => `<button class="plain" data-side="${k}">${sideName(x, k)}</button>`).join('<br>')}</dd><dt>Period</dt><dd>${from}</dd><dt>Sources</dt><dd>${x.sources.map(esc).join(', ')}</dd><dt>What it could see</dt><dd>${seen?.share != null ? `${Math.round(seen.share * 100)}%: ${num(seen.numerator)} of ${num(seen.denominator)} ${esc(seen.what)}` : esc(cap(seen?.what))}</dd></dl></section>
    <section><h2>What else could explain it</h2><ul>${x.alternatives.map(k => `<li>${esc(INS.alternatives[k])}</li>`).join('')}</ul></section>
    <section><h2>The seven tests</h2><div class="gates">${INS.gates.map(k => [k, x.tests[k]]).filter(t => t[1]).map(([k, t]) => `<details><summary><span>${GATE[k] || esc(k)}</span><em class="${t.status}">${STATUS[t.status] || esc(t.status)}</em></summary><p>${esc(t.detail)}</p></details>`).join('')}</div></section>
    <p class="fine">Nothing here gives a cause, a forecast or advice. Method version ${esc(x.method_version)}. <a href="#/about">How findings are chosen</a></p>`;
}
const sideName = (x, k) => { const s = x.sides[k]; return x.record_type === 'investors' ? `${num(s.n)} investor and startup pairings` : x.record_type === 'pairs' ? `${num(s.n)} pair and startup records` : x.test ? `${esc(cap(s.label))}: ${num(s.n)}` : `${num(s.n)} ${esc(s.label)}`; };
const cap = s => s ? s[0].toUpperCase() + s.slice(1) : '';
async function openSide(x, k) {
  const top = k === 'top' && x.ranking[0].investors.join('|'), side = top ? { label: x.ranking[0].names.join(' and '), rows: x.sides.a.rows.filter(r => r[0] === top) } : x.sides[k], R = await loadRecords(), sort = [...side.rows].sort((a, b) => (b[3] || 0) - (a[3] || 0) || (b[2] || 0) - (a[2] || 0)), flagged = side.rows.some(r => r[3] === 1);
  const items = sort.map(r => { const s = R.funds[r[0]] ? null : SKY.byId.get(r[1]) || SKY.byId.get(r[0]), rd = R.rounds[r[0]], fd = R.funds[r[0]], iv = R.investors[r[0]], pr = r[0].includes('|') && r[0].split('|').map(i => R.investors[i] || i).join(' and '), extra = flagged && r[3] !== 1 ? 'counted in the total only' : '';
    if (fd) return { name: fd[0], meta: [fd[1], fd[2], extra].filter(Boolean).join(', '), amount: usd(r[2] ?? fd[3] ?? 0), url: fd[4] };
    if (pr || iv) return { name: pr || iv, href: iv ? `#/investor/${r[0]}` : '', meta: `in ${s?.name || R.companies[r[1]] || r[1]}` };
    if (rd) return { name: s?.name || R.companies[rd[0]], href: `#/startup/${rd[0]}`, meta: rd[1], amount: usd(r[2] ?? rd[2]), url: rd[3] };
    return { name: s?.name || R.companies[r[1]] || r[1], href: `#/startup/${r[1]}`, meta: [s?.city, SKY.industries[s?.inds[0]]?.label, extra].filter(Boolean).join(', '), amount: r[2] ? usd(r[2]) : '' }; });
  records(cap(side.label), x.finding, items);
}
const link = (i, o) => `#/tonight/${i >= plates.length ? 'all' : plates[i].id}${o ? '?count=1' : ''}`;
function page() {
  const x = plates[at], art = root.querySelector('.page'), pager = root.querySelector('.pager'), n = plates.length;
  root.dataset.open = open; root.classList.toggle('last', !x);
  if (x) {
    const [first, rest] = split(x.finding), len = first.length, cos = x.records.companies.length;
    art.innerHTML = `<p class="dateline">${longDay(SKY.asOf)}</p><div class="say"><h1 class="${len > 230 ? 's4' : len > 170 ? 's3' : len > 120 ? 's2' : 's1'}" tabindex="-1">${live(first, x)}</h1>${rest ? `<p class="rest">${live(rest, x)}</p>` : ''}</div>
      <p class="kind">${x.label ? `<b>${esc(x.label)}</b>, not tested as a comparison` : `<b>Tested comparison</b>, one of ${num(INS.c.comparisons_shipped)} that held out of ${num(INS.c.comparisons_tried)}`}</p>
      <div class="acts"><a class="btn primary" href="${link(at, !open)}" data-count>${doit(x)}</a>${cos > 1 ? `<a class="btn" href="#/explore?finding=${encodeURIComponent(x.id)}">Explore these ${num(cos)} startups</a>` : ''}</div>
      ${open ? `<div class="evidence">${evidence(x)}</div>` : ''}`;
  } else {
    const c = INS.c, rest = INS.insights.filter(y => !plates.includes(y));
    art.innerHTML = `<p class="dateline">${longDay(SKY.asOf)}</p><div class="say"><h1 class="s2" tabindex="-1">${n ? `${num(c.tried)} questions were put to the records and ${num(c.shipped)} answers held.` : 'Nothing cleared the bar this week.'}</h1><p class="rest">${n ? '' : `${num(c.tried)} questions were put to the records. `}The other ${num(c.rejected)} were stopped by the first test they failed, and are listed so you can check.</p></div>
      ${rest.length ? `<div class="also"><h2>Also held</h2><ol>${rest.map(y => `<li><a href="#/tonight/${y.id}">${esc(split(y.finding)[0])}</a><span>${y.label ? esc(y.label) : 'Tested comparison'}</span></li>`).join('')}</ol></div>` : ''}<div class="acts"><a class="btn primary" href="#/explore">Ask your own question</a></div>`;
  }
  const next = plates[at + 1], solo = shown && !choose(INS.insights).some(y => y.id === shown);
  pager.innerHTML = `<a class="turn" href="${link(Math.max(0, at - 1), open && at > 0)}" aria-label="Previous finding" ${at === 0 ? 'aria-disabled="true" tabindex="-1"' : ''}>${arrow(-1)}</a>
    <ol>${[...plates, null].map((y, i) => `<li><a href="${link(i)}" ${i === at ? 'aria-current="page"' : ''} aria-label="${y ? `Finding ${i + 1}: ${esc(y.question)}` : 'What was tried'}"></a></li>`).join('')}</ol>${x ? `<a class="btn primary pcount" href="${link(at, !open)}">${doit(x)}</a>` : ''}
    <a class="turn" href="${link(at + 1, open && !!next)}" aria-label="Next page" ${at >= n ? 'aria-disabled="true" tabindex="-1"' : ''}>${arrow(1)}</a>
    <p>${x ? `<span>${at + 1} of ${n}</span> ${at < n ? `<a href="${link(at + 1, open && !!next)}">${next ? esc(next.question) : 'What was tried, and what did not hold'}</a>` : ''}` : `<a href="${link(0)}">Back to the first finding</a>`}</p>`;
}
const doit = x => open ? 'Back to the sky' : x.record_type === 'rounds' && x.sides.a.n <= 2 ? 'Measure it' : 'Count them';
const arrow = d => `<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path d="${d > 0 ? 'M9 5l7 7-7 7' : 'M15 5l-7 7 7 7'}" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
const tipFor = R => s => {
  if (s.kind === 'fund') { const f = R?.funds?.[s.id]; return f ? `<b>${esc(f[0])}</b><span>Fund, ${esc(f[1] || '')}, first filed ${esc(f[2])}</span>` : '<b>A venture fund manager</b>'; }
  if (s.kind === 'investor') return `<b>${esc(R?.investors?.[s.id] || s.id)}</b><span>Investor</span>`; if (s.kind === 'pair') return `<b>${esc(s.id.split('|').map(i => R?.investors?.[i] || i).join(' and '))}</b>`; if (s.kind) return `<b>${esc(s.name || '')}</b>`;
  return starTip(s);
};
export const starTip = s => `<b>${esc(s.name)}</b><span>${s.eq ? `${usd(s.eq)} equity raised` : s.round ? 'a round on record, equity amount not known' : 'no equity round found'}</span><span>${esc([s.city, SKY.industries[s.inds[0]]?.label].filter(Boolean).join(', '))}${s.gone ? `, ${{ acquired: 'acquired', public: 'went public', shut_down: 'shut down', moved_out: 'HQ left Texas', exited: 'listed as exited' }[s.status]}` : ''}</span>`;
function rects(W, H) {
  if (W < 860) return { sky: { l: 14, r: W - 56, t: 30, b: H - (plates[at]?.record_type === 'funds' ? 66 : 46) }, fig: { l: 20, r: W - 20, t: 8, b: H - 14 } };
  return { sky: { l: 40, r: W - 92, t: 44, b: H - 134 }, fig: { l: Math.max(560, W * .47), r: W - 64, t: Math.max(24, H * .05), b: H - 84 } };
}
async function scene(ms) {
  const x = plates[at], R = open || !x ? await loadRecords() : null, me = root; if (!root) return; const W = stage.T.W, H = stage.T.H, r = rects(W, H);
  const art = me.querySelector('.say').getBoundingClientRect(), base = me.querySelector('.sheet').getBoundingClientRect(), quiet = W >= 860 ? [art.left - base.left - 24, art.top - base.top - 30, art.width + 48, me.querySelector('.acts').getBoundingClientRect().bottom - art.top + 50] : null;
  const common = { mode: 'sky', full: W < 860 ? .86 : .7, rect: (w, h) => rects(w, h).sky, cam: fullCam(), quiet, tip: tipFor(R), onsize: () => { scene(0); }, onpick: s => { if (s && !s.kind) location.hash = `#/explore?at=${encodeURIComponent(s.id)}`; }, onmetro: k => { location.hash = `#/explore?zoom=${k}`; } };
  if (!x) { stage.show({ ...common, lit: new Set(), faint: .05, haze: false, frame: false, over: W >= 860 ? tried(r.fig) : tried(r.fig) }, ms); return; }
  const lit = inSky(x, H);
  if (open) { const live0 = stage.T.scene; if (!live0) { stage.T.scene = common; stage.T.cam = fullCam(); } fig = counted(x, r.fig, R); if (!live0) stage.T.scene = null; stage.show({ ...common, frame: false, lit, faint: .05, quiet: null, haze: false, ...fig, names: false }, ms); me.querySelector('.figcap').textContent = fig.says; return; }
  stage.T.scene = stage.T.scene || common; const c = stage.T.cam; stage.T.cam = fullCam(); const was = stage.T.scene; stage.T.scene = common; const foot = py(LO) + (W < 700 ? 26 : 36), blue = fundMarks(x, foot, common.full); stage.T.scene = was; stage.T.cam = c || fullCam();
  const few = lit.size > 0 && lit.size <= 60; me.querySelector('.figcap').textContent = lit.size ? `Lit: ${lit.size === 1 ? 'the startup' : `the ${num(lit.size)} startups`} this is about.${blue.length ? ` Blue: ${blueSay(x, blue)}.` : ''}` : blue.length ? `Blue, under the horizon: ${blueSay(x, blue)}.` : 'The whole sky.';
  stage.show({ ...common, lit: lit.size ? lit : null, faint: .42, extras: blue, drop: blue.length ? 24 : 0, picked: lit.size === 1 ? SKY.stars[[...lit][0]] : null, names: W < 860 ? (few ? 4 : 3) : few ? 12 : 9, figures: null, boost: few ? 1.5 : 1.2 }, ms);
}
const blueSay = (x, blue) => { const n = x.sides.a.n, miss = n - blue.length; return `${num(n)} ${x.sides.a.label.startsWith('the') ? 'fund managers' : x.sides.a.label} under their own metro${miss > 0 ? `, less ${num(miss)} with no metro on record` : ''}`; };
// the last page: one tick for every question tried, in the row of the test that stopped it
function tried(B) {
  const c = INS.c, by = c.rejected_by_first_failed_gate, rows = [['Held', c.shipped, true], ...[['size', 'Difference too small'], ['evidence', 'Too few records'], ['nothing_to_report', 'No record matched'], ['noise', 'Could be noise'], ['collecting', 'Could be made by the collecting'], ['one_company', 'Rested on one company'], ['time', 'Periods not alike'], ['corrections', 'Could flip with corrections']].map(([k, l]) => [l, by[k] || 0]).filter(r => r[1])];
  return (e, P) => { const W = B.r - B.l, step = Math.min(6, (W - 50) / Math.max(...rows.map(r => r[1]))), h = Math.min(72, (B.b - B.t) / rows.length); P.g.globalAlpha = e; rows.forEach(([l, n, on], i) => { const y = B.t + 22 + i * h; P.text(l, B.l, y, { size: 13, weight: on ? 600 : 400, color: on ? '--ink' : '--ink-2' }); P.g.strokeStyle = P.C(on ? '--ink' : '--ink-3'); P.g.lineWidth = on ? 2 : 1; P.g.beginPath(); for (let k = 0; k < n; k++) { const X = B.l + 1 + k * step; P.g.moveTo(X, y + 13); P.g.lineTo(X, y + 27); } P.g.stroke(); P.text(num(n), B.l + n * step + 8, y + 20, { size: 13, color: '--ink' }); }); P.g.globalAlpha = 1; };
}
function locate(id, q) {
  plates = choose(INS.insights); open = q.get('count') === '1'; shown = id || ''; at = !id ? 0 : id === 'all' ? plates.length : plates.findIndex(x => x.id === id);
  if (at < 0) { const x = INS.insights.find(y => y.id === id); if (x) { plates = [...plates, x]; at = plates.length - 1; } else at = 0; }   // any finding has its own page, chosen for the night or not
  if (at >= plates.length) open = false;
}
export async function render(main, id, q) {
  const [ins] = await Promise.all([loadInsights(), loadSky()]); INS = ins; INS.c = ins.counts;
  main.innerHTML = `<section class="tonight"><div class="sheet"></div><article class="page"></article><footer class="foot"><nav class="pager" aria-label="Tonight’s findings"></nav><p class="figcap" aria-live="polite"></p></footer></section>`; root = main.firstElementChild;
  locate(id, q); page(); stage.mount(root.querySelector('.sheet'), 'The night sky. Each point is a tracked startup: left to right are metros from west to east, higher has raised more equity, brighter was active more recently, a ring is an exit. Arrow keys move between stars, N goes to the next largest, Enter opens one.'); scene(0);
  document.fonts?.ready.then(() => root && !stage.T.dur && scene(0));
  root.onclick = e => { const b = e.target.closest('[data-side]'); if (b) openSide(plates[at], b.dataset.side); if (e.target.closest('[aria-disabled="true"]')) e.preventDefault(); };
  let sx = 0, sy = 0; root.ontouchstart = e => { sx = e.touches[0].clientX; sy = e.touches[0].clientY; }; root.ontouchend = e => { const dx = e.changedTouches[0].clientX - sx, dy = e.changedTouches[0].clientY - sy; if (Math.abs(dx) > 60 && Math.abs(dy) < 40) turn(dx < 0 ? 1 : -1); };
  document.addEventListener('keydown', keys);
}
const turn = d => { const n = at + d; if (n >= 0 && n <= plates.length) location.hash = link(n, open && n < plates.length); };
function keys(e) { if (!root || e.metaKey || e.ctrlKey || e.altKey || /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName) || document.querySelector('dialog[open]')) return; if (e.key === 'ArrowRight') turn(1); else if (e.key === 'ArrowLeft') turn(-1); else if (e.key === 'c' && plates[at]) location.hash = link(at, !open); }
export function update(main, id, q) { const was = at, wo = open; locate(id, q); page(); tip(null); root.querySelector('.page').scrollTop = 0; if (was !== at) { main.scrollTop = 0; } scene(wo !== open || open ? 1100 : 800); if (document.activeElement === document.body) root.querySelector('h1').focus({ preventScroll: true }); }
export function leave() { document.removeEventListener('keydown', keys); root = null; stage.leave(); }
