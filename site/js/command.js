// One box for finding a name and for asking. Names come first; a request that the parser can read is offered as one.
import { SKY, loadSky } from './sky.js';
const esc = s => String(s ?? '').replace(/[&<>"']/g, m => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[m]));
let box, items = [], at = 0, C, A, N, V, ctx, early = false;       // early: Enter was pressed before every name was loaded
const rank = (n, t) => { n = n.toLowerCase(); return n === t ? 0 : n.startsWith(t) ? 1 : n.includes(' ' + t) ? 2 : n.includes(t) ? 3 : 9; };
// Features with no place in the menu: found by their name or by the words a reader would use for them.
const MORE = [['Round sizes', 'how big are rounds median typical benchmark compare', 'Explore', '#/explore?a.subject=rounds&lens=sizes'],
  ['Investors in rounds like yours', 'match raising raise who invests funds founder find', 'Investors', '#/match'],
  ['A path between two investors or startups', 'paths chain connect connection shortest shared rounds route', 'Investors', '#/path'],
  ['Watchlist', 'watch list starred stars saved follow changed', 'Kept in this browser', '#/watch'],
  ['Texas funds that filed to raise', 'fund radar funds raising first later new venture form d', 'Investors', '#/funds'],
  ['Program outcomes', 'accelerator accelerators programs cohort cohorts incubator raise after', 'Investors', '#/programs']];
// A typed line that reads as a question one of them answers. Each gives an item or nothing.
const ASKS = [
  (text, p) => { if (!/\b(sizes?|big|median|typical|average|benchmarks?|compares?)\b/i.test(text) || !p.filters.stages && !p.filters.inds) return null; const f = { ...p.filters, subject: 'rounds' }; delete f.order; delete f.limit; return { t: `Round sizes: ${text}`, k: 'Median and middle half', go: '#/explore?' + new URLSearchParams({ ...A.toParams(f), lens: 'sizes' }) }; },
  (text, p) => /\b(raising|raise|who (invests|backs|funds)|investors? (for|in|like)|looking for)\b/i.test(text) && !/\braised\b/i.test(text) && ['metros', 'cities', 'inds', 'stages'].some(k => p.filters[k]) ? { t: `Investors in rounds like: ${text}`, k: 'Investors', go: '#/match?ask=' + encodeURIComponent(text) } : null,
  text => { const ends = N?.readPath(text); return ends ? { t: `Path: ${ends[0].x.name} to ${ends[1].x.name}`, k: 'Through shared rounds', go: N.pathHref(...ends) } : null; },
];
function find() {
  const text = box.querySelector('input').value.trim(), t = text.toLowerCase(); items = [];
  if (t.length > 1) {
    const cos = SKY.stars.filter(s => !s.extra).map(s => [rank(s.name, t), -s.eq, s]).filter(x => x[0] < 9).sort((a, b) => a[0] - b[0] || a[1] - b[1]).slice(0, 6).map(([r, , s]) => ({ r, t: s.name, k: s.city || 'Texas', go: `#/explore?at=${encodeURIComponent(s.id)}` }));
    const inv = C ? C.D.investors.map(v => [rank(v.name, t), -v.n_tx, v]).filter(x => x[0] < 9).sort((a, b) => a[0] - b[0] || a[1] - b[1]).slice(0, 5).map(([r, , v]) => ({ r: r - .1, t: v.name, k: 'Investor', go: `#/investor/${v.id}` })) : [];
    items = [...cos, ...inv].sort((a, b) => a.r - b.r);
    if (V) { const p = A.parse(text, V), n = p.chips.length; if (n || p.unread.length) { const real = p.chips.some(c => c.kind !== 'subject') || p.chips.length > 0, ask = { t: `Ask: ${text}`, k: real ? `${A.apply(p, C.D).length.toLocaleString('en-US')} ${p.subject}${p.unread.length ? ', part not read' : ''}` : 'no part could be read', go: '#/explore?ask=' + encodeURIComponent(text) }; if (real) items[n > 1 || !items.length || items[0].r > 1 ? 'unshift' : 'push'](ask); } items.unshift(...ASKS.map(f => f(text, A.parse(text, V))).filter(Boolean)); }
  }
  const pages = [...ctx.DEST.map(d => [d[0], d[1]]), ...Object.values(ctx.SUB).flat().filter(s => s[0] !== 'explore')].filter((p, i, a) => a.findIndex(q => q[0] === p[0]) === i && (!t || p[1].toLowerCase().includes(t))).slice(0, t ? 4 : 14).map(p => ({ t: p[1], k: 'Page', go: '#/' + p[0] }));
  const own = MORE.filter(m => t && (m[0].toLowerCase().includes(t) || t.length > 2 && t.split(/\s+/).every(w => ` ${m[0]} ${m[1]}`.toLowerCase().includes(' ' + w)))).map(m => ({ t: m[0], k: m[2], go: m[3] }));
  // a feature whose name covers every word typed comes before a request that could only be read in part
  items[/part not read$/.test(items[0]?.k) ? 'unshift' : 'push'](...own); items.push(...pages); if (!t || 'switch to light or dark theme'.includes(t)) items.push({ t: 'Switch between night and print', k: 'Theme', run: ctx.toggleTheme }); at = 0; draw();
}
const draw = () => { const l = box.querySelector('ul'); l.innerHTML = items.map((x, i) => `<li role="option" id="cm${i}" data-i="${i}" aria-selected="${i === at}"><span>${esc(x.t)}</span><small>${esc(x.k)}</small></li>`).join('') || '<li class="none">No tracked startup or investor by that name, and no part of it reads as a request.</li>'; box.querySelector('input').setAttribute('aria-activedescendant', items.length ? 'cm' + at : ''); l.children[at]?.scrollIntoView({ block: 'nearest' }); };
const run = i => { const x = items[i]; if (!x) return; box.close(); x.run ? x.run() : location.hash = x.go; };
export async function open(c, typed = () => ['', false]) {
  ctx = c; if (box?.open) return box.close();
  if (!box) {
    box = document.createElement('dialog'); box.className = 'command'; box.setAttribute('aria-label', 'Search or ask'); box.innerHTML = '<input type="text" placeholder="A startup, an investor, or a request: Austin fintech since 2024" aria-label="Search or ask" role="combobox" aria-expanded="true" aria-controls="cm-list" autocomplete="off" spellcheck="false"><ul id="cm-list" role="listbox"></ul>'; document.body.append(box);
    const inp = box.querySelector('input'); inp.oninput = () => { early = false; find(); }; inp.onkeydown = e => { if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); at = (at + (e.key === 'ArrowDown' ? 1 : -1) + items.length) % Math.max(1, items.length); draw(); } else if (e.key === 'Enter') { e.preventDefault(); if (V || !inp.value.trim()) run(at); else early = true; } };
    box.onclose = () => { early = false; }; box.onclick = e => { if (e.target === box) return box.close(); const li = e.target.closest('[data-i]'); if (li) run(+li.dataset.i); };
  }
  const [text, enter] = typed(), inp = box.querySelector('input'); inp.value = text; box.showModal(); early = enter && !!text; await loadSky(); if (box.open) find();
  if (!V) { [C, A] = await Promise.all([ctx.core(), import('./ask.js')]); N = await import('./path.js'); V = A.vocabulary(C.D); if (box.open) find(); }
  if (box.open && early) { early = false; run(at); }
}
