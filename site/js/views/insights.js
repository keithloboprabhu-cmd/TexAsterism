// Insights: what moved, who invests, which startups stand out and what held up when tested, for one metro and industry.
import { D, dateText, day, indName, metroName, usd } from '../core.js';
import { loadSky } from '../sky.js';
import { bare, openRec, recKey, records, shut } from '../records.js';
import { esc, evidence, live, loadInsights, num, openList } from '../findings.js';
import { active, lists, money, newcomers } from '../intel.js';

let root, INS, on = '', want = {}, cutBy = 'inds', open = {}, was = '';
const css = () => document.getElementById('insights-css') ? Promise.resolve() : new Promise(ok => { const l = document.createElement('link'); l.id = 'insights-css'; l.rel = 'stylesheet'; l.href = 'css/insights.css'; l.onload = l.onerror = ok; document.head.append(l); });
const first = s => { const m = s.match(/^(.+?[.!?])\s+(?=[A-Z0-9])(.*)$/s); return m && m[1].length > 40 ? [m[1], m[2]] : [s, '']; };
const at = id => INS.insights.find(x => x.id === id), plural = (n, w) => `${num(n)} ${n === 1 ? w : w + 's'}`;
const btn = (k, t, blue) => `<button class="num${blue ? ' b' : ''}" data-rec="${esc(k)}">${t}</button>`;
const mon = d => d ? new Date(d + 'T12:00:00Z').toLocaleDateString('en-US', { month: 'short', year: 'numeric', timeZone: 'UTC' }) : '';
const where = c => [c.city || metroName(c.metroKey), c.inds.length && D.industries[c.inds[0]].key !== 'other' ? indName(c.inds[0]) : ''].filter(Boolean).join(', ');
const roundItem = r => ({ name: r.co.name, href: `#/startup/${r.co.id}`, meta: [dateText(r), where(r.co)].join(', '), amount: r.amount ? usd(r.amount) : 'not stated', n: r.amount, rk: `${r.co.id}|${r.date}` });
const byDate = rs => [...rs].sort((a, b) => b.date.localeCompare(a.date)).map(roundItem), bySize = rs => [...rs].sort((a, b) => b.amount - a.amount).map(roundItem);

// ---- the year's rounds, each line a pair of stars: a ring for the year before, a lit one for this year ----
function moved(M) {
  const rows = (M[cutBy] || M.inds || M.metros || []).slice(0, 10); if (!rows.length) return ''; const max = Math.max(...rows.flatMap(x => [x.a.length, x.b.length])), X = n => 100 * n / max, both = M.inds?.length && M.metros?.length;
  return `<section><header><h2>Where rounds are moving</h2>${both ? `<div class="seg" role="group" aria-label="Break down by"><button data-cut="inds" aria-pressed="${cutBy === 'inds'}">Industry</button><button data-cut="metros" aria-pressed="${cutBy === 'metros'}">Metro</button></div>` : ''}</header>
    <p class="key"><i class="ring"></i>Year before<i class="lit"></i>Year to ${day(M.end)}</p>
    <ol class="moves">${rows.map(x => { const a = X(x.a.length), b = X(x.b.length); open['m-' + x.k] = [`${x.name}: equity rounds`, [...bySize(x.a).map(i => ({ ...i, group: `Year to ${day(M.end)}` })), ...bySize(x.b).map(i => ({ ...i, group: 'Year before' }))], '', [[`Year to ${day(M.end)}`, usd(x.$a)], ['Year before', usd(x.$b)]]];
      return `<li><button data-rec="m-${x.k}"><span class="n">${esc(x.name)}</span><span class="line" aria-hidden="true"><i class="gap" style="left:${Math.min(a, b)}%;width:${Math.abs(a - b)}%"></i><i class="ring" style="left:${b}%"></i><i class="lit" style="left:${a}%"></i></span><span class="c">${num(x.b.length)} → <b>${plural(x.a.length, 'round')}</b></span><span class="d">${usd(x.$b)} → <b>${usd(x.$a)}</b></span></button></li>`; }).join('')}</ol></section>`;
}
const rowsShown = () => innerWidth < 860 ? 5 : 8;
function who(A, N) {
  const top = A.rows.slice(0, rowsShown()), fresh = N.rows.slice(0, rowsShown()); if (!top.length && !fresh.length) return '';
  const act = ({ v, rounds, led }) => { open['v-' + v.id] = [`${v.name}: rounds it is named in`, byDate(rounds), 'An amount is the whole round, never this investor’s part.']; return `<li><div><a href="#/investor/${v.id}">${esc(v.name)}</a><span>${[v.tx ? 'Texas' : v.region !== 'Unknown' ? v.region : '', led ? `led ${num(led)}` : ''].filter(Boolean).map(esc).join(', ')}</span></div>${btn('v-' + v.id, plural(rounds.length, 'round'), 1)}</li>`; };
  const neu = ({ v, cos }) => `<li><div><a href="#/investor/${v.id}">${esc(v.name)}</a><span>in ${cos.slice(0, 2).map(k => `<a href="#/startup/${k.c.id}">${esc(k.c.name)}</a>`).join(', ')}${cos.length > 2 ? ` and ${cos.length - 2} more` : ''}</span></div><time>${mon(cos.map(k => k.r?.date || '').sort().at(-1))}</time></li>`;
  open.active = ['Investors named in rounds', A.rows.map(x => ({ name: x.v.name, href: `#/investor/${x.v.id}`, meta: [x.v.tx ? 'Texas' : x.v.region !== 'Unknown' ? x.v.region : '', [...new Set(x.rounds.map(r => r.co.name))].join(', ')].filter(Boolean).join(': '), amount: plural(x.rounds.length, 'round'), n: x.rounds.length })), `${num(A.named)} of ${num(A.rounds)} rounds in these two years name an investor.`];
  open.fresh = ['New to Texas rounds', N.rows.flatMap(x => x.cos.map(k => ({ name: x.v.name, href: `#/investor/${x.v.id}`, meta: `in ${k.c.name}`, amount: mon(k.r?.date) }))), N.x?.finding];
  return `<section><header><h2>Who is investing</h2></header><div class="two">
    ${top.length ? `<div><h3>In the most rounds, past two years</h3><ol class="rows">${top.map(act).join('')}</ol><p>${btn('active', `All ${num(A.rows.length)}`, 1)}<span>${num(A.named)} of ${num(A.rounds)} rounds name an investor</span></p></div>` : ''}
    ${fresh.length ? `<div><h3>New to Texas in ${N.x.id.match(/\d{4}/)?.[0] || 'the past year'}</h3><ol class="rows">${fresh.map(neu).join('')}</ol><p>${btn('fresh', `All ${num(N.rows.length)}`, 1)}<span>First tracked Texas round, based elsewhere</span></p></div>` : ''}</div></section>`;
}
const SAY = { quietmoney: r => `Form D, ${mon(r.date)}`, gaps: r => `last raised ${mon(r.date)}`, awards: () => 'in awards', quiet: r => `last raised ${mon(r.date)}` };
function stand(L) {
  const some = L.filter(l => l.rows.length); if (!some.length) return '';
  return `<section><header><h2>Startups that stand out</h2></header><div class="two">${some.map(l => { open['l-' + l.k] = [l.title, l.rows.map(r => ({ name: r.c.name, href: `#/startup/${r.c.id}`, meta: [where(r.c), SAY[l.k](r)].filter(Boolean).join(', '), amount: r.amount ? usd(r.amount) : '', n: r.amount, ...(r.date ? { rk: `${r.c.id}|${r.date}` } : {}) })), l.x.finding];
    return `<div><h3>${l.title}</h3><ol class="rows">${l.rows.slice(0, 5).map(r => `<li><div><a href="#/startup/${r.c.id}">${esc(r.c.name)}</a><span>${esc(where(r.c))}</span></div><div class="v"><b>${r.amount ? usd(r.amount) : ''}</b><span>${SAY[l.k](r)}</span></div></li>`).join('')}</ol><p>${btn('l-' + l.k, `All ${num(l.rows.length)}`)}<a href="#/insights/${encodeURIComponent(l.x.id)}">How this was tested</a></p></div>`; }).join('')}</div></section>`;
}
function patterns() {
  const c = INS.counts;
  return `<section class="findings"><header><h2>What held up when tested</h2><p><button class="num b" data-side="rej">${num(c.comparisons_tried)} comparisons tested</button>, ${num(c.comparisons_shipped)} held up. ${num(c.single_facts_shipped)} single facts.${want.metro || want.ind ? ' Not narrowed by the choices above.' : ''}</p></header><p class="gone" data-gone role="status" hidden></p>
    <ol>${INS.insights.map(x => `<li data-id="${esc(x.id)}"><details><summary><h3>${esc(x.headline || x.question)}</h3></summary><div class="inside"><p>${live(first(x.finding)[0], x)}</p>${x.about.length > 1 ? `<div class="acts"><a class="btn" href="#/explore?finding=${encodeURIComponent(x.id)}">See them in the sky</a></div>` : ''}<div class="evidence">${first(x.finding)[1] ? `<p>${esc(first(x.finding)[1])}</p>` : ''}${evidence(x)}</div></div></details></li>`).join('')}</ol>${INS.insights.length ? '' : '<p class="gone">Nothing held this time.</p>'}</section>`;
}
const name = () => [want.metro && metroName(want.metro), want.ind && D.industries.find(i => i.key === want.ind).label].filter(Boolean).join(', ') || 'Texas';
function lead(M) {
  const n = M.a.length, b = M.b.length; if (!n && !b) return '<p class="lead">No equity round with a known amount in the past two years.</p>';
  const top = M.a.length > 4 && [...M.a].sort((x, y) => y.amount - x.amount)[0], big = top && top.amount / M.$a >= .2, ten = !big && n >= 30 && [...M.a].sort((x, y) => y.amount - x.amount).slice(0, 10).reduce((t, r) => t + r.amount, 0) / M.$a; open.now = [`${name()}: equity rounds, year to ${day(M.end)}`, bySize(M.a), 'Rounds with a known amount, largest first.']; open.was = [`${name()}: equity rounds, the year before`, bySize(M.b), 'Rounds with a known amount, largest first.'];
  return `<p class="lead">${n ? `<b class="g">${usd(M.$a)}</b> in equity across ${btn('now', plural(n, 'round'))} in the year to ${day(M.end).replace(/ /g, '\u00a0')}` : `No equity round in the year to ${day(M.end)}`}${b ? `, against ${usd(M.$b)} across ${btn('was', num(b))} the year before` : ''}.${big ? ` <a href="#/startup/${top.co.id}">${esc(top.co.name)}</a> alone raised ${usd(top.amount)}.` : ten >= .3 ? ` The ten largest made up ${Math.round(100 * ten)}% of the latest year.` : ''}</p>`;
}
function page() {
  open = {}; const M = money(D, want), opt = (k, l, cur) => `<option value="${k}"${k === cur ? ' selected' : ''}>${esc(l)}</option>`;
  root.innerHTML = `<header class="ihd"><h1 tabindex="-1">Insights</h1><div class="scope"><select data-w="metro" aria-label="Metro" class="${want.metro ? 'on' : ''}">${opt('', 'All of Texas', want.metro || '')}${D.metros.filter(m => m.key !== 'rest-of-texas').map(m => opt(m.key, m.name, want.metro)).join('')}</select><select data-w="ind" aria-label="Industry" class="${want.ind ? 'on' : ''}">${opt('', 'Every industry', want.ind || '')}${D.industries.filter(i => i.key !== 'other').map(i => opt(i.key, i.label, want.ind)).join('')}</select></div></header>
    ${lead(M)}${moved(M)}${who(active(D, want), newcomers(D, INS, want))}${stand(lists(D, INS, want))}${patterns()}`;
}
function read(q) { const m = q.get('m'), i = q.get('i'); want = { metro: D.metros.some(x => x.key === m) ? m : '', ind: D.industries.some(x => x.key === i) ? i : '' }; }
function list() { const k = recKey(); if (!k) return shut(); if (open[k]) return records(open[k][0], name(), open[k][1], { key: k, note: open[k][2], groups: open[k][3] }); const [id, key] = k.includes('~') ? k.split('~') : [on, k]; openList(at(id), key); }
function mark(id) { on = at(id) ? id : ''; const g = root.querySelector('[data-gone]'); g.hidden = !id || !!on; g.textContent = g.hidden ? '' : `“${id}” no longer holds.`; const li = on && root.querySelector(`[data-id="${CSS.escape(on)}"]`); if (li) { li.querySelector('details').open = true; li.scrollIntoView({ block: 'start' }); } else if (id) g.scrollIntoView({ block: 'center' }); }

export async function render(main, id, q) {
  [INS] = await Promise.all([loadInsights(), loadSky(), css()]); main.innerHTML = '<article class="insights"></article>'; root = main.firstElementChild; read(q); page(); was = bare(); mark(id); list();
  root.onclick = e => {
    const r = e.target.closest('[data-rec]'), c = e.target.closest('[data-cut]'), b = e.target.closest('[data-side]');
    if (r) return openRec(r.dataset.rec); if (c) { cutBy = c.dataset.cut; const s = c.closest('section'); s.outerHTML = moved(money(D, want)); root.querySelector(`[data-cut="${cutBy}"]`).focus(); return; }
    if (b) { const li = b.closest('[data-id]'); openRec(li ? `${li.dataset.id}~${b.dataset.side}` : b.dataset.side); }
  };
  root.onchange = e => { const w = e.target.dataset.w; if (!w) return; const n = { ...want, [w]: e.target.value }, p = [n.metro && `m=${n.metro}`, n.ind && `i=${n.ind}`].filter(Boolean).join('&'); history.pushState(null, '', `#/insights${p ? '?' + p : ''}`); want = n; on = ''; page(); was = bare(); mark(''); root.querySelector(`[data-w="${w}"]`).focus(); };
}
export function update(main, id, q) { if (bare() !== was) { const old = JSON.stringify(want); read(q); if (JSON.stringify(want) !== old) page(); was = bare(); mark(id); if (!id) main.scrollTop = 0; } list(); }
export function leave() { root = null; shut(); }
