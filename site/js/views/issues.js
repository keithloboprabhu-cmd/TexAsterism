// The weekly issue: the week's records with their sources, as they were set, and what is different today.
import { SKY, loadSky } from '../sky.js';
import { fullCam, stage, starTip } from '../stage.js';
import { bare, openRec, recKey, records, shut } from '../records.js';
import { KIND, change, host, issueOf, loadChanges, loadIndex, loadIssue, long, monthOf, num, plural, short, sold, sought, source, shift, span, stage as stageName, text, usd, what, who } from '../issue.js';

const esc = s => String(s ?? '').replace(/[&<>"']/g, m => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[m])), cap = s => s ? s[0].toUpperCase() + s.slice(1) : '';
let root, P, IX, was = '';
const css = () => document.getElementById('issue-css') ? Promise.resolve() : new Promise(ok => { const l = document.createElement('link'); l.id = 'issue-css'; l.rel = 'stylesheet'; l.href = 'css/issue.css'; l.onload = l.onerror = ok; document.head.append(l); });
const ind = r => SKY.industries.find(i => i.key === r.ind)?.label || '', co = r => `<a class="name" href="#/startup/${encodeURIComponent(r.co)}">${esc(r.name)}</a>`, place = r => esc([r.city, ind(r)].filter(Boolean).join(', '));
const src = r => r.src.filter(s => /^https?:/.test(s[1])).map(s => `<a href="${esc(s[1])}" target="_blank" rel="noopener">${esc(source(s))}</a>`).join(' ');
const inv = v => `<a href="#/investor/${encodeURIComponent(v)}">${esc(P.name(v))}</a>`, money = r => r.amount == null ? '<span class="un">not stated</span>' : usd(r.amount);
const btn = (k, t, blue) => `<button class="num${blue ? ' b' : ''}" data-r="${k}">${t}</button>`;
// what is different today, said on the very line it changes
const now = (k, r) => { const c = P.since.find(c => c.what === k && c.old && c.old.name === r.name && c.old.date === r.date && c.old.amount === r.amount); return c ? `<small class="now">${esc(change(c))}</small>` : ''; };
const row = (k, r, main, mid, amt) => `<li><div class="w">${main}</div><div class="m">${mid}</div><time datetime="${r.date}">${short(r.date)}</time><b>${amt}${now(k, r)}</b><div class="s">${src(r)}</div></li>`;
const list = (k, rows, html, cap = 25) => rows.length ? `<ol class="wk">${rows.slice(0, cap).map(html).join('')}</ol>${rows.length > cap ? `<p>${btn(k, `All ${num(rows.length)}`)}</p>` : ''}` : '';
const part = (t, html) => html ? `<section><h2>${t}</h2>${html}</section>` : '';
const startup = r => `${co(r)}<span>${place(r)}</span>`;

// ---- the weeks, one bar each -----------------------------------------------------------------------------------
const late = r => !!P?.formd_through && r.issue && shift(r.issue, -1) > P.formd_through;       // a week the SEC filings read so far do not reach
function strip() {
  const max = Math.max(1, ...IX.rows.map(r => r.rounds));
  return `<nav class="weeks" aria-label="Weeks">${IX.rows.map((r, i) => `<a href="#/issues/${r.issue}" tabindex="-1" ${r.issue === P?.issue ? 'aria-current="page"' : ''} ${late(r) ? `class="late"${late(IX.rows[i - 1] || {}) ? '' : ' data-f="News only"'}` : ''} title="${span(shift(r.issue, -7), shift(r.issue, -1))}: ${plural(r.rounds, 'round')}${late(r) ? ', from news alone' : ''}" ${!i || r.issue.slice(0, 4) !== IX.rows[i - 1].issue.slice(0, 4) ? `data-y="${r.issue.slice(0, 4)}"` : ''}><i style="height:${Math.max(4, 100 * r.rounds / max).toFixed(0)}%"></i></a>`).join('')}</nav>`;
}
const arrow = d => `<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path d="${d > 0 ? 'M9 5l7 7-7 7' : 'M15 5l-7 7 7 7'}" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
const beside = d => { const i = IX.rows.findIndex(r => r.issue === P?.issue) + d; return IX.rows[i]?.issue; };
const turn = (d, l) => { const to = P && beside(d); return `<a class="turn" ${to ? `href="#/issues/${to}"` : 'aria-disabled="true"'} aria-label="${l}">${arrow(d)}</a>`; };

function record() {
  const r = P.record; if (!r) return ''; const HOW = { added: 'added', amount: 'amounts corrected', kind: 'kinds corrected', date: 'dates corrected', joined: 'counted twice, joined', gone: 'removed' };
  const ch = (a, b, f) => `${f(a)} → <b>${f(b)}</b>`;
  return `<dl><dt>Startups</dt><dd>${ch(r.before.startups, r.after.startups, num)}</dd><dd>${[['added', 'added'], ['gone', 'removed'], ['renamed', 'renamed or joined']].filter(([k]) => r.startups[k]).map(([k, l]) => btn('s-' + k, `${num(r.startups[k])} ${l}`)).join(' ')}</dd>
    <dt>Equity since 2015</dt><dd>${ch(r.before.equity, r.after.equity, usd)}</dd><dd>${Object.entries(HOW).filter(([k]) => r.rounds[k]).map(([k, l]) => btn('c-' + k, `${num(r.rounds[k])} ${l}`)).join(' ')}</dd></dl>
    <ol class="wk fix">${r.largest.map(x => `<li><div class="w"><a class="name" href="#/startup/${encodeURIComponent(x[0])}">${esc(x[1])}</a></div><div class="m">${esc(fix(x))}</div><time datetime="${x[6] || x[3] || ''}">${x[6] || x[3] ? long(x[6] || x[3]) : ''}</time><div class="s"><a href="${esc(x[9])}" target="_blank" rel="noopener">${esc(/sec\.gov/.test(x[9]) ? 'Form D' : host(x[9]))}</a></div></li>`).join('')}</ol>`;
}
const side = (a, k) => a == null ? k ? KIND[k] : '' : `${usd(a)} ${KIND[k] || ''}`.trim();
const fix = x => x[2] === 'added' ? `added, ${side(x[7], x[8])}` : ['gone', 'joined'].includes(x[2]) ? `${side(x[4], x[5])}, ${x[10] || 'removed'}` : x[2] === 'date' ? `${long(x[3])} → ${long(x[6])}` : `${side(x[4], x[5])} → ${side(x[7], x[8])}`;

function page() {
  const p = P, n = p.raised.length;
  root.innerHTML = `<header class="ihead"><div class="sheet"></div><div class="who"><p class="dateline">${turn(-1, 'Week before')}${turn(1, 'Week after')}</p><h1 tabindex="-1">${span(p.from, p.to)}</h1>
      <p class="figs"><span>${n ? btn('rounds', plural(n, 'round')) : 'No rounds'}</span>${p.equity ? `<span>${btn('eq', usd(p.equity))} equity</span>` : ''}${p.unstated ? `<span>${btn('un', usd(p.unstated))} mixed or not stated</span>` : ''}${p.exits.length ? `<span>${btn('exits', plural(p.exits.length, 'exit'))}</span>` : ''}${p.month.length ? `<span>${btn('month', plural(p.month.length, 'round'))} dated only ${esc(monthOf(p))}</span>` : ''}${p.whole.length ? `<span>${btn('funds', plural(p.whole.length, 'fund'), 1)}</span>` : ''}${p.first.length ? `<span>${btn('first', plural(p.first.length, 'new startup'))}</span>` : ''}</p>
      ${p.late ? `<p class="soft">SEC filings read through ${long(p.formd_through)}</p>` : ''}
      <div class="acts"><button class="btn" data-copy aria-expanded="false">Copy as text</button><button class="btn" data-print>Print</button></div></div></header>${strip()}
    <div class="ibody">
      ${part('Rounds', list('rounds', p.raised, r => row('rounds', r, startup(r), [esc(cap(what(r))), cap(who(r, esc, inv))].filter(Boolean).join('<br>') || '<span class="un">investors not named</span>', money(r))))}
      ${p.month.length ? part(`${monthOf(p)}, day not given`, list('month', p.month, r => row('rounds', r, startup(r), [esc(cap(what(r))), cap(who(r, esc, inv))].filter(Boolean).join('<br>') || '<span class="un">investors not named</span>', money(r)).replace(/<time .*?<\/time>/, '<time></time>'))) : ''}
      ${part('Exits', list('exits', p.exits, r => row('exits', r, startup(r), esc(r.label), r.amount ? usd(r.amount) : '')))}
      ${part('New startups', list('first', p.first, r => row('first', r, startup(r), r.via === 'award' ? esc(r.agency) : r.kind === 'equity' ? 'First round on record' : `First round on record, ${KIND[r.kind]}`, money(r))))}
      ${part('Funds', list('funds', p.whole, f => row('funds', f, `<span class="name">${esc(f.name)}</span><span>${esc(f.city)}</span>`, sought(f), sold(f))) + (p.deals.length ? `<p>${btn('deals', plural(p.deals.length, 'deal vehicle'), 1)}</p>` : ''))}
      ${part('Loans and other filings', list('other', p.other, r => row('rounds', r, startup(r), esc(cap(KIND[r.kind])), money(r))))}
      ${part('Awards', list('awards', p.awards, r => row('awards', r, startup(r), esc(r.agency), money(r)), 8))}
      ${p.finding ? part('Insight', `<p class="find">${esc(p.finding.headline)} ${btn('find', `${num(p.finding.rows.length)} records`)}</p>`) : ''}
      ${p.since.length ? part(`Changed since ${long(p.set)}`, `<ol class="wk fix">${p.since.map(c => { const r = c.new || c.old; return `<li><div class="w">${r.co ? co(r) : `<span class="name">${esc(r.name)}</span>`}</div><div class="m">${esc({ rounds: 'Round', exits: 'Exit', funds: 'Fund', first: 'New startup', awards: 'Award' }[c.what])}: ${esc(change(c))}</div><time datetime="${r.date}">${short(r.date)}</time><div class="s">${src(r)}</div></li>`; }).join('')}</ol>`) : ''}
      ${p.record ? part(`The record, ${short(p.record.from)} to ${short(p.record.to)}`, record()) : ''}
      <footer><span>Set ${long(p.set)}</span><a href="#/issues/all">Every week</a></footer>
    </div>`;
  document.title = `${span(p.from, p.to)} · TexAsterism`; sky(); root.querySelector('.weeks [aria-current]')?.scrollIntoView?.({ block: 'nearest', inline: 'center' });
}
function sky() {
  const ids = [...new Set([...P.raised, ...P.month, ...P.exits, ...P.first].map(r => r.co))], lit = new Set(ids.map(i => SKY.byId.get(i)?.n).filter(n => n != null)), host = root.querySelector('.sheet'); stage.mount(host, 'The sky with this week’s startups lit. The same names are listed below.');
  const s = host.getBoundingClientRect(), w = root.querySelector('.who').getBoundingClientRect(), wide = innerWidth >= 860;
  stage.show({ mode: 'sky', full: wide ? .7 : .92, rect: (W, H) => W < 860 ? { l: 14, r: W - 56, t: 26, b: H - 40 } : { l: 40, r: W - 92, t: 40, b: H - 46 }, cam: fullCam(), lit, faint: .2, boost: 2, litFloor: .85, names: wide ? 10 : 4, quiet: wide ? [w.left - s.left - 24, w.top - s.top - 20, w.width + 40, w.height + 44] : null, tip: starTip, onsize: () => {}, onpick: x => { if (x) location.hash = `#/startup/${x.id}`; } }, 0);
}

// ---- the lists behind the numbers ---------------------------------------------------------------------------------
const item = r => ({ name: r.name, href: r.co ? `#/startup/${r.co}` : '', meta: [P?.month.includes(r) ? monthOf(P) : short(r.date), r.city, r.label || r.agency || (r.kind && r.lead ? [what(r), who(r, P.name)].filter(Boolean).join(', ') : ''), r.target ? sought(r) : ''].filter(Boolean).join(', '), amount: r.amount == null ? 'not stated' : usd(r.amount), n: r.amount, url: r.src[0]?.[1] });
async function showRec() {
  const k = recKey(); if (!k || !P) return shut(); const own = { rounds: ['Rounds', P.raised], eq: ['Equity rounds', P.raised.filter(r => r.kind === 'equity')], un: ['Rounds, kind mixed or not stated', P.raised.filter(r => r.kind !== 'equity')], month: [P.month.length ? `${monthOf(P)}, day not given` : '', P.month], exits: ['Exits', P.exits], funds: ['Funds', P.whole], deals: ['Deal vehicles', P.deals], first: ['New startups', P.first], other: ['Loans and other filings', P.other], awards: ['Awards', P.awards] }[k], when = span(P.from, P.to);
  if (own?.[1].length) return records(own[0], when, own[1].map(item), { key: k });
  if (k === 'find' && P.finding) { const rows = P.finding.rows, flag = rows.some(r => r[5] === 1); return records(P.finding.headline, P.finding.finding, rows.map(r => ({ name: r[0], href: r[1] ? `#/startup/${r[1]}` : '', meta: [r[2], r[4]].filter(Boolean).join(', '), amount: r[3] ? usd(r[3]) : '', n: r[3], group: flag ? r[5] === 1 ? 'In the count' : 'In the total only' : undefined })), { key: k, groups: flag ? [['In the count', ''], ['In the total only', '']] : null }); }
  const [t, how] = [k[0], k.slice(2)]; if (!P.record || !/^[sc]-/.test(k)) return shut(); const id = P.issue, ch = await loadChanges(id); if (!root || P?.issue !== id || recKey() !== k) return; const title = { added: 'Added', gone: 'Removed', joined: 'Counted twice, joined', renamed: 'Renamed or joined', amount: 'Amounts corrected', kind: 'Kinds corrected', date: 'Dates corrected' }[how], sub = `${long(ch.from)} to ${long(ch.to)}`;
  if (t === 's') { const rows = ch.startups.filter(s => s[2] === how); return rows.length ? records(`Startups ${(title || '').toLowerCase()}`, sub, rows.map(s => ({ name: s[1], href: how === 'added' ? `#/startup/${s[0]}` : '', meta: s[3] })), { key: k }) : shut(); }
  const size = x => Math.max(x[4] || 0, x[7] || 0), rows = ch.rounds.filter(x => x[2] === how).sort((a, b) => size(b) - size(a)); return rows.length ? records(title, sub, rows.map(x => ({ name: x[1], href: `#/startup/${x[0]}`, meta: [x[6] || x[3] ? long(x[6] || x[3]) : 'no date', fix(x)].join(', '), amount: x[7] ?? x[4] ? usd(x[7] ?? x[4]) : 'not stated', n: x[7] ?? x[4], url: x[9] })), { key: k }) : shut();
}

// ---- every issue --------------------------------------------------------------------------------------------------
function all() {
  P = null; const by = new Map(); for (const r of [...IX.rows].reverse()) { const y = r.issue.slice(0, 4); (by.get(y) || by.set(y, []).get(y)).push(r); } document.title = 'Every week · TexAsterism';
  root.innerHTML = `<div class="ibody all"><h1 tabindex="-1">Every week</h1>${[...by].map(([y, rows]) => part(y, `<ol class="wk">${rows.map(r => `<li><div class="w"><a class="name" href="#/issues/${r.issue}">${span(shift(r.issue, -7), shift(r.issue, -1))}</a></div><div class="m">${[r.rounds || !(r.exits || r.funds) ? r.rounds ? plural(r.rounds, 'round') : 'No rounds' : '', r.exits && plural(r.exits, 'exit'), r.funds && plural(r.funds, 'fund filing')].filter(Boolean).join(', ')}</div><b>${r.equity ? `${usd(r.equity)} equity` : ''}</b></li>`).join('')}</ol>`)).join('')}</div>`;
}
function none(id) {
  P = null; const a = /^\d{4}-\d\d-\d\d$/.test(id) && !Number.isNaN(Date.parse(id)) && issueOf(id), from = a && shift(a, -7), to = a && shift(a, -1); document.title = 'Latest news · TexAsterism';
  root.innerHTML = `<div class="ibody all"><h1 tabindex="-1">No week at ${a ? span(from, to) : 'that address'}</h1><div class="acts">${a && a < IX.rows[0].issue ? `<a class="btn primary" href="#/explore?a.subject=rounds&a.date=${from}..${to}">Rounds of that week</a>` : ''}<a class="btn" href="#/issues">Newest week</a><a class="btn" href="#/issues/all">Every week</a></div></div>`;
}
async function copy(b) {
  const old = root.querySelector('.cited'); if (old) { old.remove(); b.setAttribute('aria-expanded', 'false'); return; } const t = text(P, `${location.href.split('#')[0]}#/issues/${P.issue}`), box = document.createElement('div'); box.className = 'cited'; box.innerHTML = `<div class="chead"><p role="status"></p></div><textarea readonly rows="8" aria-label="The week as text">${esc(t)}</textarea>`; b.closest('.acts').after(box); b.setAttribute('aria-expanded', 'true');
  let ok = false; try { await navigator.clipboard.writeText(t); ok = true; } catch { /* no permission: the text is selected instead */ } if (!box.isConnected) return; const ta = box.querySelector('textarea'); ta.focus({ preventScroll: true }); ta.select(); box.querySelector('p').textContent = ok ? 'Copied' : 'Press Ctrl C or Cmd C';
}
function keys(e) { if (!root || !P || e.metaKey || e.ctrlKey || e.altKey || /INPUT|TEXTAREA|SELECT|CANVAS/.test(document.activeElement.tagName) || document.querySelector('dialog[open]')) return; const to = e.key === 'ArrowLeft' ? beside(-1) : e.key === 'ArrowRight' ? beside(1) : null; if (to) { e.preventDefault(); location.hash = `#/issues/${to}`; } }

let seq = 0;
export async function render(main, id) {
  const me = ++seq; [IX] = await Promise.all([loadIndex(), loadSky(), css()]); if (me !== seq) return; was = bare(); main.innerHTML = '<article class="issue"></article>'; root = main.firstElementChild;
  root.onclick = e => { const t = e.target.closest('button'); if (!t) return; if (t.dataset.r) openRec(t.dataset.r); else if ('copy' in t.dataset) copy(t); else if ('print' in t.dataset) print(); };
  document.removeEventListener('keydown', keys); document.addEventListener('keydown', keys);
  if (id === 'all') return all(); let want = id || (IX.rows.findLast(r => r.rounds) || IX.rows.at(-1))?.issue; if (!IX.rows.some(r => r.issue === want)) { const c = /^\d{4}-\d\d-\d\d$/.test(want) && !Number.isNaN(Date.parse(want)) && issueOf(want); if (!c || !IX.rows.some(r => r.issue === c)) return none(want); want = c; }
  const p = await loadIssue(want); if (me !== seq || !root) return; P = p; page(); showRec();
}
export function update(main, id) { return root && bare() === was ? showRec() : render(main, id); }
export function leave() { seq++; root = null; P = null; shut(); document.removeEventListener('keydown', keys); stage.leave(); }
