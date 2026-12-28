// Shell: router, filter bar, search, theme.
import { CONF, D, F, HASH, REPO, esc, filterParams, filtersOn, href, inYears, indName, invalidate, load, metroName, num, readFilters, sel, day, stageName, typeLabel } from './core.js';
import { closeLedger, icon } from './ui.js';
import { palette } from './palette.js';

const $ = s => document.querySelector(s);
const VIEWS = [['map', 'Live map'], ['flow', 'Capital flow'], ['investors', 'Investors'], ['startups', 'Startups'], ['network', 'Network'], ['industries', 'Industries'], ['metros', 'Metro face-off'], ['momentum', 'Momentum'], ['pulse', 'The Pulse'], ['stories', 'Stories'], null, ['coverage', 'Coverage'], ['about', 'About']];
const LAYOUTS = [['horizon', 'Horizon'], ['console', 'Console'], ['atlas', 'Atlas']];
const PRIMARY = ['map', 'flow', 'investors', 'startups']; // the phone bar shows these; the rest sit behind More
const FILE = { map: 'home', startup: 'profile', investor: 'profile', startups: 'directory', investors: 'directory', story: 'stories' };
const NAV = { startup: 'startups', investor: 'investors', story: 'stories' };
let current = null, token = 0;

function setLayout(name, go = true) {
  if (!LAYOUTS.some(l => l[0] === name)) name = 'horizon';
  document.body.dataset.layout = name;
  try { localStorage.setItem('caprock-layout', name); } catch { /* sandboxed or private */ }
  document.querySelectorAll('[data-layout-pick]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.layoutPick === name)));
  $('#layout-select').value = name;
  if (!go) return;
  if (HASH().path.split('/')[0] === 'map') { current?.mod.leave?.(); current = null; route(); } else location.hash = href('map');
}
function toggleTheme() { $('#theme').click(); }
function rail(active) {
  openMore(false);
  $('#rail').innerHTML = VIEWS.map(v => v ? `<a href="${href(v[0])}" class="${PRIMARY.includes(v[0]) ? '' : 'sec'}" ${v[0] === active ? 'aria-current="page"' : ''}><svg viewBox="0 0 20 20" aria-hidden="true">${icon[v[0]]}</svg>${v[1]}</a>` : '<div class="sep"></div>').join('')
    + `<button class="more ${PRIMARY.includes(active) ? '' : 'here'}" aria-expanded="false" aria-controls="rail"><svg viewBox="0 0 20 20" aria-hidden="true"><path d="M4 10h.01M10 10h.01M16 10h.01"/></svg><span>More</span></button>`;
}
function openMore(open) {
  const r = $('#rail'), b = r.querySelector('.more'); r.classList.toggle('open', open);
  if (b) { b.setAttribute('aria-expanded', String(open)); b.querySelector('span').textContent = open ? 'Close' : 'More'; }
}
$('#rail').onclick = e => { if (e.target.closest('.more')) openMore(!$('#rail').classList.contains('open')); else if (e.target.closest('a')) openMore(false); };
document.addEventListener('keydown', e => { if (e.key === 'Escape' && $('#rail').classList.contains('open')) { openMore(false); $('#rail .more').focus(); } });
document.addEventListener('pointerdown', e => { if (!e.target.closest('#rail')) openMore(false); });
async function route() {
  const { path, q } = HASH(); const [view, id] = path.split('/'); const me = ++token;
  readFilters(q); invalidate();
  document.body.classList.toggle('embed', q.get('embed') === '1');
  document.body.dataset.view = NAV[view] || view || 'map';
  const known = VIEWS.some(v => v && v[0] === view) || NAV[view];
  const name = known ? view : 'map';
  rail(NAV[name] || name); filterBar(NAV[name] || name);
  const key = name + '/' + (id || '');
  const mod = await import(`./views/${FILE[name] || name}.js`);
  if (me !== token) return;
  const main = $('#main');
  if (current?.key === key && current.mod.update) { current.mod.update(main, id, q); return; }
  current?.mod.leave?.(); closeLedger();
  const same = current?.key === key, y = main.scrollTop;
  current = { key, mod }; main.innerHTML = ''; main.className = 'v-' + name;
  document.title = `${VIEWS.find(v => v && v[0] === (NAV[name] || name))[1]} · Caprock`;
  await mod.render(main, id, q);
  main.scrollTop = same ? y : 0;
  const only = q.get('chart'); if (only) { const c = document.getElementById('chart-' + only); if (c) { main.replaceChildren(c); c.classList.add('solo'); } }
}
export function setFilters(change) {
  change(F); const { path, q } = HASH(); const extra = {};
  for (const [k, v] of q) if (!['y', 'm', 'i', 's', 'v', 'c', 'embed'].includes(k)) extra[k] = v;
  history.replaceState(null, '', href(path, extra)); route();
}
window.wc = { setFilters }; window.__wc = { invalidate, sel };

// ---- filter bar ------------------------------------------------------------------------------------
let openPop = null;
const noFilters = new Set(['stories', 'coverage', 'about', 'momentum']);
function filterBar(view) {
  const bar = $('#filters'); bar.classList.toggle('none', noFilters.has(view)); $('#filters-toggle').hidden = noFilters.has(view);
  if (noFilters.has(view)) { bar.innerHTML = ''; return; }
  const nm = (set, f, none) => set.size === 0 ? none : set.size === 1 ? f([...set][0]) : `${set.size} chosen`;
  const chips = [
    ['y', 'Years', `${F.y0} to ${F.y1}`, F.y0 !== D.minYear || F.y1 !== D.maxYear], ['m', 'Metro', nm(F.metros, metroName, 'any'), F.metros.size],
    ['i', 'Industry', nm(F.inds, k => D.industries.find(x => x.key === k)?.label, 'any'), F.inds.size], ['s', 'Stage', nm(F.stages, stageName, 'any'), F.stages.size],
    ['v', 'Investor', F.investor ? D.invById.get(F.investor).name : 'any', !!F.investor], ['c', 'Confidence', CONF[F.conf], F.conf !== 'std']];
  bar.innerHTML = chips.map(([k, l, v, on]) => `<div class="f"><button class="chip ${on ? 'on' : ''}" data-f="${k}" aria-expanded="false">${l} <span class="v">${esc(v)}</span><span class="caret"></span></button></div>`).join('')
    + (filtersOn() ? '<button class="linkbtn" data-clear>Clear filters</button>' : '') + `<span class="spacer"></span><span class="asof">Data as of ${day(D.meta.as_of)}</span>`;
  if (openPop) { const b = bar.querySelector(`[data-f="${openPop}"]`); if (b) pop(b, openPop); }
}
function counts(kind) {
  const base = D.companies.filter(c => F.conf === 'all' || (F.conf === 'verified' ? c.label === 0 : c.label < 2)); const m = new Map();
  base.forEach(c => (kind === 'm' ? [c.metroKey] : c.inds.map(i => D.industries[i].key)).forEach(k => m.set(k, (m.get(k) || 0) + 1))); return m;
}
function pop(btn, k) {
  const box = document.createElement('div'); box.className = 'pop'; btn.setAttribute('aria-expanded', 'true'); openPop = k;
  const checks = (items, set, n) => items.map(x => `<label><input type="checkbox" value="${x.key}" ${set.has(x.key) ? 'checked' : ''}>${esc(x.label || x.name)}<span class="n">${n ? num(n.get(x.key) || 0) : ''}</span></label>`).join('');
  if (k === 'y') {
    const opt = s => Array.from({ length: D.maxYear - D.minYear + 1 }, (_, i) => D.minYear + i).map(y => `<option ${y === s ? 'selected' : ''}>${y}</option>`).join('');
    box.innerHTML = `<div class="row"><label>From <select data-y="0">${opt(F.y0)}</select></label><label>to <select data-y="1">${opt(F.y1)}</select></label></div><div class="hint">Money and exits count when dated in these years. Startups count when they were first seen by the last year and have a dated fact in or after the first. Undated records count only for the full span.</div>`;
    box.onchange = e => { const v = +e.target.value; setFilters(f => { if (e.target.dataset.y === '0') { f.y0 = v; f.y1 = Math.max(v, f.y1); } else { f.y1 = v; f.y0 = Math.min(v, f.y0); } }); };
  } else if (k === 'c') {
    box.innerHTML = Object.entries(CONF).map(([key, l]) => `<label><input type="radio" name="conf" value="${key}" ${F.conf === key ? 'checked' : ''}>${l}</label>`).join('') + '<div class="hint">Verified: two independent kinds of source place the HQ in Texas. Likely: one does. Unconfirmed records stay out of every total unless you include them here.</div>';
    box.onchange = e => setFilters(f => { f.conf = e.target.value; });
  } else if (k === 'v') {
    box.innerHTML = `<div class="row"><input type="text" placeholder="Type an investor’s name" aria-label="Investor name" style="width:100%"></div><div data-list></div>`;
    const list = box.querySelector('[data-list]'), inp = box.querySelector('input');
    const draw = () => { const t = inp.value.trim().toLowerCase(); const hits = D.investors.filter(v => v.n_tx && (!t || v.name.toLowerCase().includes(t))).sort((a, b) => b.n_tx - a.n_tx).slice(0, 12); list.innerHTML = (F.investor ? '<label><input type="radio" name="inv" value="">Any investor</label>' : '') + hits.map(v => `<label><input type="radio" name="inv" value="${esc(v.id)}" ${F.investor === v.id ? 'checked' : ''}>${esc(v.name)}<span class="n">${v.n_tx}</span></label>`).join(''); };
    inp.oninput = draw; list.onchange = e => setFilters(f => { f.investor = e.target.value || null; }); draw(); setTimeout(() => inp.focus());
  } else {
    const [items, set] = k === 'm' ? [D.metros, F.metros] : k === 'i' ? [D.industries, F.inds] : [D.stages, F.stages];
    box.innerHTML = (k === 's' ? '<div class="hint">Stage comes only from what a source says. Most Form D raises state none, so a stage filter leaves them out.</div>' : '') + checks(items, set, k === 's' ? null : counts(k));
    box.onchange = e => setFilters(() => { e.target.checked ? set.add(e.target.value) : set.delete(e.target.value); });
  }
  btn.after(box);
}
const closePop = () => { openPop = null; document.querySelectorAll('.pop').forEach(p => { p.previousElementSibling?.setAttribute('aria-expanded', 'false'); p.remove(); }); };
document.addEventListener('click', e => {
  const c = e.target.closest('[data-f]'); if (c) { const was = openPop; closePop(); if (was !== c.dataset.f) pop(c, c.dataset.f); return; }
  if (e.target.closest('[data-clear]')) { closePop(); setFilters(f => { f.y0 = D.minYear; f.y1 = D.maxYear; f.metros.clear(); f.inds.clear(); f.stages.clear(); f.investor = null; f.conf = 'std'; }); return; }
  if (openPop && !e.target.closest('.pop') && e.target.isConnected) closePop();
});
$('#filters-toggle').onclick = e => { const o = $('#filters').classList.toggle('open'); e.currentTarget.setAttribute('aria-expanded', o); };
$('#scrim').onclick = closeLedger;

// ---- search ----------------------------------------------------------------------------------------
const q = $('#q'), list = $('#q-results'); let hits = [], at = -1;
function search() {
  const t = q.value.trim().toLowerCase(); if (t.length < 2) { list.hidden = true; q.setAttribute('aria-expanded', 'false'); return; }
  const rank = n => { n = n.toLowerCase(); return n === t ? 0 : n.startsWith(t) ? 1 : n.includes(' ' + t) ? 2 : n.includes(t) ? 3 : 9; };
  hits = [...D.companies.map(c => ({ r: rank(c.name), w: -(c.equity + c.grants), n: c.name, k: `${c.city || 'Texas'} · ${indName(c.inds[0])}`, h: 'startup/' + c.id })),
    ...D.investors.map(v => ({ r: rank(v.name) - .1, w: -v.n_tx * 1e8, n: v.name, k: `Investor · ${v.city || 'HQ not known'}`, h: 'investor/' + v.id }))]
    .filter(x => x.r < 9).sort((a, b) => a.r - b.r || a.w - b.w).slice(0, 10);
  at = hits.length ? 0 : -1; list.hidden = false; q.setAttribute('aria-expanded', 'true'); drawHits();
}
const drawHits = () => { list.innerHTML = hits.map((h, i) => `<li role="option" id="qr${i}" aria-selected="${i === at}" data-i="${i}"><span>${esc(h.n)}</span><span class="k">${esc(h.k)}</span></li>`).join('') || '<li class="k">No tracked startup or investor by that name</li>'; q.setAttribute('aria-activedescendant', at >= 0 ? 'qr' + at : ''); };
const go = i => { if (!hits[i]) return; location.hash = href(hits[i].h); list.hidden = true; q.value = ''; q.blur(); };
q.oninput = search; q.onfocus = search;
q.onkeydown = e => { if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); at = (at + (e.key === 'ArrowDown' ? 1 : -1) + hits.length) % hits.length; drawHits(); } else if (e.key === 'Enter') go(at); else if (e.key === 'Escape') { list.hidden = true; q.blur(); } };
list.onmousedown = e => { const li = e.target.closest('[data-i]'); if (li) { e.preventDefault(); go(+li.dataset.i); } };
q.onblur = () => setTimeout(() => { list.hidden = true; }, 120);
document.addEventListener('keydown', e => { if (e.key === '/' && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) { e.preventDefault(); q.focus(); } if (e.key === 'Escape') { if (openPop) closePop(); else closeLedger(); } });
$('#theme').onclick = () => { const t = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark'; document.documentElement.dataset.theme = t; try { localStorage.setItem('wc-theme', t); } catch { /* private mode */ } current = null; route(); };

$('#layouts').onclick = e => { const b = e.target.closest('[data-layout-pick]'); if (b) setLayout(b.dataset.layoutPick); };
$('#layout-select').onchange = e => setLayout(e.target.value);
let saved = null; try { saved = localStorage.getItem('caprock-layout'); } catch { /* sandboxed or private */ }
setLayout(HASH().q.get('l') || saved || 'horizon', false);
const ready = load();
ready.then(() => {
  const open = palette({ views: VIEWS, layouts: LAYOUTS, setLayout, toggleTheme });
  $('#commands').onclick = open;
  document.addEventListener('keydown', e => { if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); open(); } });
}).catch(() => {});
ready.then(() => { addEventListener('hashchange', route); document.body.classList.add('ready'); return route(); }).catch(e => { console.error(e); $('#main').innerHTML = '<div class="empty">The data did not load. Reload the page, or check that <code>data/core.json</code> is being served.</div>'; });
