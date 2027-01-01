// Explore: one request, one set of records, three arrangements of the same stars. The request is a sentence whose
// parts can be changed, and under each part stands how many records are left once it is applied.
import { D as ALL, badge, dateText, day, detail, esc, indName, kindLabel, metroName, num, sum, typeLabel, usd } from '../core.js';
import { apply, fromParams, label, parse as parsed, withWords, toParams, toText, vocabulary } from '../ask.js';
import { SKY, addStar, bright, layout, loadSky, lv, LO } from '../sky.js';
import { INKS, fullCam, mapHome, mapXY, mapZoom, py, readable, stage, starTip, still, tip } from '../stage.js';
import { BASE, NAME, ORDER, edit, sentence } from '../request.js';
import { bare, openRec, recKey, records, save, shut, sources } from '../records.js';
import { cardHtml, cardRecords, trail } from '../card.js';
import { MIN, around, countFrom, benchItem, benchRecords, fits, groupFor, groupKey, groupName, industry, period, pool, readGroup, sizes, strip } from '../bench.js';
import { loadInsights } from '../findings.js';
import { at as then, dateOf, moments, readMoment } from '../then.js';

let D = ALL;                       // the record the page reads: today's, or the one at a moment
let V, root, S = null, Q, geoP, roadsP, seq = 0, timer = 0, dlg, editing = null, tblN = 100, spots, SRC = null, yearsOpen = false, pushedAt = false;
const $ = s => root.querySelector(s), phone = () => innerWidth < 860, plural = (n, w) => `${num(n)} ${n === 1 ? w.replace(/ies$/, 'y').replace(/s$/, '') : w}`;
const STATUS = { active: 'No exit found', acquired: 'Acquired', public: 'Went public', shut_down: 'Closed', moved_out: 'HQ left Texas', exited: 'Listed as exited' };

// ---- the address holds the whole state ---------------------------------------------------------------
function read(q) {
  const s = { text: q.get('ask') || '', lens: ['map', 'table', 'sizes'].includes(q.get('lens')) ? q.get('lens') : 'sky' }; s.parsed = s.text ? withWords(parsed(s.text, V), ALL) : null; s.f = s.parsed ? s.parsed.filters : fromParams(q);
  // A request in which no condition could be read is declined: every startup is not an answer to it.
  s.declined = !!s.parsed && s.parsed.unread.length > 0 && !Object.keys(s.f).some(k => k !== 'subject');
  for (const k of ['backed', 'led']) if (s.f[k]) { s.f[k] = s.f[k].filter(i => ALL.invById.has(i)); if (!s.f[k].length) delete s.f[k]; }
  s.ink = q.get('ink') === '1'; s.at = ALL.byId.has(q.get('at')) ? q.get('at') : null; s.pins = (q.get('pin') || '').split(',').filter(i => ALL.invById.has(i)).slice(0, 3); s.finding = q.get('finding'); s.zoom = q.get('zoom'); s.cols = (q.get('cols') || '').split(',').filter(Boolean); s.sort = q.get('sort') || ''; s.size = s.lens === 'sizes' && readGroup(q.get('size')) ? q.get('size') : ''; s.year = readMoment(q.get('year')); s.rec = q.get('rec') || ''; return s;
}
export function url(s) {
  const p = new URLSearchParams(s.text ? { ask: s.text } : toParams(s.f)), put = (k, v) => v && p.set(k, v);
  put('lens', s.lens !== 'sky' && s.lens); put('ink', s.ink && '1'); put('at', s.at); put('pin', s.pins?.join(',')); put('finding', s.finding); put('zoom', s.zoom); put('cols', s.cols?.join(',')); put('sort', s.sort); put('size', s.lens === 'sizes' && s.size); put('year', s.year); put('rec', s.rec); if (document.body.classList.contains('embed')) p.set('embed', '1');
  const t = p.toString().replace(/%7C/g, '|').replace(/%2C/g, ','); return '#/explore' + (t ? '?' + t : '');
}
const go = (ch, replace) => { const to = url({ ...S, rec: '', ...ch }); if (to === location.hash) return; if (!replace) pushedAt = !!ch.at && !S.at && Object.keys(ch).length === 1; if (replace) { history.replaceState(null, '', to); update(null, null, new URLSearchParams(to.split('?')[1] || '')); } else location.hash = to; };
// A star opens with one step of history and closes by taking that step back, so Back never reopens it.
const openAt = id => { if (!id || id === S.at) return closeAt(); S.at ? go({ at: id }, true) : go({ at: id }); };
const closeAt = () => { if (!S.at) return; if (pushedAt && history.length > 1) { pushedAt = false; history.back(); } else go({ at: null }, true); };
// the stage and industry chosen for round sizes stay when a place or a backer changes; they are read anew when the filters name them
const keepSize = f => S.size && ['stages', 'inds', 'date'].every(k => JSON.stringify(f[k] || null) === JSON.stringify(S.f[k] || null)) ? S.size : '';
const setF = f => go({ f, text: '', at: null, zoom: null, size: keepSize(f), declined: false });
const flat = () => S.lens === 'table' || S.lens === 'sizes';       // the two arrangements that are text, not a canvas

// ---- the answer --------------------------------------------------------------------------------------
const coOf = (s, x) => s === 'rounds' ? x.co : x;
function answer(st) {
  const within = Q.finding && new Set(Q.finding.about), s = st.f.subject, keep = rows => !within ? rows : s === 'investors' ? rows.filter(v => v.links.some(l => within.has(l.co.id))) : rows.filter(x => within.has(coOf(s, x).id));
  const steps = sentence(st.f, V).map(p => { const rows = keep(apply(p.f, D)); return { ...p, rows, n: rows.length }; }), whole = Q.finding && apply({ subject: s }, D);
  if (Q.finding) steps.splice(1, 0, { k: 'finding', text: 'finding', f: steps[0].f, rows: steps[0].rows, n: steps[0].n }); if (whole) Object.assign(steps[0], { rows: whole, n: whole.length });
  const cos = p => { if (s === 'startups') return p.rows; if (s === 'rounds') return [...new Set(p.rows.map(r => r.co))]; const f = { ...p.f, subject: 'startups' }; delete f.vfrom; delete f.types; delete f.order; delete f.limit; const ok = new Set(keep(apply(f, D))), on = new Set(p.rows); return [...ok].filter(c => c.links.some(l => on.has(l.inv))); };
  for (const p of steps) p.cos = cos(p);
  const last = steps.at(-1), win = st.f.date, inW = d => d && d <= D.meta.as_of && (!win?.from || d >= win.from) && (!win?.to || d <= win.to), set = new Set(last.cos);
  const rounds = s === 'rounds' ? last.rows.filter(r => r.date) : D.rounds.filter(r => set.has(r.co) && inW(r.date) && (!st.f.stages || st.f.stages.includes(r.stage)));
  return { steps, rows: last.rows, cos: last.cos, equity: rounds.filter(r => r.kind === 'equity' && r.amount), unstated: rounds.filter(r => r.kind === 'undisclosed' && r.amount) };
}
const starsOf = cos => new Set(cos.map(c => (SKY.byId.get(c.id) || addStar(ALL.byId.get(c.id), ALL)).n));
const here = s => !S.year || D.byId.has(s.id), eqOf = s => S.year ? D.byId.get(s.id)?.equity || 0 : s.eq;
const filtered = () => Q.steps.length > 1;

// ---- the filters ------------------------------------------------------------------------------------
// One row. The common filters always stand there; one that is set shows its value and how many records are left after it.
const said = p => { const t = p.text.replace(/^(in the city of|in|at|of|with a|with|that are) /, ''); return t[0].toUpperCase() + t.slice(1); };
const label1 = (k, s) => s === 'investors' && k === 'metros' ? 'Startups in' : s === 'investors' && k === 'vfrom' ? 'Based in' : { date: 'Date', backed: 'Investor', round: 'Round size', types: 'Type' }[k] || NAME[k];
function request(upto = 99) {
  const s = S.f.subject, any = filtered(), at = new Map(Q.steps.map((p, i) => [p.k, i])), left = i => !any || i > upto ? '' : `<span class="left"><b class="sr">, </b>${num(Q.steps[i].n)}<b class="sr"> left</b></span>`;
  $('.request').innerHTML = `<button class="part subject" data-k="subject" aria-haspopup="dialog">${Q.steps[0].text}${left(0)}</button>${['finding', ...ORDER].filter(k => at.has(k) || BASE[s].includes(k)).sort((a, b) => phone() ? at.has(b) - at.has(a) : 0).map(k => { const i = at.get(k), p = Q.steps[i]; return p ? `<span class="set ${i > upto ? 'wait' : ''} ${p.n ? '' : 'zero'}"><button class="part" data-k="${k}" aria-haspopup="dialog">${esc(said(p))}${left(i)}</button><button class="x" data-without="${k}" aria-label="Remove ${esc(said(p))}">×</button></span>` : `<button class="part" data-k="${k}" aria-haspopup="dialog">${label1(k, s)}</button>`; }).join('')}<button class="part extra" data-k="add" aria-haspopup="dialog">More</button>${any ? '<button class="plain" data-clear>Clear</button>' : ''}`;
}
function notes() {
  const p = S.parsed, out = []; if (p) {
    for (const u of p.unread) out.push(`<li><b>Not used: “${esc(u.text)}”</b>${u.why ? `. ${esc(u.why[0].toUpperCase() + u.why.slice(1))}.` : ''}</li>`);
    for (const c of p.chips) if (c.alt?.length) out.push(`<li>“${esc(c.text)}” was read as ${esc(c.label)}. ${c.alt.map((a, i) => `<button class="plain" data-alt="${esc(c.kind)}|${esc(String(c.value))}|${esc(a.kind)}|${esc(String(a.value))}">Read it as ${esc(a.label)}</button>`).join(' ')}</li>`); else if (c.note) out.push(`<li>${esc(c.note)}</li>`);
  }
  const b = parsed(toText(S.f, V), V).basis, all = Q.steps[0].rows, sub = S.f.subject, of = `of the ${plural(all.length, sub)}`, seen = new Set();
  // the same universe as the count under the first part, so the two figures cannot disagree
  const SEES = { rounds: { led: [r => r.leads.length, 'name a lead investor. A round with no lead on record cannot match.'], backed: [r => r.investors.length, 'name their investors.'], inv: [r => r.investors.length, 'name their investors.'], stages: [r => r.stage !== 'unstated', 'state their stage.'] },
    startups: { led: [c => c.rounds.some(r => r.leads.length), 'have a round that names a lead investor.'], backed: [c => c.links.length, 'have an investor on record. Form D filings never name investors.'], inv: [c => c.links.length, 'have an investor on record.'], stages: [c => c.rounds.some(r => r.stage !== 'unstated'), 'have a round that states its stage.'], founded: [c => c.founded != null, 'have a founding year on record.'] } }[sub] || {};
  for (const x of b) { const me = SEES[x.kind]; if (me && !/headquarters|known type/.test(x.text)) { if (seen.has(x.kind)) continue; seen.add(x.kind); out.push(`<li>${num(all.filter(me[0]).length)} ${of} ${me[1]}</li>`); } else out.push(`<li>${esc(x.text)}</li>`); }
  if (!out.length) return ''; const must = out.filter(x => x.startsWith('<li><b>')), rest = out.filter(x => !must.includes(x));
  return `${must.length ? `<ul class="notes">${must.join('')}</ul>` : ''}${rest.length ? `<details class="notes"><summary>${plural(rest.length, 'notes')}</summary><ul>${rest.join('')}</ul></details>` : ''}`;
}
function result() {
  $('.lensbox').innerHTML = `<div class="lenses" role="radiogroup" aria-label="Arrange as">${[['sky', 'Sky'], ['map', 'Map'], ['table', 'Table'], ['sizes', 'Sizes']].map(([k, l]) => `<button role="radio" aria-checked="${S.lens === k}" data-lens="${k}">${l}</button>`).join('')}</div>`;
  const box = $('.result'), n = Q.rows.length, s = S.f.subject, eq = sum(Q.equity, r => r.amount), cut = Q.rows.matched && Q.rows.matched !== n && !Q.finding ? ` of ${num(Q.rows.matched)}` : '', tbl = S.lens === 'table' && n > 0;
  $('.inks').innerHTML = `<button data-ink aria-pressed="${S.ink}" title="Color each star by its main industry">${innerWidth < 860 ? 'By industry' : 'Color by industry'}</button>${!flat() ? `<button data-play aria-pressed="${!!S.year || yearsOpen}" title="Watch the sky fill in since 2010">Play years</button>` : ''}`;
  if (S.declined) { box.hidden = false; box.innerHTML = `<p class="declined" role="status"><b>Could not read “${esc(S.parsed.unread.map(u => u.text).join(' … '))}”.</b> Try <a href="#/explore?ask=${encodeURIComponent('Austin fintech since 2024')}">Austin fintech since 2024</a>.</p>`; return; }
  box.hidden = !filtered() && !tbl && s === 'startups' && !S.year && !yearsOpen; const tail = s === 'startups' ? '' : ` ${s === 'rounds' ? 'at' : 'behind'} <button class="num" data-open="cos">${plural(Q.cos.length, 'startups')}</button>`;
  if (!n) { const t = notes(); box.hidden = !t; box.innerHTML = t; return; }
  box.innerHTML = `<p class="tally" aria-live="polite"><button class="num" data-open="rows">${plural(n, s)}</button>${cut}${tail}${eq ? `, <button class="num" data-open="eq">${usd(eq)}</button> equity` : ''}</p>${Q.finding ? `<p class="claim">${esc(Q.finding.headline || Q.finding.finding)} <a href="#/insights/${encodeURIComponent(Q.finding.id)}">Evidence</a></p>` : ''}${notes()}${tbl ? '<div class="tools"><button class="plain" data-cols aria-haspopup="dialog">Columns</button><button class="plain" data-csv>CSV</button></div>' : ''}`;
}
function empty() {
  const e = $('.nothing'), i = S.declined ? -1 : Q.steps.findIndex(p => !p.n); e.hidden = i < 0; if (i < 0) return; const p = Q.steps[i], was = Q.steps[i - 1];
  const without = i > 0 && p.k !== 'finding' ? (() => { const f = { ...S.f }; delete f[p.k]; return apply(f, D).length; })() : 0;
  e.innerHTML = `<p><b>Nothing tracked fits “${esc(said(p))}”</b>${was ? ` among those ${plural(was.n, S.f.subject)}` : ''}.</p>${without ? `<button class="btn" data-without="${p.k}">Remove it: ${plural(without, S.f.subject)}</button>` : ''}`;
}

// ---- the scenes --------------------------------------------------------------------------------------
const blues = () => S.f.subject === 'investors' && S.lens === 'sky' && Q.rows.some(v => v.tx && v.metro >= 0);
const pads = () => { const more = blues() ? 22 : 0; const W = stage.T.W; return W < 700 ? { l: 14, r: 56, t: 34, b: 46 + more } : { l: 40, r: S.at && D.byId.has(S.at) || S.pins.length ? 408 + 84 : 92, t: 46, b: 56 + more }; };
const skyRect = (W, H) => { const p = pads(); return { l: p.l, r: W - p.r, t: p.t, b: H - p.b }; }, mapRect = (W, H) => { const p = pads(); return { l: 16, r: W - (W < 700 ? 16 : p.r - 60), t: 16, b: H - 24 }; };
const FULL = () => phone() ? .92 : .8;
const classed = i => !/^Not classified/i.test(indName(i));
function inks(lit) {
  if (!S.ink) return null; const n = new Map(); for (const s of SKY.stars) if (lit ? lit.has(s.n) : !s.extra && here(s)) { const i = s.inds.find(classed); if (i != null) n.set(i, (n.get(i) || 0) + 1); }
  const top = [...n].sort((a, b) => b[1] - a[1]).slice(0, 4), m = new Map(top.map(([i], k) => [i, INKS[k]])); return { of: s => m.get(s.inds.find(classed)) || '--steel', key: top.map(([i, c], k) => [indName(i), c, INKS[k]]), rest: SKY.stars.filter(s => lit ? lit.has(s.n) : !s.extra && here(s)).length - top.reduce((a, b) => a + b[1], 0) };
}
function place() {                 // where each startup stands on the map; the ones that share a point stand in a disc round it
  if (spots) return spots; spots = { at: new Map(), groups: [], towns: [] }; const by = new Map(), towns = new Map();
  for (const c of ALL.companies) { if (c.lat == null) continue; if (c.addr) spots.at.set(c.id, [c.lon, c.lat]); else { const k = c.lat + ',' + c.lon; (by.get(k) || by.set(k, []).get(k)).push(c); } if (c.city) { const t = towns.get(c.city) || towns.set(c.city, []).get(c.city); t.push(c); } }
  for (const cs of by.values()) { const [c0] = cs, st = Math.min(.0062, .16 / Math.sqrt(cs.length)); cs.sort((a, b) => b.equity - a.equity).forEach((c, k) => { const a = k * 2.39996, d = st * Math.sqrt(k); spots.at.set(c.id, [c.lon + d * Math.cos(a) / .857, c.lat + d * Math.sin(a)]); }); spots.groups.push({ lon: c0.lon, lat: c0.lat, cs, get n() { return S.year ? cs.filter(c => D.byId.has(c.id)).length : cs.length; }, r: st * Math.sqrt(cs.length), prec: c0.prec }); }
  const mid = a => a.sort((x, y) => x - y)[a.length >> 1]; for (const [name, cs] of towns) if (cs.length > 1) spots.towns.push({ name, n: cs.length, lon: mid(cs.map(c => c.lon)), lat: mid(cs.map(c => c.lat)) }); spots.towns.sort((a, b) => b.n - a.n); return spots;
}
const mapNames = (e, P) => {
  const z = mapZoom(), got = [...(stage.T.taken || [])], W = stage.T.W, H = stage.T.H, small = W < 700, put = (t, n, lon, lat, big) => { const [x, y] = mapXY(lon, lat); if (x < 0 || y < 0 || x > W || y > H) return; P.g.font = `500 ${big ? 13 : 12}px Inter`; const w = P.g.measureText(t).width; for (const [X, Y] of [[x + 14, y - 16], [x - w - 14, y - 16], [x - w / 2, y + 24], [x - w / 2, y - 30], [x + 26, y + 6], [x - w - 26, y + 6]]) { const b = [X - 4, Y - 9, X + w + 4, Y + (n ? 24 : 9)]; if (b[0] < 4 || b[2] > W - 4 || got.some(q => b[0] < q[2] && b[2] > q[0] && b[1] < q[3] && b[3] > q[1])) continue; got.push(b); P.text(t, X, Y, { size: 13, weight: big ? 500 : 650, color: '--ink', halo: true });/* a town is heavier than a startup's name */ if (n) P.text(num(n), X, Y + 15, { size: 12, color: '--ink-3', halo: true }); return; } };
  P.g.globalAlpha = e; if (z < 5) { const n = new Map(), lit = S._lit; for (const s of SKY.stars) if (lit ? lit.has(s.n) : !s.extra && here(s)) n.set(s.metro, (n.get(s.metro) || 0) + 1); for (const m of [...D.metros].filter(m => m.lat && n.get(m.key) && m.key !== 'rest-of-texas').sort((a, b) => n.get(b.key) - n.get(a.key)).slice(0, small ? 7 : 40)) put(small && m.key === 'dfw' ? 'DFW' : m.name, n.get(m.key), m.lon, m.lat, true); }
  else { if (z > 24) for (const o of [...place().groups].sort((a, b) => b.n - a.n)) if (o.n >= 12 && o.r * stage.T.map.k > 24) { const [x, y] = mapXY(o.lon, o.lat), r = o.r * stage.T.map.k + 9, t = `${num(o.n)} known only to this ${['ZIP code', 'city', 'metro'][o.prec] || 'place'}`; P.g.font = '400 12px Inter'; const w = P.g.measureText(t).width, b = [x - w / 2 - 6, y + r + 3, x + w / 2 + 6, y + r + 21]; if (b[0] < 0 || b[2] > W || b[1] < 0 || b[3] > H || got.some(q => b[0] < q[2] && b[2] > q[0] && b[1] < q[3] && b[3] > q[1])) continue; got.push(b); P.text(t, x, y + r + 12, { align: 'center', color: '--ink-2', halo: true }); }
    for (const t of place().towns.slice(0, z > 20 ? 400 : 90)) put(t.name, 0, t.lon, t.lat, false); } P.g.globalAlpha = 1;
};
const discs = (e, P) => { const z = mapZoom(); if (z < 7) return; P.g.globalAlpha = e * Math.min(1, (z - 7) / 5); for (const o of place().groups) { if (o.n < 12) continue; const [x, y] = mapXY(o.lon, o.lat), r = o.r * stage.T.map.k + 9; if (x < -r || y < -r || x > stage.T.W + r || y > stage.T.H + r || r < 24) continue; P.g.strokeStyle = P.C('--line-strong'); P.g.lineWidth = 1; P.g.setLineDash([3, 4]); P.g.beginPath(); P.g.arc(x, y, r, 0, 7); P.g.stroke(); P.g.setLineDash([]); } P.g.globalAlpha = 1; };
// investors with a Texas metro stand under the horizon of their own metro, in ranks
function below() {
  if (S.f.subject !== 'investors' || S.lens !== 'sky') return []; const L = layout(FULL()), per = new Map(), T = stage.T, foot = py(LO) + (T.W < 700 ? 26 : 36), r = skyRect(T.W, T.H), out = [];
  for (const v of Q.rows) { const c = v.metro >= 0 && v.tx && L.byM.get(v.metro); if (!c) continue; const k = per.get(v.metro) || 0; per.set(v.metro, k + 1); const row = 3, col = Math.floor(k / row), side = col % 2 ? -1 : 1, x = r.l + (c.x - T.cam.u0) / (T.cam.u1 - T.cam.u0) * (r.r - r.l) + side * Math.ceil(col / 2) * 6, y = foot + 5 + (k % row) * 6; if (x < r.l || x > r.r) continue; out.push({ key: 'v' + v.id, kind: 'investor', id: v.id, name: v.name, x, y, r: 2.6, color: '--brand' }); } return out;
}
const outside = () => { const n = S.f.subject === 'investors' ? Q.rows.filter(v => !(v.tx && v.metro >= 0)).length : 0; return n; };
function scene(p, final) {
  const st = S, all = !filtered() && !st.pins.length, lit = !p.n ? new Set() : all ? null : starsOf(p.cos), pins = st.pins.map(id => ({ v: D.invById.get(id), cos: [...new Set(D.invById.get(id).links.map(l => l.co))].filter(c => c.label < 2 || st.f.conf === 'all') })), figs = []; S._lit = lit;
  let L = lit; if (pins.length) { const mine = starsOf(pins.flatMap(x => x.cos)); L = filtered() ? new Set([...lit].filter(n => mine.has(n))) : mine; if (filtered() && !L.size) L = mine; S._lit = L; }
  const ink = inks(L), c = st.at && SKY.byId.get(st.at), common = { full: FULL(), ink: ink?.of, interactive: true, tally: true, lit: L, faint: p.n ? (L && L.size < 40 ? .3 : .2) : st.declined ? .2 : .42, boost: L && L.size < 60 ? 1.6 : 1.15, tip: tipOf, picked: c && here(c) ? c : null, drop: blues() ? 22 : 0,
    onpick: s => s ? s.kind === 'investor' ? location.hash = `#/investor/${s.id}` : openAt(s.id) : closeAt(), onmetro: k => go({ zoom: k }), oncam: () => homeBtn(), onsize: () => {}, hide: s => !!L && s.extra && !L.has(s.n) };
  if (st.year) { const now = +(D.meta.as_of.slice(0, 4) + D.meta.as_of.slice(5, 7)), of = s => D.byId.get(s.id); Object.assign(common, { year: here, eq: eqOf, gone: s => !!of(s)?.status, b: s => { const l = of(s)?.last; return bright(l ? +(l.slice(0, 4) + l.slice(5, 7)) : 0, now); } }); }
  if (final && L) common.figures = () => { const list = pins.length ? pins.map((x, i) => ({ pts: x.cos.map(c => SKY.byId.get(c.id)).filter(s => s && L.has(s.n)), color: ['--brand', '--sage', '--violet'][i] })) : [{ pts: SKY.stars.filter(s => L.has(s.n)), color: '--flare' }]; S._drawn = list.map(f => f.pts.filter(s => eqOf(s) > 0 || f.all).length > 1 && (readable(f.pts, s => s.x1) || (pins.length > 0 && f.pts.length <= 40))); return list.filter((_, i) => S._drawn[i]); };
  S._month = 0; if (final && all && st.lens === 'sky' && !st.year && !st.at) common.figures = () => { const pts = month(), ok = pts.length > 2 && readable(pts, s => s.x1); S._month = ok ? pts.length : 0; return ok ? [{ pts, color: '--flare' }] : []; };
  if (st.lens === 'map') return { ...common, mode: 'map', rect: mapRect, geo: geoP.v, roads: roadsP?.v, at: s => place().at.get(s.id), get names() { return L && L.size <= 40 ? 18 : mapZoom() > 9 ? 14 : false; }, avoid: [phone() ? [0, 0, 206, 64] : [0, 0, 400, 62]], under: discs, over: mapNames, map: S._map || oneMetro() };
  return { ...common, mode: 'sky', rect: skyRect, extras: below, over: c && D.byId.has(st.at) ? trail(D.byId.get(st.at), c) : null, get avoid() { const z = phone() ? [0, 0, 206, 64] : [0, 0, 400, 62]; return c && c.x ? [z, [c.x - 48, 0, c.x + 8, stage.T.H]] : [z]; }, names: L && L.size <= 24 ? 24 : true, cam: S._cam || fullCam() };
}
// With nothing asked, the sky draws one figure: the startups with an equity round dated in the last 90 days of the record.
const filed = () => `SEC filings read to ${day(filed.at())}.`; filed.at = () => ALL.meta.formd_through;
const since = () => new Date(Date.parse(ALL.meta.as_of) - 90 * 864e5).toISOString().slice(0, 10);
const month = () => [...new Set(ALL.rounds.filter(r => r.kind === 'equity' && r.amount && r.date >= since() && r.date <= ALL.meta.as_of && r.co.label < 2).map(r => SKY.byId.get(r.co.id)))].filter(s => s && s.eq > 0);
// asked for one metro, the map opens on it
const oneMetro = () => { const m = S.f.metros?.length === 1 && !S.f.cities && D.metros.find(m => m.key === S.f.metros[0]); return m?.lat ? { x: m.lon, y: m.lat, k: base() * 9 } : null; }, base = () => { const r = mapRect(stage.T.W, stage.T.H); return Math.min((r.r - r.l) / 11.6, (r.b - r.t) / 10.9); };
const tipOf = s => s.kind === 'investor' ? (() => { const v = D.invById.get(s.id); return `<b>${esc(v.name)}</b><span>${esc(typeLabel[v.typeName] || 'Investor')}, ${plural(v.n_tx, 'startups')} tracked in Texas</span>`; })() : starTip(S.year && D.byId.has(s.id) ? (c => ({ ...s, eq: c.equity, round: c.rounds.length, gone: c.status > 0, status: c.statusName }))(D.byId.get(s.id)) : s) + (S.lens === 'map' && !D.byId.get(s.id)?.addr ? '<span>Place known only roughly</span>' : '');
const homeBtn = () => { const b = $('[data-home]'); if (!b) return; const T = stage.T; b.hidden = T.scene?.mode === 'map' ? Math.abs(T.map.k / mapHome().k - 1) < .05 : !T.cam || T.cam.u1 - T.cam.u0 > .98 && T.cam.v1 - T.cam.v0 > fullCam().v1 - fullCam().v0 - .1; if (T.scene?.mode === 'map' && T.map.k / mapHome().k > 5 && !roadsP) roads(); };
const roads = () => { roadsP = {}; fetch('geo/roads.json').then(r => r.json()).then(j => { const v = []; for (const f of j.features) for (const p of f.geometry.coordinates) { let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9; for (const [x, y] of p) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); } v.push({ x0, x1, y0, y1, p }); } roadsP.v = v; if (root && stage.T.scene?.mode === 'map') { stage.T.scene.roads = v; stage.redraw(); } }).catch(() => { roadsP = null; }); };
function camFor() {                 // the metro asked for fills the frame
  const T = stage.T; if (!S.zoom) return null; const m = D.metros.find(x => x.key === S.zoom), i = D.metros.indexOf(m); if (!m) return null; if (S.lens === 'map') return { x: m.lon, y: m.lat, k: 0, z: 9 };
  const c = layout(FULL()).byM.get(i); if (!c) return null; const w = c.hw * 2.7; return { u0: c.x - w / 2, u1: c.x + w / 2, v0: LO, v1: fullCam().v1 };
}
function caption() {
  $('[data-street]').hidden = S.lens !== 'map';
  const c = $('.cap'), bits = [], n = S._lit?.size || 0, ik = inks(S._lit); if (flat()) { c.innerHTML = ''; return; }
  if (S.pins.length) bits.push(S.pins.map((id, i) => `<span class="k" style="--c:var(${['--brand', '--sage', '--violet'][i]})">${esc(D.invById.get(id).name)}<button class="x" data-unpin="${id}" aria-label="Remove the figure of ${esc(D.invById.get(id).name)}">×</button></span>`).join('') + (S._drawn?.some(x => !x) ? 'Too many stars to draw as lines.' : ''));
  else if (S._drawn?.[0]) bits.push('Lines join the matches, not partners.');
  if (S.f.subject === 'investors' && S.lens === 'sky') { const o = outside(); bits.push(`Blue: investors under their Texas metro.${o ? ` ${num(o)} based elsewhere or unknown.` : ''}`); }
  if (ik) bits.push('By main industry: ' + ik.key.map(([l, k, col]) => `<span class="k" style="--c:var(${col})">${esc(l)} ${num(k)}</span>`).join('') + (ik.rest > 0 ? `<span class="k" style="--c:var(--steel)">Other or not classified ${num(ik.rest)}</span>` : ''));
  if (S.lens === 'map') { const un = [...(S._lit || SKY.stars.filter(s => !s.extra && here(s)).map(s => s.n))].filter(k => !D.byId.get(SKY.stars[k].id)?.addr).length; bits.push(`${num(un)} placed by ZIP or city, not address.`); }
  if (!bits.length) { if (S._month) bits.push(`Lines: <a href="#/explore?a.date=${since()}..&a.raised=any">raised in the last 90 days</a>, not partners.`); bits.push('Brighter: active recently. Ring: sold, listed or closed.'); if (S._month) bits.push(filed()); }
  else if (S.f.date?.from && !(S.f.date.to <= filed.at()) && Date.parse(ALL.meta.as_of) - Date.parse(S.f.date.from) < 366 * 864e5) bits.push(filed()); c.innerHTML = bits.join(' ');
}
async function draw(ms, play) {
  const me = ++seq, wide = $('.field'); clearTimeout(timer); root.dataset.lens = S.lens; $('.table').hidden = S.lens !== 'table'; $('.sizes').hidden = S.lens !== 'sizes'; wide.hidden = flat(); $('.nothing').hidden = true;
  if (flat()) { $('.result').classList.remove('wait'); request(); S.lens === 'table' ? table() : sized(); caption(); empty(); return; }
  if (S.lens === 'map') { await (geoP ||= (() => { const p = fetch('geo/texas.json').then(r => r.json()).then(v => (p.v = v)); return p; })()); if (me !== seq) return; }
  request(play ? 0 : 99); stage.mount(wide, S.lens === 'map' ? 'Map of Texas. Each point is a startup in the answer. Arrow keys move between stars, N goes to the next largest, Enter opens one, plus and minus zoom.' : 'The sky. Each point is a tracked startup: left to right are metros from west to east, higher has raised more equity. Lit stars are in the answer. Arrow keys move between stars, N goes to the next largest, Enter opens one, plus and minus zoom, 0 goes back to Texas.'); wide.classList.add('interactive');
  const steps = Q.steps, show = (p, final, t) => { const sc = scene(p, final), want = camFor(); if (want) { if (S.lens === 'map') { sc.map = { x: want.x, y: want.y, k: base() * want.z }; } else sc.cam = want; } stage.show(sc, t); };
  if (play && steps.length > 1 && !still()) {
    $('.result').classList.add('wait');
    for (let i = 0; i < steps.length; i++) { if (me !== seq || !root) return; request(i); show(steps[i], i === steps.length - 1, i ? 620 : ms); if (i < steps.length - 1) await new Promise(ok => { timer = setTimeout(ok, i ? 820 : 420); }); }
    if (me !== seq || !root) return; $('.result').classList.remove('wait'); caption(); empty(); homeBtn(); return;
  }
  $('.result').classList.remove('wait'); request(); const last = steps.at(-1), ghost = !last.n && steps.findLast(p => p.n); show(last, true, ms); if (ghost) { const g = starsOf(ghost.cos); stage.show({ ...stage.T.scene, lit: g, litFloor: .4, boost: 1, faint: .12, figures: null }, 0); S._lit = new Set(); } caption(); empty(); homeBtn();
}

// ---- the table ---------------------------------------------------------------------------------------
const last = c => c.rounds.filter(r => r.date).sort((a, b) => b.date.localeCompare(a.date))[0], names = is => is.map(i => D.investors[i]).filter(Boolean).map(v => `<a href="#/investor/${v.id}">${esc(v.name)}</a>`).join(', '), plain = is => is.map(i => D.investors[i]?.name).filter(Boolean).join('; ');
const money = (v, z = 'none known') => v ? usd(v) : `<span class="un">${z}</span>`, NOT = '<span class="un">not known</span>';
const inDates = c => { const w = S.f.date || {}; return sum(c.rounds.filter(r => r.kind === 'equity' && r.date && (!w.from || r.date >= w.from) && (!w.to || r.date <= w.to)), r => r.amount || 0); };       // what a startup raised in the dates asked for
const COLS = {
  startups: { name: ['Startup', c => `<button class="rowlink" data-at="${c.id}">${esc(c.name)}</button><span class="under">${esc(c.city || metroName(c.metroKey))}</span>`, c => c.name], metro: ['Metro', c => esc(metroName(c.metroKey)), c => metroName(c.metroKey)], ind: ['Industry', c => esc(c.inds.map(indName).join(', ')) || '<span class="un">not classified</span>', c => c.inds.map(indName).join('; ')], win: ['Equity in these dates', c => money(inDates(c)), c => inDates(c), 1], equity: ['Equity raised', c => money(c.equity), c => c.equity || 0, 1], last: ['Last dated fact', c => c.last ? day(c.last) : NOT, c => c.last || '', 1], status: ['Exit', c => STATUS[c.statusName], c => STATUS[c.statusName]], stage: ['Latest round', c => { const r = last(c); return r ? `${dateText(r)}${r.stage !== 'unstated' ? `, ${V.names.stages[r.stage] || r.stage}` : ''}` : '<span class="un">none found</span>'; }, c => last(c)?.date || ''], unstated: ['Kind not stated', c => money(sum(c.rounds.filter(r => r.kind === 'undisclosed'), r => r.amount), 'none'), c => sum(c.rounds.filter(r => r.kind === 'undisclosed'), r => r.amount), 1], awards: ['Public awards', c => money(c.grants, 'none found'), c => c.grants || 0, 1], backers: ['Investors on record', c => { const v = [...new Set(c.links.map(l => l.inv))]; return v.length ? v.map(x => `<a href="#/investor/${x.id}">${esc(x.name)}</a>`).join(', ') : '<span class="un">none on record</span>'; }, c => [...new Set(c.links.map(l => l.inv.name))].join('; ')], founded: ['Founded', c => c.founded || NOT, c => c.founded || 0, 1], seen: ['First seen', c => c.first_seen || NOT, c => c.first_seen || 0, 1], conf: ['Confidence', c => ({ VERIFIED: 'Verified', LIKELY: 'Likely', UNCONFIRMED: 'Unconfirmed' }[c.labelName]), c => c.label] },
  rounds: { name: ['Startup', r => `<button class="rowlink" data-at="${r.co.id}">${esc(r.co.name)}</button><span class="under">${esc(r.co.city || metroName(r.co.metroKey))}</span>`, r => r.co.name], amount: ['Amount', r => money(r.amount, 'not stated'), r => r.amount || 0, 1], date: ['Date', r => dateText(r), r => r.date || '', 1], kind: ['Kind', r => ({ undisclosed: 'Not stated', equity: 'Equity', debt: 'Debt', mixed: 'Mixed', grant: 'Grant' }[r.kind] || (t => t[0].toUpperCase() + t.slice(1))(kindLabel[r.kind] || r.kind)), r => r.kind], stage: ['Stage', r => r.stage !== 'unstated' ? esc(V.names.stages[r.stage] || r.stage) : '<span class="un">not stated</span>', r => r.stage], lead: ['Lead', r => names(r.leads) || '<span class="un">not named</span>', r => plain(r.leads)], who: ['Investors', r => names(r.investors) || '<span class="un">not named</span>', r => plain(r.investors)], source: ['Source', r => /^https?:/.test(r.url || '') ? `<a href="${esc(r.url)}" target="_blank" rel="noopener">${r.formd ? 'Form D' : 'Announcement'}</a>` : NOT, r => r.url || ''] },
  investors: { name: ['Investor', v => `<a class="rowlink" href="#/investor/${v.id}">${esc(v.name)}</a><span class="under">${esc(typeLabel[v.typeName] || 'Type not known')}</span>`, v => v.name], co: ['Startups in this answer', v => num(backs(v)), v => backs(v), 1], n: ['Tracked Texas startups', v => num(v.n_tx), v => v.n_tx, 1], place: ['Based in', v => esc([v.city, v.state].filter(Boolean).join(', ')) || (v.region !== 'Unknown' ? esc(v.region) : NOT), v => [v.city, v.state].filter(Boolean).join(', ')], led: ['Rounds led', v => num(D.rounds.filter(r => r.leads.includes(v.i)).length), v => D.rounds.filter(r => r.leads.includes(v.i)).length, 1] },
};
const START = { startups: ['name', 'metro', 'ind', 'equity', 'last', 'status'], rounds: ['name', 'amount', 'date', 'kind', 'stage', 'lead'], investors: ['name', 'co', 'n', 'place'] }, SMALL = { startups: ['name', 'equity'], rounds: ['name', 'amount', 'date'], investors: ['name', 'co'] };
let backMap = null; const backs = v => { if (backMap?.q !== Q) { backMap = { q: Q, m: new Map() }; const on = new Set(Q.cos); for (const c of on) for (const i of new Set(c.links.map(l => l.inv))) backMap.m.set(i, (backMap.m.get(i) || 0) + 1); } return backMap.m.get(v) || 0; };
const cols = () => { const all = COLS[S.f.subject], want = S.cols.filter(k => all[k]); return want.length ? ['name', ...want.filter(k => k !== 'name')] : S.f.subject === 'startups' && S.f.date ? phone() ? ['name', 'win', 'stage'] : ['name', 'ind', 'win', 'stage', 'equity'] : (phone() ? SMALL : innerWidth < 1100 ? { ...START, startups: ['name', 'ind', 'equity', 'last'], rounds: ['name', 'amount', 'date', 'lead'] } : START)[S.f.subject]; };
function sorted() {
  const all = COLS[S.f.subject], [k, dir] = S.sort.split('.'), use = all[k] ? k : S.f.order ? null : { startups: S.f.date ? 'win' : 'equity', rounds: 'date', investors: 'co' }[S.f.subject]; if (!use) return [Q.rows, null, 0];
  const v = all[use][2], d = dir ? (dir === 'a' ? 1 : -1) : all[use][3] ? -1 : 1, blank = x => x === '' || x === 0 || x == null; return [[...Q.rows].sort((a, b) => { const x = v(a), y = v(b); if (blank(x) !== blank(y)) return blank(x) ? 1 : -1; return d * (typeof x === 'number' ? x - y : String(x).localeCompare(String(y))); }), use, d];
}
function table() {
  const el = $('.table'), all = COLS[S.f.subject], ks = cols(), [rows, by, d] = sorted(); if (!rows.length) { el.innerHTML = ''; return; }
  el.innerHTML = `<table><thead><tr>${ks.map(k => `<th scope="col" class="${all[k][3] ? 'r' : ''}" aria-sort="${by === k ? (d > 0 ? 'ascending' : 'descending') : 'none'}"><button data-sort="${k}">${all[k][0]}${by === k ? `<i aria-hidden="true">${d > 0 ? '↑' : '↓'}</i>` : ''}</button></th>`).join('')}</tr></thead><tbody>${rows.slice(0, tblN).map(x => `<tr class="${coOf(S.f.subject, x).id === S.at ? 'on' : ''}">${ks.map(k => `<td class="${all[k][3] ? 'r' : ''}">${all[k][1](x)}</td>`).join('')}</tr>`).join('')}</tbody></table>${rows.length > tblN ? `<p class="more"><button class="btn" data-more>Show ${num(Math.min(200, rows.length - tblN))} more of ${num(rows.length)}</button></p>` : ''}`;
}
function csv() { const all = COLS[S.f.subject], ks = [...new Set([...cols(), ...Object.keys(all)])].filter(k => k !== 'win' || S.f.date); save(toText(S.f, V), [ks.map(k => all[k][0]), ...sorted()[0].map(x => ks.map(k => { const v = all[k][2](x); return v; }))]); }

// ---- round sizes: the rounds of this answer, lit among every tracked round of one stage, industry and period ------
const group = () => S.size ? readGroup(S.size) : groupFor(S.f, Q.equity);
function sizeOf(g) { const s = sizes(pool(g)), mine = new Set(Q.equity.filter(r => s.rows.includes(r))); return { s, mine }; }
let sizeN = 40;
function sized() {
  const el = $('.sizes'), g = !S.declined && Q.rows.length ? group() : null; if (S.declined || !Q.rows.length) { el.innerHTML = ''; return; }
  if (!g) { el.innerHTML = `<p class="lede">${Q.equity.length ? `None of the ${plural(Q.equity.length, 'equity rounds')} in this answer states its stage` : 'This answer holds no equity round with an amount and a date'}, so there is nothing to compare.</p>`; return; }
  const { s, mine } = sizeOf(g), W = Math.min(980, el.clientWidth - (phone() ? 32 : 80)), btn = (k, t) => `<button class="num" data-open="size-${k}">${t}</button>`, few = s.n < MIN, now = +D.meta.as_of.slice(0, 4), spans = new Map();
  spans.set(`${g.from}.${g.to}`, period(g).replace(/^from |^in /, '')); if (S.f.date) { const d = groupFor(S.f, Q.equity); if (d) spans.set(`${d.from}.${d.to}`, period(d).replace(/^from |^in /, '')); } for (let y = now - 1; y >= 2011; y--) { const a = around(y), k = `${a.from}.${a.to}`; if (!spans.has(k)) spans.set(k, `${y - 1} to ${y + 1}`); }
  const sel = (n, l, opts, cur) => `<select data-size="${n}" aria-label="${l}">${opts.map(([k, t]) => `<option value="${esc(k)}" ${k === cur ? 'selected' : ''}>${esc(t)}</option>`).join('')}</select>`;
  const list = (few ? s.rows : s.rows.filter(r => mine.has(r))).slice().reverse(), srcs = r => /^https?:/.test(r.url || '') ? `<a href="${esc(r.url)}" target="_blank" rel="noopener">source</a>` : '';
  el.innerHTML = `<p class="pickline">${sel('stage', 'Stage', D.stages.filter(x => !['unstated', 'other'].includes(x.key)).map(x => [x.key, x.label]), g.stage)} rounds in ${sel('ind', 'Industry', [['any', 'any industry'], ...D.industries.filter(i => i.key !== 'other').map(i => [i.key, i.label])], g.ind)} dated ${sel('span', 'Period', [...spans], `${g.from}.${g.to}`)}</p>
    <p class="lede">${!s.n ? 'No tracked round fits this.' : few ? `${btn('all', plural(s.n, 'rounds'))}: too few to compare.` : `Median${S.f.metros || S.f.cities || S.f.words || S.f.backed || S.f.led ? ' across Texas' : ''} ${btn('median', usd(s.median))}. Middle half ${btn('half', `${usd(s.q1)} to ${usd(s.q3)}`)}. ${btn('all', plural(s.n, 'rounds'))}${mine.size && mine.size < s.n ? `, ${btn('mine', num(mine.size))} in this answer` : ''}.`}</p>
    ${few ? '' : `<figure>${strip(s, { w: W, lit: r => mine.has(r), pick: true })}</figure>`}
    ${list.length ? `<ol class="slist">${list.slice(0, sizeN).map(r => `<li class="${r.co.id === S.at ? 'on' : ''}"><button class="rowlink" data-at="${r.co.id}">${esc(r.co.name)}</button><span>${dateText(r)}</span><em>${few && mine.has(r) && Q.steps.length > 1 ? 'in this answer ' : ''}${srcs(r)}</em><b>${usd(r.amount)}</b></li>`).join('')}</ol>${list.length > sizeN ? `<p class="more"><button class="btn" data-moresize>Show ${num(Math.min(100, list.length - sizeN))} more of ${num(list.length)}</button></p>` : ''}` : ''}`;
  el.onchange = e => { const k = e.target.dataset.size; if (!k) return; const n = { ...g }; if (k === 'span') [n.from, n.to] = e.target.value.split('.'); else n[k] = e.target.value; sizeN = 40; go({ size: groupKey(n) }, true); requestAnimationFrame(() => root?.querySelector(`[data-size="${k}"]`)?.focus()); };
}

// On a phone the panel covers the lower sky: lift the sky until the chosen star shows above it.
function lift() {
  const f = $('.field'), p = $('.card'), st = S.at && SKY.byId.get(S.at); if (!f) return; let dy = 0;
  if (st && phone() && !p.hidden && !flat()) { const free = $('.stagewrap').clientHeight - p.offsetHeight; if (st.y1 > free - 28) dy = st.y1 - free * .55; }
  f.style.transform = dy ? `translateY(${-Math.round(dy)}px)` : '';
}
// ---- one startup, beside the lens --------------------------------------------------------------------
const site = u => /^https?:/.test(u || '') ? u : '';
async function panel(brief) {
  const p = $('.card'), c = S.at && D.byId.get(S.at); p.hidden = !c && !S.pins.length; root.classList.toggle('carded', !p.hidden); if (p.hidden) return;
  if (!c) { p.innerHTML = pinsHtml(); return; }
  const put = () => { p.innerHTML = cardHtml(c, SRC, { as_of: D.meta.as_of, note: filtered() && !Q.cos.includes(c) ? '<p class="soft">Not in the current answer.</p>' : '', backer: v => v.n_tx > 1 ? `<button class="plain" data-pin="${v.id}" aria-pressed="${S.pins.includes(v.id)}">${S.pins.includes(v.id) ? 'hide figure' : `draw its ${num(v.n_tx)}`}</button>` : '' }); };
  put(); if (brief) return; if (!SRC) sources().then(v => { SRC = v; if (root && S.at === c.id) { const f = document.activeElement === p.querySelector('h2'); put(); desc(); if (f) p.querySelector('h2').focus({ preventScroll: true }); } });
  let text = ''; const desc = () => { const e = p.querySelector('.desc'); if (text && e) { e.textContent = text; e.hidden = false; lift(); } };
  const d = await detail('company', c.id).catch(() => null); if (d?.description && S.at === c.id) { const t = d.description.replace(/\s+/g, ' ').trim(); text = t.length > 220 ? t.slice(0, t.lastIndexOf(' ', 220)) + ' …' : t; desc(); }
}
function pinsHtml() { return `<button class="close" data-unpin="all" aria-label="Close">×</button>${S.pins.map(id => { const v = D.invById.get(id), cs = [...new Set(v.links.map(l => l.co))].sort((a, b) => b.equity - a.equity); return `<h2 tabindex="-1">${esc(v.name)}</h2><p class="where">${plural(cs.length, 'startups')}</p><ol class="rounds two">${cs.slice(0, 12).map(c => `<li><button class="rowlink" data-at="${c.id}">${esc(c.name)}</button><b>${c.equity ? usd(c.equity) : ''}</b></li>`).join('')}</ol><p class="acts"><a class="btn" href="#/investor/${id}">Open the dossier</a></p>`; }).join('')}`; }

// ---- editing a part ----------------------------------------------------------------------------------
function openEditor(k, anchor) {
  if (!dlg) { dlg = document.createElement('dialog'); dlg.className = 'editor'; document.body.append(dlg); dlg.addEventListener('mousedown', e => { if (e.target === dlg) dlg.close(); }); dlg.addEventListener('close', () => { const b = root?.querySelector(`.part[data-k="${CSS.escape(editing || '')}"]`); editing = null; b?.focus(); }); }
  editing = k; const box = document.createElement('div'); dlg.replaceChildren(box); const label = p => dlg.setAttribute('aria-label', p);
  if (k === 'finding') { box.innerHTML = `<h3>The finding</h3><p>${esc(Q.finding.finding)}</p><p><a href="#/insights/${encodeURIComponent(Q.finding.id)}">Evidence</a></p><div class="efoot"><button class="plain" data-nofind>Clear</button></div>`; box.onclick = e => { if (e.target.closest('[data-nofind]')) { dlg.close(); go({ finding: null }); } else if (e.target.closest('a')) dlg.close(); }; }
  else if (k === 'cols') { const all = COLS[S.f.subject], on = cols(); box.innerHTML = `<h3>Columns</h3><div class="elist two">${Object.keys(all).filter(c => c !== 'name' && (c !== 'win' || S.f.date)).map(c => `<label><input type="checkbox" value="${c}" ${on.includes(c) ? 'checked' : ''}><span>${all[c][0]}</span></label>`).join('')}</div>`; box.onchange = () => { const v = [...box.querySelectorAll('input:checked')].map(i => i.value); go({ cols: v.length ? v : ['name'] }, true); }; }
  else edit(box, k, S.f, V, D, (n, next) => {
    const cur = box.dataset.k || k, stay = next || (['metros', 'inds', 'stages', 'status', 'types', 'kinds', 'inv', 'backed', 'led', 'cities'].includes(cur) && n[cur] != null); S.quietNext = true; setF(n); editing = next || cur; if (!stay) return dlg.close();
    if (next || ['backed', 'led', 'cities'].includes(cur)) setTimeout(() => { if (!dlg.open) return; if (next && ['noEquity', 'movedIn', 'noAwards'].includes(next)) return dlg.close(); openEditor(next || cur, null); dlg.querySelector('.efind, input')?.focus(); }, 60);
  });
  label(box.querySelector('h3')?.textContent || 'Edit'); if (!dlg.open) { const r = anchor?.getBoundingClientRect(); dlg.showModal(); if (r && !phone()) { dlg.style.left = Math.max(12, Math.min(r.left, innerWidth - dlg.offsetWidth - 12)) + 'px'; dlg.style.top = Math.min(r.bottom + 10, innerHeight - 200) + 'px'; dlg.style.maxHeight = `calc(100dvh - ${Math.min(r.bottom + 22, innerHeight - 188)}px)`; } else dlg.removeAttribute('style'); }
}
const stageOf = r => r.stage !== 'unstated' && (V.names.stages[r.stage] || r.stage);
const coItems = cs => [...cs].sort((a, b) => b.equity - a.equity).map(c => ({ name: c.name, href: `#/startup/${c.id}`, meta: [c.city, indName(c.inds[0])].filter(Boolean).join(', '), amount: c.equity ? usd(c.equity) : 'no equity round found', n: c.equity || 0 }));
const roundItems = rs => [...rs].sort((a, b) => (b.amount || 0) - (a.amount || 0) || (b.date || '').localeCompare(a.date || '')).map(r => ({ name: r.co.name, href: `#/startup/${r.co.id}`, meta: [dateText(r), stageOf(r), r.kind === 'undisclosed' ? 'kind not stated' : r.kind !== 'equity' && r.kind].filter(Boolean).join(', '), amount: r.amount ? usd(r.amount) : 'not stated', n: r.amount ?? null, url: r.url, rk: r.date ? `${r.co.id}|${r.date}` : null }));
const recs = { rows: () => S.f.subject === 'rounds' ? ['Rounds in this answer', roundItems(Q.rows), 'Largest first; rounds with no stated amount come last.'] : S.f.subject === 'investors' ? ['Investors in this answer', Q.rows.map(v => ({ name: v.name, href: `#/investor/${v.id}`, meta: [typeLabel[v.typeName], v.city].filter(Boolean).join(', '), amount: plural(v.n_tx, 'startups'), n: v.n_tx })), ''] : ['Startups in this answer', coItems(Q.cos), 'Most equity first.'], cos: () => ['Startups in this answer', coItems(Q.cos), 'Most equity first.'], eq: () => { const un = sum(Q.unstated, r => r.amount); return ['Equity rounds in this answer', roundItems(Q.equity), `Dated equity rounds with a stated amount.${un ? ` ${usd(un)} more is of a kind no source states, and is not counted.` : ''}`]; }, un: () => ['Rounds whose kind is not stated', roundItems(Q.unstated), 'The source does not say equity, debt or grant, so these are in no equity total.'] };
function showRec() {
  const k = S.rec; if (!k) return shut();
  if (k.startsWith('card-')) { const c = S.at && D.byId.get(S.at), got = c && cardRecords(c, k.slice(5)); return got ? records(got[0], got[1], got[2], { key: k }) : shut(); }
  if (k.startsWith('size-')) { const g = S.lens === 'sizes' && !S.declined && group(), z = g && sizeOf(g); if (!z?.s.n) return shut(); if (k === 'size-mine') return records('Rounds of this answer in the comparison', groupName(g), z.s.rows.filter(r => z.mine.has(r)).reverse().map(r => benchItem(r)), { key: k, note: 'Largest first.' }); const [t, items, note, groups] = benchRecords(k.slice(5), g, z.s); return records(t, when(), items, { key: k, note, groups }); }
  if (!recs[k] || S.declined) return shut(); const [title, items, note] = recs[k](); if (!items.length) return shut(); records(title, when(), items, { key: k, note });
}

// The record at a moment. The sky, the counts, the table and every list are read from what was dated by then; the
// moment is in the address. A play step or a drag draws a light frame; when it stops, the full one is drawn.
let clock = 0, playing = false, steps = [];
const ICON = { play: '<path d="M7 4.5v15l12-7.5z"/>', pause: '<path d="M8 5v14M16 5v14"/>', x: '<path d="M6 6l12 12M18 6L6 18"/>' }, icon = k => `<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">${ICON[k]}</svg>`;
const stand = k => { S.year = k; D = then(k); countFrom(D); };
const moment = k => k ? day(dateOf(k)) : 'Today';
function years(open, play) {
  const bar = $('.years'); clearTimeout(clock); playing = false; yearsOpen = !!open; bar.hidden = !open; if (!open) return; steps = moments();
  bar.innerHTML = `<button data-go></button><input type="range" min="0" max="${steps.length - 1}" aria-label="Records dated by" title="Records dated by this day"><output></output><button data-stop aria-label="Back to today">${icon('x')}</button>`;
  const inp = bar.querySelector('input'), out = bar.querySelector('output'), last = steps.length - 1, to = i => Math.max(0, Math.min(last, i));
  const face = () => { const b = bar.querySelector('[data-go]'); if (b.dataset.on !== String(playing)) { b.dataset.on = playing; b.innerHTML = icon(playing ? 'pause' : 'play'); b.setAttribute('aria-label', playing ? 'Pause' : 'Play'); } }, say = () => { const t = moment(steps[+inp.value]); out.textContent = t; inp.setAttribute('aria-valuetext', t); };
  const put = (i, ms) => { inp.value = i; stand(steps[i]); say(); Object.assign(Q, answer(S)); request(); result(); if (S.at) panel(true); if (flat()) S.lens === 'table' ? table() : sized(); else { const sc = { ...scene(Q.steps.at(-1), false), quick: true, names: false, cam: stage.T.cam }; if (S.lens === 'map') sc.map = stage.T.map; stage.show(sc, ms); } };
  const rest = () => { clearTimeout(clock); playing = false; face(); history.replaceState(null, '', url({ ...S, rec: '' })); if (!flat()) { const sc = scene(Q.steps.at(-1), true); sc.cam = stage.T.cam; if (S.lens === 'map') sc.map = stage.T.map; stage.show(sc, 0); } if (S.at) panel(); caption(); empty(); };
  const tick = () => { if (!root || !playing) return; const i = +inp.value; if (i >= last) return rest(); put(i + 1, 390); clock = setTimeout(tick, still() ? 700 : 400); };
  const run = () => { playing = true; face(); if (+inp.value >= last) { put(0, 390); clock = setTimeout(tick, 500); } else tick(); };
  years.pause = () => { if (playing) rest(); };
  inp.oninput = () => { clearTimeout(clock); playing = false; face(); put(+inp.value, 140); clock = setTimeout(rest, 260); };
  inp.onkeydown = e => { if (e.key === ' ') { e.preventDefault(); playing ? rest() : run(); } else if (e.key === 'PageUp' || e.key === 'PageDown') { e.preventDefault(); inp.value = to(+inp.value + (e.key === 'PageUp' ? 4 : -4)); inp.oninput(); } };
  bar.onclick = e => { if (e.target.closest('[data-stop]')) { today(); $('[data-play]')?.focus(); } else if (e.target.closest('[data-go]')) playing ? rest() : run(); };
  inp.value = steps.indexOf(S.year); face(); say(); if (play) { result(); run(); inp.focus({ preventScroll: true }); }
}
function today() { years(false); if (location.hash.includes('year=')) return go({ year: '' }, true); stand(''); Object.assign(Q, answer(S)); request(); result(); panel(); draw(500); }
function click(e) {
  const t = e.target.closest('button, a, circle[data-at]'); if (!t || t.tagName === 'A' && !t.dataset.at) return; const d = t.dataset;
  if (d.k) openEditor(d.k, t); else if ('clear' in d) go({ f: { subject: S.f.subject }, text: '', finding: null, zoom: null, size: '', at: null });
  else if (d.lens) go({ lens: d.lens }); else if ('ink' in d) go({ ink: !S.ink }); else if ('play' in d) { yearsOpen ? today() : years(true, !still()); } else if (d.at) openAt(d.at); else if ('shut' in d) closeAt(); else if (d.card) openRec('card-' + d.card); else if (d.pin) go({ pins: S.pins.includes(d.pin) ? S.pins.filter(i => i !== d.pin) : [...S.pins, d.pin].slice(-3) }); else if (d.unpin) go({ pins: d.unpin === 'all' ? [] : S.pins.filter(i => i !== d.unpin) });
  else if (d.open) openRec(d.open); else if ('cols' in d) openEditor('cols', t); else if ('csv' in d) csv(); else if ('more' in d) { tblN += 200; table(); } else if ('moresize' in d) { sizeN += 100; sized(); } else if (d.sort) { const [k, dir] = S.sort.split('.'), num1 = COLS[S.f.subject][d.sort][3]; const cur = sorted(); go({ sort: `${d.sort}.${cur[1] === d.sort ? (cur[2] > 0 ? 'd' : 'a') : num1 ? 'd' : 'a'}` }, true); }
  else if (d.without === 'finding') go({ finding: null }); else if (d.without) { const f = { ...S.f }; delete f[d.without]; setF(f); } else if ('home' in d) { S._cam = null; if (S.zoom) go({ zoom: null }); else stage.home(); } else if (d.z) { const T = stage.T, k = d.z === 'in' ? 1.7 : 1 / 1.7; if (T.scene.mode === 'map') stage.zoomTo({ ...T.map, k: Math.max(mapHome().k * .8, T.map.k * k) }, 350); else { const c = T.cam, u = (c.u0 + c.u1) / 2, v = (c.v0 + c.v1) / 2, a = Math.min(1, (c.u1 - c.u0) / k) / 2, f = fullCam(), b = Math.min(f.v1 - f.v0, (c.v1 - c.v0) / k) / 2; stage.zoomTo({ u0: u - a, u1: u + a, v0: v - b, v1: v + b }, 350); } setTimeout(homeBtn, 400); }
  else if (d.alt) { const [k, v, k2, v2] = d.alt.split('|'), f = structuredClone(S.f); f[k] = f[k].filter(x => x !== v); if (!f[k].length) delete f[k]; f[k2] = [...(f[k2] || []), v2]; setF(f); }
}
const sayAll = () => Q.steps.map(p => p.text).join(' '), when = () => sayAll() + (S.year ? `, dated by ${moment(S.year)}` : '');
function keys(e) { if (!root || e.metaKey || e.ctrlKey || e.altKey || /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName) || document.querySelector('dialog[open]')) return; const l = { 1: 'sky', 2: 'map', 3: 'table', 4: 'sizes' }[e.key]; if (l) go({ lens: l }); else if (e.key === 'Escape' && S.at) closeAt(); else if (e.key === 'Escape' && S.pins.length) go({ pins: [] }); }

async function load(q) { S = read(q); stand(S.year); Q = { finding: null }; if (S.finding) { const ins = await loadInsights(); Q.finding = ins.insights.find(x => x.id === S.finding) || null; if (!Q.finding) S.finding = null; } Object.assign(Q, answer(S)); if (S.declined) { const p = Q.steps[0]; Object.assign(Q, { steps: [{ ...p, rows: [], cos: [], n: 0 }], rows: [], cos: [], equity: [], unstated: [] }); } }
export async function render(main, id, q) {
  await loadSky(); V ||= vocabulary(ALL); tblN = 100; sizeN = 40;
  main.innerHTML = `<section class="explore"><h1 class="sr">Tracked Texas startups</h1><header class="bar"><div class="request" role="group" aria-label="Filters"></div><div class="lensbox"></div></header><div class="now"><div class="result" hidden></div><div class="years" hidden></div></div><div class="stagewrap"><div class="field"></div><div class="table" hidden></div><div class="sizes" hidden></div><div class="nothing" hidden></div><div class="zoomer"><button data-z="in" aria-label="Zoom in">+</button><button data-z="out" aria-label="Zoom out">−</button><button data-home hidden>All of Texas</button><span class="inks"></span></div><aside class="card" hidden aria-label="Selected"></aside></div><footer class="under-stage"><p class="cap" aria-live="polite"></p><nav aria-label="Other ways to read these records">${[['industries', 'Industries'], ['metros', 'Metros'], ['map', 'Street addresses'], ['watch', 'Watchlist']].map(([k, l]) => `<a href="#/${k}" ${k === 'map' ? 'data-street' : ''}>${l}</a>`).join('')}</nav></footer></section>`; root = main.firstElementChild;
  root.onclick = click; root.addEventListener('pointerdown', e => { if (playing && !e.target.closest('.years')) years.pause(); });
  document.addEventListener('keydown', keys); pushedAt = false; yearsOpen = false; await load(q); result(); panel(); await draw(0, (!!S.text && !S.declined) || S.finding); if (!root) return; lift(); if (S.year) { yearsOpen = true; result(); years(true); } showRec();
}
export async function update(main, id, q) {
  const was = S; if (was && bare(url(was)) === bare(url(read(q)))) { S.rec = q.get('rec') || ''; return showRec(); }           // only a list opened or closed
  const cam = stage.T.cam && was?.lens === 'sky' ? { ...stage.T.cam } : was?._cam, map = stage.T.map && was?.lens === 'map' ? { ...stage.T.map } : was?._map; clearTimeout(clock); playing = false; await load(q); if (!root) return; if (!S.at) pushedAt = false; S._cam = was.zoom && !S.zoom ? null : cam; S._map = (was.zoom && !S.zoom) || String(was.f.metros) !== String(S.f.metros) ? null : map; tblN = S.lens === was.lens ? tblN : 100;
  if (was.lens !== S.lens) sizeN = 40; const same = JSON.stringify(was.f) === JSON.stringify(S.f) && was.finding === S.finding; tip(null); result(); panel(); await draw(was.lens !== S.lens ? 1000 : same ? 500 : 750, !same && !was.quietNext && !!S.text && !S.declined); if (!root) return; lift();
  years(!!S.year); showRec();
  if (S.at && S.at !== was.at && !dlg?.open) $('.card h2')?.focus({ preventScroll: true });
  else if (was.at && !S.at && (document.activeElement === document.body || !document.activeElement || $('.card').contains(document.activeElement))) { const st = SKY.byId.get(was.at); if (!flat() && stage.canvas) { stage.canvas.focus({ preventScroll: true }); if (st) { stage.T.focus = st; stage.redraw(); } } else root.querySelector(`[data-at="${CSS.escape(was.at)}"]`)?.focus({ preventScroll: true }); }
}
export function leave() { document.removeEventListener('keydown', keys); clearTimeout(clock); playing = yearsOpen = false; D = ALL; countFrom(ALL); shut(); clearTimeout(timer); seq++; dlg?.open && dlg.close(); root = null; stage.leave(); }
