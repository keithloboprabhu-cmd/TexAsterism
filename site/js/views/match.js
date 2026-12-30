// Investors in rounds like yours. The founder's words on top, how they were read under them, then the investors by a
// printed rule, each with the startups that put it there.
import { D, day, esc, indName, metroName, num, stageName, usd } from '../core.js';
import { SKY, loadSky } from '../sky.js';
import { fullCam, stage, starTip } from '../stage.js';
import { bare, openRec, recKey, records, shut } from '../records.js';
import { vocabulary } from '../ask.js';
import { empty, match, readParams, readWant, sizeText, wantParams, wider } from '../match.js';

let root, W = {}, M = null, V, text = '', unread = [], said = [], open = {}, was = '', shownN = 30, order = 'most';
const plural = (n, w) => `${num(n)} ${n === 1 ? w : w + 's'}`, either = a => a.length > 1 ? `${a.slice(0, -1).join(', ')} or ${a.at(-1)}` : a[0], src = u => /^https?:/.test(u || '') ? ` <a class="src" href="${esc(u)}" target="_blank" rel="noopener">source</a>` : '';
const item = v => r => ({ name: r.co.name, href: `#/startup/${r.co.id}`, meta: [day(r.date), r.stage === 'unstated' ? 'stage not stated' : stageName(r.stage), v ? (r.leads.includes(v.i) ? 'led' : r.leads.length ? 'joined' : 'no lead named') : ''].filter(Boolean).join(', '), amount: r.amount ? usd(r.amount) : 'not stated', n: r.amount ?? null, url: r.url, rk: `${r.co.id}|${r.date}` });
const btn = (k, t, blue) => `<button class="num ${blue ? 'b' : ''}" data-rec="${k}">${t}</button>`;
export const wantText = w => [w.stages ? `${either(w.stages.map(stageName))} rounds` : 'Equity rounds', w.size && `of ${sizeText(w.size)}`, w.inds && `in ${either(w.inds.map(k => D.industries.find(i => i.key === k).label))}`, w.metros && `in ${either(w.metros.map(metroName))}`, w.date && [w.date.from && `since ${day(w.date.from)}`, w.date.to && `until ${day(w.date.to)}`].filter(Boolean).join(' ')].filter(Boolean).join(' ');

function form() {
  const sel = (n, l, any, opts, cur) => `<select data-w="${n}" aria-label="${l}"><option value="">${any}</option>${cur?.length > 1 ? `<option value="${cur.join('|')}" selected>${esc(either(cur.map(k => opts.find(o => o[0] === k)?.[1])))}</option>` : ''}${opts.map(([k, t]) => `<option value="${k}" ${cur?.length === 1 && cur[0] === k ? 'selected' : ''}>${esc(t)}</option>`).join('')}</select>`;
  const sizes = [[5e5, '$500K'], [1e6, '$1M'], [2e6, '$2M'], [5e6, '$5M'], [1e7, '$10M'], [2e7, '$20M'], [5e7, '$50M'], [1e8, '$100M']], z = W.size, own = z && !sizes.some(s => s[0] === z.ask);
  return `<form class="ask-line"><input type="text" name="t" value="${esc(text)}" placeholder="${innerWidth < 860 ? 'Houston energy, $5M seed' : 'Houston energy startup raising a $5M seed'}" aria-label="Your raise in plain words: metro, industry, stage and size" autocomplete="off" enterkeyhint="search"><button class="btn primary">Find</button></form>
    <p class="pickline">${sel('stages', 'Stage', 'Any stage', D.stages.filter(s => !['unstated', 'other'].includes(s.key)).map(s => [s.key, s.label]), W.stages)} ${sel('inds', 'Industry', 'Any industry', D.industries.filter(i => i.key !== 'other').map(i => [i.key, i.label]), W.inds)} ${sel('metros', 'Metro', 'All of Texas', D.metros.map(m => [m.key, m.name]), W.metros)} <select data-w="size" aria-label="Size of the raise"><option value="">any size</option>${own ? `<option value="own" selected>${esc(z.ask ? 'about ' + usd(z.ask) : sizeText(z))}</option>` : ''}${sizes.map(([n, t]) => `<option value="${n}" ${z?.ask === n ? 'selected' : ''}>about ${t}</option>`).join('')}</select></p>`;
}
function page() {
  open = {}; const who = root.querySelector('.who'), body = root.querySelector('.dbody'), none = empty(W); M = none ? null : match(W, order);
  who.innerHTML = `<p class="dateline"><a href="#/investors">Investors</a></p><h1 tabindex="-1">Investors in rounds like yours</h1>${form()}
    ${unread.length ? `<p class="lead small" role="status"><b>Not used: “${esc(unread.join('”, “'))}”.</b> The records say nothing on it.</p>` : ''}${said.map(s => `<p class="lead small">${esc(s)}</p>`).join('')}
    ${none ? `<p class="lead small">${text ? 'No metro, industry, stage or size could be read in that. ' : ''}</p>` : ''}`;
  if (none) { body.innerHTML = ''; root.querySelector('.figcap').textContent = ''; scene(); return; }
  const { rows, rounds, unnamed, unknown } = M, name = wantText(W), named = rounds.filter(r => r.investors.length), wide = rows.length < 10 ? wider(W).filter(x => x[2] > rows.length).sort((a, b) => b[2] - a[2]) : [];
  open.named = [`${name}: investors named`, [...named].sort((a, b) => b.date.localeCompare(a.date)).map(item()), 'Newest first.']; open.unnamed = [`${name}: no investor named`, [...unnamed].sort((a, b) => b.date.localeCompare(a.date)).map(item()), 'Newest first. No public source found says who invested.']; open.unknown = ['Rounds that could not be checked', [...unknown].sort((a, b) => b.date.localeCompare(a.date)).map(item()), 'The metro and industry fit. No source states the stage, or the amount, so nothing says whether the round was like yours. Newest first.'];
  const lacks = [W.stages && 'stage', W.size && 'amount'].filter(Boolean).join(' or ');
  const miss = [unnamed.length ? `${btn('unnamed', num(unnamed.length))} more ${unnamed.length === 1 ? 'round names' : 'rounds name'} no investor.` : '', unknown.length ? `${btn('unknown', num(unknown.length))} more ${unknown.length === 1 ? 'does' : 'do'} not state ${unknown.length === 1 ? 'its' : 'their'} ${lacks}.` : ''].filter(Boolean).join(' ');
  body.innerHTML = `<section class="wide"><h2>${rows.length ? `${plural(rows.length, 'investor')} in ${btn('named', plural(named.length, 'round'))}` : 'No investor is named in a round like this'}</h2><p class="lede">${esc(name)}${rows.length ? `${rows.length > 1 ? ` <button class="plain" data-order>${order === 'most' ? 'Latest first' : 'Most startups first'}</button>` : ''}` : ''}</p><p class="soft miss">${miss}</p>
    ${rows.length ? `<ol class="mlist">${rows.slice(0, shownN).map((h, i) => { const k = 'i' + h.v.i, cap = 6; open[k] = [`${h.v.name}: rounds like yours`, h.rounds.map(item(h.v)), 'Newest first. An amount is the whole round, never this investor’s part.', h.v.name]; return `<li><div class="mwho"><a href="#/investor/${esc(h.v.id)}">${esc(h.v.name)}</a><span>${esc([h.v.city, h.v.state || h.v.country].filter(Boolean).join(', ') || 'Place not known')}</span></div><div class="mcos">${h.cos.slice(0, cap).map(([c, rs]) => `<span><a href="#/startup/${esc(c.id)}">${esc(c.name)}</a> ${esc([rs[0].stage === 'unstated' ? '' : stageName(rs[0].stage), rs[0].amount ? usd(rs[0].amount) : '', day(rs[0].date), rs[0].leads.includes(h.v.i) ? 'led' : ''].filter(Boolean).join(', '))}${rs.length > 1 ? `, and ${num(rs.length - 1)} more` : ''}${src(rs[0].url)}</span>`).join('')}${h.cos.length > cap ? `<span>${btn(k, `and ${plural(h.cos.length - cap, 'more startup')}`, true)}</span>` : ''}</div><div class="mn">${btn(k, plural(h.cos.length, 'startup'), true)}<span>latest ${day(h.last)}</span></div></li>`; }).join('')}</ol>${rows.length > shownN ? `<button class="btn" data-more>Show ${num(Math.min(50, rows.length - shownN))} more of ${num(rows.length)}</button>` : ''}` : ''}
    ${wide.length ? `<p class="lede widen">Few rounds fit every part. ${wide.map(([k, n, c]) => `<a href="#/match?${esc(wantParams(n))}${order === 'recent' ? '&order=recent' : ''}">Leave out the ${{ size: 'size', stages: 'stage', metros: 'metro', inds: 'industry' }[k]}</a> for ${plural(c, 'investor')}`).join('. ')}.</p>` : ''}</section>`;
  scene();
}
function scene() {
  const lit = M ? new Set(M.rounds.filter(r => r.investors.length).map(r => SKY.byId.get(r.co.id)?.n).filter(n => n != null)) : null, small = stage.T.W < 860, sheet = root.querySelector('.sheet').getBoundingClientRect(), who = root.querySelector('.who').getBoundingClientRect();
  stage.show({ mode: 'sky', full: small ? .92 : .7, rect: (w, h) => w < 860 ? { l: 14, r: w - 56, t: 30, b: h - 46 } : { l: 40, r: w - 92, t: 44, b: h - 52 }, cam: fullCam(), tally: true, lit, faint: lit ? .2 : .42, boost: lit && lit.size < 60 ? 1.6 : 1.2, quiet: small ? null : [who.left - sheet.left - 24, who.top - sheet.top - 20, who.width + 40, who.height + 20], names: small ? 4 : 10, tip: starTip, onsize: () => {}, onpick: s => { if (s) location.hash = `#/startup/${s.id}`; } }, 0);
}
function showRec() { const k = recKey(), o = k && open[k]; if (!o || !o[1].length) return shut(); records(o[0], o[3] || wantText(W), o[1], { key: k, note: o[2] }); }
function load(q) {
  V ||= vocabulary(D); text = q.get('ask') || ''; order = q.get('order') === 'recent' ? 'recent' : 'most'; unread = []; said = []; shownN = 30; W = readParams(q);
  if (text) { const r = readWant(text, V); W = r.want; unread = r.unread; said = r.said; } was = bare(); document.title = 'Investors in rounds like yours · Asterism';
}
export async function render(main, id, q) {
  await loadSky(); load(q); main.innerHTML = '<article class="dossier match"><header class="dhead"><div class="sheet"></div><div class="who"></div><p class="figcap"></p></header><div class="dbody"></div></article>'; root = main.firstElementChild;
  root.addEventListener('submit', e => { e.preventDefault(); const t = e.target.t.value.trim(); location.hash = t ? `#/match?ask=${encodeURIComponent(t).replace(/%20/g, '+')}` : '#/match'; });
  root.addEventListener('change', e => { const k = e.target.dataset.w; if (!k) return; const w = { ...W }, v = e.target.value; delete w[k]; if (v && k !== 'size') w[k] = v.split('|'); else if (v === 'own') w.size = W.size; else if (v) w.size = { min: +v / 2, max: +v * 2, ask: +v }; location.hash = `#/match?${wantParams(w)}${order === 'recent' ? '&order=recent' : ''}`; requestAnimationFrame(() => root?.querySelector(`[data-w="${k}"]`)?.focus()); });
  root.onclick = e => { const t = e.target.closest('button'); if (!t) return; if (t.dataset.rec) openRec(t.dataset.rec); else if ('order' in t.dataset) { const [p, s] = bare().split('?'), n = new URLSearchParams(s || ''); order === 'most' ? n.set('order', 'recent') : n.delete('order'); location.hash = `${p}?${n.toString().replace(/%7C/g, '|')}`; } else if ('more' in t.dataset) { shownN += 50; const y = main.scrollTop; page(); main.scrollTop = y; } };
  stage.mount(root.querySelector('.sheet'), 'The sky with the startups whose rounds are like yours lit.'); page(); showRec(); if (!text && empty(W) && innerWidth > 860) root.querySelector('.ask-line input').focus();
}
export function update(main, id, q) { if (root && bare() === was) return showRec(); if (!root) return render(main, id, q); shut(); load(q); page(); showRec(); }
export function leave() { root = null; shut(); stage.leave(); }
