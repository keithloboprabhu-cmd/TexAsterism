// The request as a sentence. Each part is a condition from js/ask.js; this file writes the parts and edits them.
import { label, parse, money } from './ask.js';
const esc = s => String(s ?? '').replace(/[&<>"']/g, m => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[m]));
const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'], iso = s => s.replace(/(\d{4})-(\d\d)-(\d\d)/g, (m, y, a, d) => a === '01' && d === '01' ? y : `${MON[a - 1]} ${+d}, ${y}`);
export const ORDER = ['metros', 'cities', 'inds', 'words', 'types', 'vfrom', 'kinds', 'status', 'movedIn', 'founded', 'stages', 'raised', 'round', 'awards', 'noAwards', 'noEquity', 'date', 'backed', 'led', 'inv', 'conf', 'order'];
const or = a => a.length > 1 ? `${a.slice(0, -1).join(', ')} or ${a.at(-1)}` : a[0];

// how each part reads in the sentence
export function phrase(k, v, V, s) {
  const N = V.names, co = s === 'investors' ? 'startups ' : '';
  switch (k) {
    case 'metros': return `${s === 'investors' ? 'with startups in' : 'in'} ${or(v.map(m => N.metros[m] || m))}`;
    case 'cities': return `in the city of ${or(v)}`;
    case 'inds': return `in ${or(v.map(i => N.inds[i] || i))}`;
    case 'words': return `described with “${v}”`;
    case 'stages': return s === 'rounds' ? `at ${or(v.map(x => N.stages[x] || x))}` : `with a ${or(v.map(x => N.stages[x] || x))} round`;
    case 'types': return `that are ${label(k, v, V, s)}`;
    case 'kinds': return `of ${or(v)}`;
    case 'status': return v[0] === 'active' ? 'with no exit found' : v[0] === 'exit' ? 'with an exit' : or(v.map(x => ({ acquired: 'acquired', public: 'gone public', shut_down: 'closed', moved_out: 'that left Texas', exited: 'listed as exited', exit: 'with an exit', active: 'with no exit found' }[x] || x)));
    case 'raised': return Object.keys(v).length ? label(k, v, V, s) : 'with equity raised';
    case 'round': return s === 'rounds' ? label(k, v, V, s).replace('round size ', '') : `with ${label(k, v, V, s)}`;
    case 'awards': return `with ${label(k, v, V, s).replace('has ', '')}`;
    case 'noAwards': return 'with no awards'; case 'noEquity': return 'with no tracked equity'; case 'movedIn': return 'moved to Texas';
    case 'inv': return or(v.map(x => label(k, x, V, s))).replace(/ or with /g, ' and with ');
    case 'backed': case 'led': return `${k} by ${v.map(i => N.investors[i] || i).join(' and ')}`;
    case 'date': case 'founded': return iso(label(k, v, V, s));
    case 'order': return label('order', v, V, s); default: return co && k !== 'vfrom' ? label(k, v, V, s) : label(k, v, V, s);
  }
}
export function sentence(f, V) {
  const s = f.subject || 'startups', out = [{ k: 'subject', text: s[0].toUpperCase() + s.slice(1), f: { subject: s } }]; let acc = { subject: s };
  for (const k of ORDER) { if (k === 'order' ? !(f.order || f.limit) : f[k] == null) continue; acc = { ...acc, [k]: f[k] }; if (k === 'order') { acc.order = f.order || 'largest'; if (f.limit) acc.limit = f.limit; } out.push({ k, text: k === 'order' ? `${phrase(k, acc.order, V, s)}${f.limit ? `, first ${f.limit}` : ''}` : phrase(k, f[k], V, s), f: acc }); }
  return out;
}
const CAN = { startups: ['metros', 'inds', 'words', 'raised', 'date', 'stages', 'founded', 'status', 'backed', 'led', 'inv', 'awards', 'noEquity', 'cities', 'round', 'movedIn', 'conf', 'order'], rounds: ['metros', 'inds', 'words', 'round', 'date', 'stages', 'kinds', 'backed', 'led', 'inv', 'cities', 'conf', 'order'], investors: ['vfrom', 'types', 'metros', 'inds', 'stages', 'date', 'raised', 'cities', 'order'] };
export const BASE = { startups: ['metros', 'inds', 'raised', 'date', 'backed'], rounds: ['metros', 'inds', 'round', 'date', 'backed'], investors: ['vfrom', 'types', 'metros', 'inds'] };
export const NAME = { metros: 'Metro', cities: 'City', inds: 'Industry', words: 'Words in a description', stages: 'Stage', raised: 'Equity raised', round: 'Size of a round', awards: 'Public awards', noEquity: 'No tracked equity', noAwards: 'No awards', date: 'Date', founded: 'Founded', status: 'Exit', backed: 'Backed by', led: 'Led by', inv: 'Where its investors are', vfrom: 'Where they are based', types: 'Type of investor', kinds: 'Kind of money', movedIn: 'Moved to Texas', conf: 'Confidence', order: 'Order and cut' };
const start = { raised: { over: 5e6 }, round: { min: 1e7 }, awards: { min: 1e6 }, noEquity: true, movedIn: true, noAwards: true };

// The editor under a part. `set(next)` hands back a whole filters object.
export function edit(box, k, f, V, D, set, note) {
  box.dataset.k = k; const s = f.subject || 'startups', cur = f[k], put = v => { const n = { ...f }; if (v == null || (Array.isArray(v) && !v.length)) delete n[k]; else n[k] = v; set(n); };
  const checks = (opts, one) => opts.map(([v, l]) => `<label><input type="${one ? 'radio' : 'checkbox'}" name="ed" value="${esc(v)}" ${(Array.isArray(cur) ? cur.includes(v) : cur === v) ? 'checked' : ''}><span>${esc(l)}</span></label>`).join('');
  const foot = k === 'subject' ? '' : `<div class="efoot"><button class="plain" data-drop>Clear</button></div>`, head = `<h3>${k === 'subject' ? 'Show' : k === 'add' ? 'More filters' : NAME[k]}</h3>`;
  const list = (opts, one, many) => { box.innerHTML = head + `<div class="elist ${many ? 'two' : ''}">${checks(opts, one)}</div>` + (note ? `<p>${esc(note)}</p>` : '') + foot; box.onchange = () => { const v = [...box.querySelectorAll('input:checked')].map(i => i.value); one ? put(k === 'conf' || k === 'subject' ? v[0] : v) : put(v); }; };
  box.onchange = box.onsubmit = null;
  if (k === 'subject') { list([['startups', 'Startups'], ['rounds', 'Rounds'], ['investors', 'Investors']], true); box.onchange = e => { const n = { subject: e.target.value }; for (const x of ORDER) if (f[x] != null && (CAN[n.subject].includes(x) || x === 'noAwards')) n[x] = f[x]; if (f.limit) n.limit = f.limit; set(n); }; }
  else if (k === 'add') { box.innerHTML = head + `<div class="eadd">${CAN[s].filter(x => f[x] == null && !BASE[s].includes(x)).map(x => `<button data-add="${x}">${NAME[x]}</button>`).join('')}</div>`; box.onclick = e => { const b = e.target.closest('[data-add]'); if (!b) return; const x = b.dataset.add; if (x in start) set({ ...f, [x]: start[x] }, x); else { box.onclick = null; edit(box, x, f, V, D, set); box.querySelector('input,select')?.focus(); } }; return; }
  else if (k === 'metros') { list(D.metros.map(m => [m.key, m.name]), false, true); const same = (cur || []).filter(m => V.names.cities[V.names.metros[m]]); if (cur?.length === 1 && same.length) box.querySelector('.efoot').insertAdjacentHTML('afterbegin', `<button class="plain" data-city>Read it as the city of ${esc(V.names.metros[same[0]])} only</button>`); }
  else if (k === 'inds') list(D.industries.map(i => [i.key, i.label]), false, true); else if (k === 'stages') list(D.stages.map(x => [x.key, x.label]), false, true);
  else if (k === 'status') list([['exit', 'Any exit'], ['acquired', 'Acquired'], ['public', 'Went public'], ['shut_down', 'Closed'], ['moved_out', 'HQ left Texas'], ['exited', 'Listed as exited'], ['active', 'No exit found']]);
  else if (k === 'types') list(['vc', 'cvc', 'angel_group', 'family_office', 'accelerator', 'university_fund', 'state_fund', 'growth_pe'].map(t => [t, label('types', t, V)])); else if (k === 'kinds') list([['equity', 'Equity'], ['debt', 'Debt'], ['undisclosed', 'Kind not stated by the source']]);
  else if (k === 'conf') list([['verified', 'Verified only'], ['all', 'Include unconfirmed'], ['unconfirmed', 'Unconfirmed only']], true);
  else if (k === 'inv' || k === 'vfrom') { const reg = Object.keys(V.names.regions).map(r => ['region:' + r, r]); list(k === 'inv' ? [['tx', 'A Texas investor'], ['no-tx', 'No Texas investor, every one placed'], ['no-known-tx', 'No known Texas investor'], ['outside', 'An investor from outside Texas'], ['none', 'No tracked investor'], ...reg] : [['tx', 'Texas'], ['outside', 'Outside Texas'], ...reg], k === 'inv'); }
  else if (k === 'words') {
    box.innerHTML = head + `<form><label>Words <input name="w" placeholder="geothermal" value="${esc(cur || '')}" maxlength="60" autocomplete="off"></label><button class="btn small">Apply</button></form>` + foot; box.onsubmit = e => { e.preventDefault(); put(e.target.w.value.trim() || null); };
  } else if (['raised', 'round', 'awards'].includes(k)) {
    const has = Object.keys(cur || {}), lo = cur?.over ?? cur?.min, hi = cur?.under ?? cur?.max; box.innerHTML = head + `<form><label>More than <input name="lo" placeholder="$5M" value="${lo != null ? money(lo) : ''}" autocomplete="off"></label><label>Less than <input name="hi" placeholder="no limit" value="${hi != null ? money(hi) : ''}" autocomplete="off"></label><p class="err" role="alert"></p><button class="btn small primary">Set</button></form>` + foot;
    box.onsubmit = e => { e.preventDefault(); const n = {}, read = t => { if (!t.trim()) return null; const m = parse(`raised over ${/^[\d.,]+$/.test(t.trim()) ? '$' + t.trim() : t.trim()}`, V).filters.raised?.over; if (m == null) throw t; return m; }; try { const a = read(e.target.lo.value), b = read(e.target.hi.value); if (a != null) n[has.includes('min') && a === cur.min ? 'min' : 'over'] = a; if (b != null) n[has.includes('max') && b === cur.max ? 'max' : 'under'] = b; put(n); } catch (t) { box.querySelector('.err').textContent = `“${t}” does not read as a sum. Write it like $5M or 750K.`; } };
  } else if (k === 'date' || k === 'founded') {
    const y = +D.meta.as_of.slice(0, 4), t = k === 'date' ? 'date' : 'number', back = n => `${y - n}${D.meta.as_of.slice(4)}`, q = k === 'date' ? [['This year', { from: `${y}-01-01` }], ['Last 12 months', { from: back(1) }], ['Last 24 months', { from: back(2) }], [`Since ${y - 5}`, { from: `${y - 5}-01-01` }]] : [[`Since ${y - 2}`, { from: y - 2 }], [`Since ${y - 5}`, { from: y - 5 }], [`Before ${y - 10}`, { to: y - 11 }]];
    box.innerHTML = head + `<div class="equick">${q.map((x, i) => `<button data-q="${i}">${x[0]}</button>`).join('')}</div><form><label>From <input type="${t}" name="a" value="${cur?.from ?? ''}"></label><label>To <input type="${t}" name="b" value="${cur?.to ?? ''}"></label><button class="btn small primary">Set</button></form>` + foot;
    box.onsubmit = e => { e.preventDefault(); const c = x => k === 'date' ? x : +x, v = {}; if (e.target.a.value) v.from = c(e.target.a.value); if (e.target.b.value) v.to = c(e.target.b.value); put(Object.keys(v).length ? v : null); }; box.querySelector('.equick').onclick = e => { const b = e.target.closest('[data-q]'); if (b) put(q[+b.dataset.q][1]); };
  } else if (['backed', 'led', 'cities'].includes(k)) {
    const inv = k !== 'cities', have = cur || []; box.innerHTML = head + `<div class="ehave">${have.map(v => `<button data-off="${esc(v)}" aria-label="Remove ${esc(inv ? V.names.investors[v] : v)}">${esc(inv ? V.names.investors[v] || v : v)} <i>×</i></button>`).join('')}</div><input type="search" class="efind" placeholder="${inv ? 'Name of an investor' : 'Name of a city'}" aria-label="Find"><div class="elist"></div>` + foot;
    const pool = inv ? D.investors.filter(v => v.n_tx).sort((a, b) => b.n_tx - a.n_tx).map(v => [v.id, v.name, v.n_tx]) : Object.keys(V.names.cities).sort().map(c => [c, c, '']), draw = () => { const t = box.querySelector('.efind').value.trim().toLowerCase(); box.querySelector('.elist').innerHTML = pool.filter(p => !have.includes(p[0]) && (!t || p[1].toLowerCase().includes(t))).slice(0, 10).map(p => `<button data-on="${esc(p[0])}"><span>${esc(p[1])}</span><em>${p[2]}</em></button>`).join('') || '<p>No tracked name has that in it.</p>'; }; box.querySelector('.efind').oninput = draw; draw();
  } else if (k === 'order') { box.innerHTML = head + `<form><label>Sort <select name="o"><option value="largest">largest first</option><option value="recent" ${f.order === 'recent' ? 'selected' : ''}>most recent first</option></select></label><label>Keep the first <input type="number" min="1" max="9999" name="n" placeholder="all" value="${f.limit || ''}"></label><button class="btn small primary">Set</button></form>` + foot; box.onsubmit = e => { e.preventDefault(); const n = { ...f, order: e.target.o.value }; delete n.limit; if (+e.target.n.value > 0) n.limit = +e.target.n.value; set(n); }; }
  else box.innerHTML = head + `<p>${esc(phrase(k, cur, V, s))}</p>` + foot;
  box.onclick = e => { const t = e.target.closest('[data-drop],[data-on],[data-off],[data-city]'); if (!t) return; if ('drop' in t.dataset) { const n = { ...f }; delete n[k]; if (k === 'order') delete n.limit; set(n); } else if ('city' in t.dataset) { const n = { ...f, cities: [V.names.metros[cur[0]]] }; delete n.metros; set(n); } else if (t.dataset.on) put([...(cur || []), t.dataset.on]); else put(cur.filter(v => v !== t.dataset.off)); };
}
