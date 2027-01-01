// One box for finding a name and for asking. Names come first; a request that the parser can read is offered as one.
import { SKY, loadSky } from './sky.js';
const esc = s => String(s ?? '').replace(/[&<>"']/g, m => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[m]));
const place = s => { const i = SKY.industries[s.inds[0]]; return [s.city || 'Texas', i && i.key !== 'other' ? i.label : ''].filter(Boolean).join(', '); };
let box, items = [], at = 0, C, A, N, V, ctx, early = false;       // early: Enter was pressed before every name was loaded
const rank = (n, t) => { n = n.toLowerCase(); return n === t ? 0 : n.startsWith(t) ? 1 : n.includes(' ' + t) ? 2 : n.includes(t) ? 3 : 9; };
// Features with no place in the menu: found by their name or by the words a reader would use for them.
const MORE = [['Round sizes', 'how big are rounds median typical benchmark compare', 'Explore', '#/explore?a.subject=rounds&a.stage=seed&lens=sizes'],
  ['Investors in rounds like yours', 'match raising raise who invests funds founder find', 'Investors', '#/match'],
  ['A path between two investors or startups', 'paths chain connect connection shortest shared rounds route', 'Investors', '#/path'],
  ['Watchlist', 'watch list starred stars saved follow changed', 'Kept in this browser', '#/watch'],
  ['Texas funds that filed to raise', 'fund radar funds raising first later new venture form d', 'Investors', '#/funds'],
  ['Program outcomes', 'accelerator accelerators programs cohort cohorts incubator raise after', 'Investors', '#/programs']];
// A typed line that reads as a question one of them answers. Each gives an item or nothing.
const ASKS = [
  (text, p) => { if (!/\b(sizes?|big|median|typical|average|benchmarks?|compares?|what('?s| is) (a|an|the))\b/i.test(text) || !p.filters.stages && !p.filters.inds) return null; const f = { ...p.filters, subject: 'rounds' }; delete f.order; delete f.limit; return { t: `Round sizes: ${text}`, k: 'Median and middle half', go: '#/explore?' + new URLSearchParams({ ...A.toParams(f), lens: 'sizes' }) }; },
  // a request for programs: the metro and the industry it names carry over
  (text, p) => { if (!/\b(programs?|accelerators?|incubators?)\b/i.test(text)) return null; const q = new URLSearchParams(), m = p.filters.metros?.[0] || p.filters.cities && C.D.companies.find(c => c.city === p.filters.cities[0])?.metroKey; if (m) q.set('metro', m); if (p.filters.inds) q.set('industry', p.filters.inds[0]); return q.size ? { t: `Programs: ${text}`, k: 'With their tracked members', go: `#/programs?${q}` } : null; },
  text => { if (!/\b(co-?invest\w*|(invests?|investors?|investing) (with|alongside)|syndicates?)\b/i.test(text)) return null; const e = N?.findName(text.replace(/\b(who|does|do|the|co-?invest\w*|invests?|investors?|investing|most|often|with|alongside|of|for|syndicates?|partners? of)\b/gi, ' ').replace(/[?.]/g, ' ').trim() || ' ', false) || N?.findName(text.replace(/^.*?\b(with|alongside|of|for)\b/i, '').replace(/[?.]/g, ' ').trim(), false); return e?.kind === 'investor' ? { t: `Co-investors of ${e.x.name}`, k: 'Investors', go: `#/network/${encodeURIComponent(e.x.id)}` } : null; },
  text => /\b(which|what|where)\b.*\b(city|cities|metros?|regions?)\b/i.test(text) ? { t: 'Metros compared', k: 'Startups, equity and rounds', go: '#/metros' } : /\b(which|what)\b.*\b(industry|industries|sectors?)\b/i.test(text) ? { t: 'Industries compared', k: 'Startups and equity', go: '#/industries' } : null,
  // an amount with nothing said about it ("$6M Houston lead") is a raise being planned, not one that is on record
  (text, p) => (/\b(raising|raise|who (invests?|backs?|funds?|finances?)|investors? (for|in|like)|looking for|who (can|could|would) lead)\b/i.test(text) || p.filters.raised?.min != null && p.filters.raised.min === p.filters.raised.max) && !/\braised\b/i.test(text) && ['metros', 'cities', 'inds', 'stages', 'words'].some(k => p.filters[k]) ? { t: `Investors in rounds like: ${text}`, k: 'Investors', go: '#/match?ask=' + encodeURIComponent(text) } : null,
  text => { const ends = N?.readPath(text); return ends ? { t: `Path: ${ends[0].x.name} to ${ends[1].x.name}`, k: 'Through shared rounds', go: N.pathHref(...ends) } : null; },
];
// No name holds what was typed: the names one slip away from it, or two in a long one.
function slips(a, b, max) { if (Math.abs(a.length - b.length) > max) return 9; let p = Array.from({ length: b.length + 1 }, (_, i) => i); for (let i = 1; i <= a.length; i++) { const q = [i]; let low = i; for (let j = 1; j <= b.length; j++) { q[j] = Math.min(p[j] + 1, q[j - 1] + 1, p[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1)); low = Math.min(low, q[j]); } if (low > max) return 9; p = q; } return p[b.length]; }
function close(t) {
  const max = t.length > 7 ? 2 : 1, try1 = n => { n = n.toLowerCase(); return Math.min(slips(t, n, max), n.includes(' ') ? slips(t, n.split(' ')[0], max) : 9); };
  return [...SKY.stars.filter(s => !s.extra).map(s => ({ d: try1(s.name), w: s.eq, t: s.name, k: place(s), go: `#/explore?at=${encodeURIComponent(s.id)}` })), ...(C ? C.D.investors.map(v => ({ d: try1(v.name), w: v.n_tx * 1e7, t: v.name, k: 'Investor', go: `#/investor/${v.id}` })) : [])].filter(x => x.d <= max).sort((a, b) => a.d - b.d || b.w - a.w).slice(0, 5).map(x => ({ ...x, r: 4 }));
}
let PROG; const programs = () => PROG ||= (() => { const n = new Map(); for (const c of C.D.companies) if (c.label !== 2) for (const k of new Set(c.programs.map(m => m.program))) n.set(k, (n.get(k) || 0) + 1); return [...n].map(([k, v]) => [C.D.programs[k], v]).filter(x => x[0]); })();
function find() {
  const text = box.querySelector('input').value.trim(), t = text.toLowerCase(); items = [];
  if (t.length > 1) {
    const also = C?.D.also || new Map(), cos = SKY.stars.filter(s => !s.extra).map(s => { const r = rank(s.name, t), old = r < 9 ? null : (also.get(s.id) || []).find(n => rank(n, t) < 9); return [old ? rank(old, t) + .02 : r, -s.eq, s, old]; }).filter(x => x[0] < 9).sort((a, b) => a[0] - b[0] || a[1] - b[1]).slice(0, 40).map(([r, , s, old], i) => ({ r: r + (i > 7 ? .06 : 0), t: s.name, k: old ? `Also ${old}` : place(s), go: `#/explore?at=${encodeURIComponent(s.id)}` }));
    const inv = C ? C.D.investors.map(v => [rank(v.name, t), -v.n_tx, v]).filter(x => x[0] < 9).sort((a, b) => a[0] - b[0] || a[1] - b[1]).slice(0, 8).map(([r, , v]) => ({ r: r + .04, t: v.name, k: 'Investor', go: `#/investor/${v.id}` })) : [];
    const progs = C ? programs().map(([p, n]) => [rank(p.name, t), -n, p]).filter(x => x[0] < 9).sort((a, b) => a[0] - b[0] || a[1] - b[1]).slice(0, 3).map(([r, n, p]) => ({ r: r + .05, t: p.name, k: `Program, ${-n} tracked`, go: `#/programs?rec=${encodeURIComponent(p.key)}.list` })) : [];
    items = [...cos, ...inv, ...progs].sort((a, b) => a.r - b.r);
    if (!items.length && t.length > 4) items = close(t);
    if (V) { const p = A.withWords(A.parse(text, V), C.D), n = p.chips.length + (p.words ? 1 : 0); if (n || p.unread.length) { const real = n > 0, ask = { t: `Ask: ${text}`, k: real ? `${A.apply(p, C.D).length.toLocaleString('en-US')} ${p.subject}${p.unread.length ? ', part not read' : ''}` : 'no part could be read', go: '#/explore?ask=' + encodeURIComponent(text) }; if (real && !(p.unread.length && !A.apply(p, C.D).length)) items[n > 1 || !items.length || items[0].r > 1 ? 'unshift' : 'push'](ask); } items.unshift(...ASKS.map(f => f(text, p)).filter(Boolean)); }
  }
  const pages = [...ctx.DEST.map(d => [d[0], d[1]]), ...Object.values(ctx.SUB).flat().filter(s => s[0] !== 'explore')].filter((p, i, a) => a.findIndex(q => q[0] === p[0]) === i && (!t || p[1].toLowerCase().includes(t))).slice(0, t ? 4 : 14).map(p => ({ t: p[1], k: 'Page', go: '#/' + p[0] }));
  const own = MORE.filter(m => t && (m[0].toLowerCase().includes(t) || t.length > 2 && t.split(/\s+/).every(w => ` ${m[0]} ${m[1]}`.toLowerCase().includes(' ' + w)))).map(m => ({ t: m[0], k: m[2], go: m[3] }));
  // a feature whose name covers every word typed comes before a request that could only be read in part
  items[/part not read$/.test(items[0]?.k) ? 'unshift' : 'push'](...own); items.push(...pages); if (!t || 'switch to light or dark theme'.includes(t)) items.push({ t: 'Switch between night and print', k: 'Theme', run: ctx.toggleTheme }); at = 0; draw();
}
const draw = () => { const l = box.querySelector('ul'); l.innerHTML = items.map((x, i) => `<li role="option" id="cm${i}" data-i="${i}" aria-selected="${i === at}"><span>${esc(x.t)}</span><small>${esc(x.k)}</small></li>`).join('') || '<li class="none">Nothing tracked by that name.</li>'; box.querySelector('input').setAttribute('aria-activedescendant', items.length ? 'cm' + at : ''); l.children[at]?.scrollIntoView({ block: 'nearest' }); };
const run = i => { const x = items[i]; if (!x) return; box.close(); x.run ? x.run() : location.hash = x.go; };
export async function open(c, typed = () => ['', false]) {
  ctx = c; if (box?.open) return box.close();
  if (!box) {
    box = document.createElement('dialog'); box.className = 'command'; box.setAttribute('aria-label', 'Search or ask'); box.innerHTML = '<input type="text" placeholder="Search startups and investors" aria-label="Search or ask" role="combobox" aria-expanded="true" aria-controls="cm-list" autocomplete="off" spellcheck="false"><ul id="cm-list" role="listbox"></ul>'; document.body.append(box);
    const inp = box.querySelector('input'); inp.oninput = () => { early = false; find(); }; inp.onkeydown = e => { if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); at = (at + (e.key === 'ArrowDown' ? 1 : -1) + items.length) % Math.max(1, items.length); draw(); } else if (e.key === 'Enter') { e.preventDefault(); if (V || !inp.value.trim()) run(at); else early = true; } };
    box.onclose = () => { early = false; }; box.onclick = e => { if (e.target === box) return box.close(); const li = e.target.closest('[data-i]'); if (li) run(+li.dataset.i); };
  }
  const [text, enter] = typed(), inp = box.querySelector('input'); inp.value = text; box.showModal(); early = enter && !!text; await loadSky(); if (box.open) find();
  if (!V) { [C, A] = await Promise.all([ctx.core(), import('./ask.js')]); N = await import('./path.js'); V = A.vocabulary(C.D); if (box.open) find(); }
  if (box.open && early) { early = false; run(at); }
}
