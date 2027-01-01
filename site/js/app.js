// Shell: four destinations, the router, the theme and the command box. The first screen loads only what the sky
// needs; core.json (every record) follows once it is drawn, or at once when a page needs it.
import { forward } from './forward.js';
import { LEGAL } from './records.js';
const $ = s => document.querySelector(s);
const DEST = [['explore', 'Explore'], ['investors', 'Investors'], ['insights', 'Insights'], ['issues', 'Latest news']];
// Where every older page lives now. Each keeps its own address.
export const SUB = {
  explore: [['explore', 'Sky'], ['industries', 'Industries'], ['metros', 'Metros'], ['map', 'Addresses']],
  investors: [['investors', 'Directory'], ['match', 'For your raise'], ['network', 'Co-investors'], ['flow', 'Capital flow']],
  issues: [['issues', 'By week'], ['pulse', 'Latest rounds']],
};
const OWNER = { startup: 'explore', investor: 'investors', compare: 'investors', path: 'investors', watch: 'explore', funds: 'investors', programs: 'investors', insights: 'insights', privacy: 'legal', terms: 'legal', disclaimer: 'legal' };
for (const [k, l] of Object.entries(SUB)) l.forEach(([v]) => { OWNER[v] = k; });
const FILE = { map: 'home', startup: 'profile', investor: 'dossier', investors: 'directory', privacy: 'legal', terms: 'legal', disclaimer: 'legal' }, NEW = new Set(['explore', 'insights', 'investor', 'compare', 'match', 'path', 'watch', 'funds', 'programs', 'issues', 'privacy', 'terms', 'disclaimer']);
let current = null, token = 0, coreP, oldP;

export const core = () => coreP ||= import('./core.js').then(async m => { await m.load(); m.D.ready = true; window.__wc = m; return m; });
const script = src => new Promise((ok, no) => { const s = document.createElement('script'); s.src = src; s.onload = ok; s.onerror = no; document.head.append(s); });
const sheet = href => new Promise(ok => { const l = document.createElement('link'); l.rel = 'stylesheet'; l.href = href; oldCss = l; l.onload = l.onerror = ok; document.head.insertBefore(l, $('link[href="css/almanac.css"]')); });
let oldCss;
const old = () => oldP ||= Promise.all([script('vendor/d3.min.js'), sheet('css/app.css'), import('./filters.js'), import('./ui.js')]).then(([, , f, u]) => ({ f, u }));
const parts = () => { const [path, q] = location.hash.replace(/^#\/?/, '').split('?'); return { path: path || 'explore', q: new URLSearchParams(q || '') }; };

// Old addresses that became part of Explore keep their meaning: the sky and the startup list are now lenses there.
function moved(view, q, id) {
  if (view === 'issues' && !id && ['y', 'm', 'i', 's', 'v', 'c', 'embed', 'chart'].some(k => q.has(k))) return `#/pulse?${q}`;     // Issues was the filtered list of latest rounds
  if (view === 'momentum') return '#/explore?a.subject=rounds&lens=table&sort=date.d';      // the score did little better than the date of the last raise, so its page is now the rounds by date
  if (['stories', 'story'].includes(view) || (view === 'insights' && id)) return '#/insights';
  if (view.startsWith('tonight')) { const id = view.split('/')[1]; return id ? '#/insights' : '#/explore'; }
  if (!['sky', 'startups', 'overview'].includes(view)) return null; const p = new URLSearchParams(), put = (k, v) => v && p.set(k, v), list = k => (q.get(k) || '').split(',').filter(Boolean).join('|');
  put('a.metro', list('m')); put('a.industry', list('i')); put('a.stage', list('s')); put('a.backed', q.get('v')); put('a.conf', { verified: 'verified', all: 'all' }[q.get('c')]); const [a, b] = (q.get('y') || '').split('-'); if (a) put('a.date', `${a}-01-01..${b ? b + '-12-31' : ''}`);
  put('pin', q.get('pin')); if (view === 'startups') p.set('lens', 'table'); if (q.get('embed')) p.set('embed', '1'); const s = p.toString(); return `#/explore${s ? '?' + s.replace(/%7C/g, '|') : ''}`;
}
// Privacy, terms and disclaimer: the last line of every page, also after a page redraws itself. Explore carries them in its own bottom bar.
new MutationObserver(() => {
  const main = $('#main'), at = main.querySelector(':scope > footer.legal'); if (!main.children.length || main.querySelector('.explore') || document.body.classList.contains('embed')) { at?.remove(); return; }
  if (!at || main.lastElementChild !== at) { const f = at || document.createElement('footer'); f.className = 'legal'; f.innerHTML ||= `<span>© 2027 TexAsterism</span>${LEGAL}`; main.append(f); }
}).observe($('#main'), { childList: true });
async function route() {
  const { path, q } = parts(); let [view, id] = path.split('/'); const me = ++token; const to = moved(view === 'tonight' && id ? `tonight/${id}` : view, q, id); if (to) { history.replaceState(null, '', to); return route(); }
  if (!OWNER[view]) { history.replaceState(null, '', '#/explore'); return route(); } const dest = OWNER[view];
  document.body.classList.toggle('embed', q.get('embed') === '1'); document.body.dataset.view = view;
  $('#dest').innerHTML = DEST.map(([k, l]) => `<a href="#/${k}" ${k === dest ? 'aria-current="page"' : ''}>${l}</a>`).join('');
  if (view === 'explore' && !current && !window.__wc) dawn(me);
  const week = view === 'issues' || dest === 'legal'; if (!week) await core(); if (me !== token) return;       // a week needs only its own small file
  let o = null; const legacy = !NEW.has(view); if (legacy || view === 'investors') o = await old(); if (me !== token) return;
  const C = week ? null : await core(); if (C) { const to = await forward(C.D, location.hash); if (me !== token) return; if (to) { history.replaceState(null, '', to); return route(); } C.readFilters(q); C.invalidate(); }
  const sub = $('#sub'), items = SUB[dest]; sub.hidden = !(items && view !== 'startup' && (legacy || dest === 'issues')); $('#filters').hidden = !legacy; if (!sub.hidden) { $('#subnav').innerHTML = items.map(([k, l]) => `<a href="${C && k !== 'issues' ? C.href(k) : '#/' + k}" ${k === view ? 'aria-current="page"' : ''}>${l}</a>`).join(''); if (legacy) o.f.filterBar({ startup: 'about' }[view] || view, setFilters); }
  const key = view + '/' + (view === 'explore' ? '' : id || ''), mod = await import(`./views/${FILE[view] || view}.js`); if (me !== token) return;
  const main = $('#main'); if (current?.key === key && current.mod.update) { current.mod.update(main, id, q); return; }
  current?.mod.leave?.(); o?.u.closeLedger(); const same = current?.key === key, y = main.scrollTop; current = { key, mod }; main.innerHTML = ''; if (oldCss) oldCss.disabled = !legacy; main.className = 'v-' + view + (legacy ? ' old' : '');
  const name = SUB[dest]?.find(v => v[0] === view)?.[1] || DEST.find(d => d[0] === dest)?.[1]; document.title = `${name} · TexAsterism`;
  await mod.render(main, id, q); if (early) { const k = early; early = ''; main.querySelector(`.part[data-k="${k}"]`)?.click(); } main.scrollTop = same ? y : 0;
  const only = q.get('chart'); if (only) { const c = document.getElementById('chart-' + only); if (c) { main.replaceChildren(c); c.classList.add('solo'); } }
}
// Explore needs every record. Until they arrive, the sky it opens on is already up, drawn from the small file, with
// the filters over it. A filter pressed early is kept and opened as soon as it can be.
let early = '';
const PILLS = [['subject', 'Startups'], ['metros', 'Metro'], ['inds', 'Industry'], ['raised', 'Equity raised'], ['date', 'Date'], ['backed', 'Investor'], ['add', 'More']];
async function dawn(me) {
  const [{ loadSky }, { stage, fullCam }] = await Promise.all([import('./sky.js'), import('./stage.js')]); await loadSky(); if (me !== token || current || window.__wc) return;
  const main = $('#main'), narrow = innerWidth < 860; main.innerHTML = `<section class="explore dawn" aria-busy="true"><header class="bar"><div class="request">${parts().q.size ? '' : PILLS.map(([k, l]) => `<button class="part" data-k="${k}">${l}</button>`).join('')}</div></header><div class="stagewrap"><div class="field"></div></div></section>`; main.querySelector('.bar').onclick = e => { const b = e.target.closest('[data-k]'); if (b) { early = b.dataset.k; b.classList.add('held'); } }; stage.mount(main.querySelector('.field'), 'The sky, while the records load');
  stage.show({ mode: 'sky', cam: fullCam(), full: narrow ? .92 : .8, rect: (W, H) => narrow ? { l: 14, r: W - 60, t: 34, b: H - 46 } : { l: 40, r: W - 92, t: 46, b: H - 56 }, names: true, lit: null }, 0);
}
async function setFilters(change) {
  const C = await core(); change(C.F); const { path, q } = parts(), extra = {}; for (const [k, v] of q) if (!['y', 'm', 'i', 's', 'v', 'c', 'embed'].includes(k)) extra[k] = v;
  history.replaceState(null, '', C.href(path, extra)); route();
}
window.wc = { setFilters };
$('#scrim').onclick = () => old().then(o => o.u.closeLedger());
new MutationObserver(() => { if ($('#main').classList.contains('old')) old().then(o => o.u.foldNotes($('#main'))); }).observe($('#main'), { childList: true, subtree: true });

export function toggleTheme() { const t = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark'; document.documentElement.dataset.theme = t; document.querySelector('meta[name="theme-color"]').content = t === 'dark' ? '#06080f' : '#f7f3e9'; try { localStorage.setItem('wc-theme', t); } catch { /* private mode */ } current?.mod.leave?.(); current = null; route(); }
$('#theme').onclick = toggleTheme;
// Letters typed while the search box is still on its way are kept and put into it.
let ahead = null, sent = false;
const typed = () => { const r = [ahead || '', sent]; ahead = null; sent = false; return r; };
const ask = () => { ahead ??= ''; return import('./command.js').then(m => m.open({ core, DEST, SUB, toggleTheme }, typed)).finally(typed); };
$('#find').onclick = ask; $('.brand').addEventListener('click', () => { if (/^(#\/?(explore)?)?$/.test(location.hash)) import('./opening.js').then(m => m.play()); });
document.addEventListener('keydown', e => {
  const typing = /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName);
  if (ahead !== null && !e.metaKey && !e.ctrlKey && !e.altKey) { if (e.key.length === 1) { ahead += e.key; return e.preventDefault(); } if (e.key === 'Backspace') { ahead = ahead.slice(0, -1); return e.preventDefault(); } if (e.key === 'Enter') { sent = true; return e.preventDefault(); } }
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); ask(); } else if (e.key === '/' && !typing) { e.preventDefault(); ask(); }
  else if (e.key === 'Escape' && oldP) old().then(o => { if (!o.f.popOpen()) o.u.closeLedger(); });
});
addEventListener('hashchange', route);
route().then(() => {
  document.body.classList.add('ready'); const rest = () => core().catch(() => {});       // every record, once the page can be read
  setTimeout(() => ('requestIdleCallback' in window ? requestIdleCallback(rest, { timeout: 3000 }) : rest()), 1500);
}).catch(e => { console.error(e); $('#main').innerHTML = '<p class="empty">The data did not load. Reload the page, or check that the files under <code>data/</code> are being served.</p>'; });
