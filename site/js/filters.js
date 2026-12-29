// The filter bar of the older pages, unchanged in what it does. Explore uses the request sentence instead.
import { CONF, D, F, esc, filtersOn, indName, metroName, num, stageName } from './core.js';
const $ = s => document.querySelector(s); let openPop = null, setFilters;
const noFilters = new Set(['stories', 'coverage', 'about', 'momentum']);
export function filterBar(view, set) {
  setFilters = set;
  const bar = $('#filters'); bar.classList.toggle('none', noFilters.has(view)); $('#filters-toggle').hidden = noFilters.has(view);
  if (noFilters.has(view)) { bar.innerHTML = ''; return; }
  const nm = (set, f, none, many) => set.size === 0 ? none : set.size === 1 ? f([...set][0]) : `${set.size} ${many}`;
  const chips = [
    ['y', 'Years', `${F.y0}–${F.y1}`, F.y0 !== D.minYear || F.y1 !== D.maxYear], ['m', 'Metro', nm(F.metros, metroName, 'any', 'metros'), F.metros.size],
    ['i', 'Industry', nm(F.inds, k => D.industries.find(x => x.key === k)?.label, 'any', 'industries'), F.inds.size], ['s', 'Stage', nm(F.stages, stageName, 'any', 'stages'), F.stages.size],
    ['v', 'Investor', F.investor ? D.invById.get(F.investor).name : 'any', !!F.investor], ['c', 'Confidence', CONF[F.conf], F.conf !== 'std']];
  // a filter shows its name until it is set, then its value; the years always show
  bar.innerHTML = chips.map(([k, l, v, on]) => `<div class="f"><button class="chip ${on ? 'on' : ''}" data-f="${k}" aria-expanded="false" aria-label="${l}: ${esc(v)}">${on || k === 'y' ? `<span class="v" title="${l}: ${esc(v)}">${esc(v)}</span>` : l}<span class="caret"></span></button></div>`).join('')
    + (filtersOn() ? '<button class="linkbtn" data-clear aria-label="Clear filters">Clear</button>' : '');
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
export const popOpen = () => openPop && (closePop(), true);
$('#filters-toggle').onclick = e => { const o = $('#filters').classList.toggle('open'); e.currentTarget.setAttribute('aria-expanded', o); };
