// From one investor or startup to another through shared rounds: the shortest chain, drawn on the sky and read off
// step by step, each step naming its round and the source of it.
import { D, day, esc, num, stageName, usd } from '../core.js';
import { SKY, loadSky } from '../sky.js';
import { fullCam, stage, starTip } from '../stage.js';
import { bare, openRec, recKey, records, shut } from '../records.js';
import { cite, citeBtn } from '../cite.js';
import { findName, named, pathHref, readEnd, shortest } from '../path.js';

let root, a, b, P = null, was = '', open = {};
const plural = (n, w) => `${num(n)} ${n === 1 ? w : w + 's'}`, page = e => `#/${e.kind}/${esc(e.x.id)}`, link = e => `<a href="${page(e)}">${esc(e.x.name)}</a>`;
const kind = r => r.kind === 'debt' ? 'debt round' : r.kind === 'mixed' ? 'round of equity and debt' : 'round', what = r => ['unstated', 'other', null, undefined].includes(r.stage) ? kind(r) : `${stageName(r.stage)}${r.kind === 'debt' ? ' debt' : ''} round`;
const item = r => ({ name: r.co.name, href: `#/startup/${r.co.id}`, meta: [r.date ? day(r.date) : 'undated', what(r), r.investors.map(i => D.investors[i].name).join(', ')].join(', '), amount: r.amount ? usd(r.amount) : 'not stated', n: r.amount ?? null, url: r.url, rk: r.date ? `${r.co.id}|${r.date}` : null });
const label = e => { const clash = e.kind === 'startup' ? D.investors.some(v => v.name === e.x.name) : D.companies.some(c => c.label < 2 && c.name === e.x.name); return clash ? `${e.x.name} (${e.kind})` : e.x.name; };
const source = r => /^https?:/.test(r.url || '') ? ` <a class="src" href="${esc(r.url)}" target="_blank" rel="noopener">source</a>` : ' No source link.';
const said = r => [r.amount ? usd(r.amount) : 'amount not stated', r.date ? day(r.date) : 'undated'].join(', ');

function step({ from, to, r }) {
  const end = [from, to].find(e => e.kind === 'startup'); return end ? `The ${esc(what(r))} of ${link(end)} names ${link(end === from ? to : from)}: ${said(r)}.${source(r)}` : `Both are named in the ${esc(what(r))} of <a href="#/startup/${esc(r.co.id)}">${esc(r.co.name)}</a>: ${said(r)}.${source(r)}`;
}
function draw() {
  open = {}; P = a && b ? shortest(a, b) : null; const same = a && b && a.x === b.x, both = a && b && !same, lone = both && !P ? [a, b].filter(e => !named(e).length) : [];
  if (P) open.steps = [`Rounds from ${a.x.name} to ${b.x.name}`, P.steps.map(s => item(s.r)), 'In the order of the chain. An amount is the whole round, never one investor’s part.'];
  root.querySelector('.who').innerHTML = `<p class="dateline"><a href="#/investors">Investors</a></p><h1 tabindex="-1">${both ? `${esc(a.x.name)} <span class="amp">to</span> ${esc(b.x.name)}` : 'A path through shared rounds'}</h1>
    <p class="lead">${P ? `The shortest chain between them is <button class="num b" data-rec="steps">${plural(P.steps.length, 'round')}</button>.` : same ? 'Those are the same. Name two different investors or startups.' : both ? 'No chain of tracked rounds joins them.' : 'Name two investors or startups. The answer is the shortest chain of tracked rounds between them.'}</p>
    <form class="ends"><label>From <input name="a" list="ends-list" value="${a ? esc(label(a)) : ''}" autocomplete="off" spellcheck="false" placeholder="An investor or startup"></label><label>To <input name="b" list="ends-list" value="${b ? esc(label(b)) : ''}" autocomplete="off" spellcheck="false" placeholder="An investor or startup"></label><datalist id="ends-list"></datalist><span class="citerow"><button class="btn primary">Trace</button>${both ? citeBtn() : ''}</span></form>`;
  root.querySelector('.dbody').innerHTML = P ? `<section class="wide"><h2>Step by step</h2><ol class="chain">${node(P.steps[0].from)}${P.steps.map(s => `<li class="hop">${step(s)}</li>${node(s.to)}`).join('')}</ol><p class="soft">Being in one round is not proof that people know each other. ${P.only ? 'No other chain of tracked rounds is this short.' : 'Other chains are as short; this is the one whose oldest round is most recent.'} Rounds that name no investor, as Form D filings do not, cannot join anyone, so a shorter chain may exist.</p></section>`
    : both ? `<section class="wide"><p class="lede">${lone.length ? `${lone.map(e => e.kind === 'investor' ? `${link(e)} is named in no tracked round` : `No tracked round of ${link(e)} names an investor`).join('. ')}, so nothing can lead from there.` : 'Each is in tracked rounds, but no run of shared investors leads from one to the other.'} Rounds that name no investor, as Form D filings do not, cannot join anyone, so a chain may exist that is not on record.</p></section>` : '';
  root.querySelector('.dbody').hidden = !both; root.querySelector('.figcap').textContent = P ? 'Gold: startups. Blue: investors.' : ''; scene();
}
const node = e => `<li class="${e.kind}"><b>${link(e)}</b> <span>${esc(e.kind === 'investor' ? [e.x.city, e.x.state || e.x.country].filter(Boolean).join(', ') || 'investor' : [e.x.city, 'startup'].filter(Boolean).join(', '))}</span></li>`;

// The chain as points: a startup stands at its star; an investor has no place in the sky, so it stands between the two
// startups whose rounds it joins, or beside the only one.
function chain() {
  if (!P) return []; const T = stage.T, small = T.W < 860, L = small ? 20 : root.querySelector('.who').getBoundingClientRect().right - root.querySelector('.sheet').getBoundingClientRect().left + 24, R = T.W - (small ? 60 : 110), at = c => { const s = SKY.byId.get(c.id); return s && { x: s.x1, y: s.y1, star: s }; }, out = [], add = (e, p) => out.push({ e, ...p }), stars = P.steps.map(s => at(s.r.co)), d = small ? 34 : 64;
  const clear = p => ({ x: Math.max(L, Math.min(R, p.x)), y: Math.max(small ? 26 : 54, Math.min(T.H - 90, p.y)) });
  P.steps.forEach((s, i) => {
    const X = stars[i], Y = stars[i + 1], prev = stars[i - 1]; if (!X) return;
    if (!i && s.from.kind === 'investor') { const to = Y && Y !== X ? Y : { x: X.x + 1, y: X.y }, k = Math.hypot(X.x - to.x, X.y - to.y) || 1; add(s.from, clear({ x: X.x + (X.x - to.x) / k * d, y: X.y + (X.y - to.y) / k * d - d * .4 })); }
    if (!prev || prev.star !== X.star || out.at(-1)?.e.kind !== 'startup') add({ kind: 'startup', x: s.r.co }, X);
    if (s.to.kind === 'investor') add(s.to, clear(Y ? Math.hypot(Y.x - X.x, Y.y - X.y) > d ? { x: (X.x + Y.x) / 2, y: (X.y + Y.y) / 2 } : { x: (X.x + Y.x) / 2 + d * .5, y: Math.min(X.y, Y.y) - d } : { x: X.x + d, y: X.y - d * .8 }));
  }); return out;
}
function scene() {
  const small = stage.T.W < 860, sheet = root.querySelector('.sheet').getBoundingClientRect(), who = root.querySelector('.who').getBoundingClientRect(), cos = P ? P.steps.map(s => s.r.co) : [a, b].filter(e => e?.kind === 'startup').map(e => e.x), lit = cos.length ? new Set(cos.map(c => SKY.byId.get(c.id)?.n).filter(n => n != null)) : null; let ps = [], boxes = [];
  const place = () => { ps = chain(); const g = stage.canvas.getContext('2d'); g.font = '500 13px Inter, system-ui, sans-serif'; boxes = []; for (const p of ps.filter(p => p.e.kind === 'investor')) { const w = g.measureText(p.e.x.name).width, W = stage.T.W, spots = [[p.x + 11, p.y], [p.x - 11 - w, p.y], [p.x - w / 2, p.y - 17], [p.x - w / 2, p.y + 17]].map(([x, y]) => [x, y, [x - 3, y - 9, x + w + 3, y + 9]]), hit = q => boxes.some(o => q[0] < o[2] && q[2] > o[0] && q[1] < o[3] && q[3] > o[1]) || ps.some(o => o !== p && o.x > q[0] - 6 && o.x < q[2] + 6 && o.y > q[1] - 4 && o.y < q[3] + 4), s = spots.find(s => s[2][0] > 6 && s[2][2] < W - 6 && !hit(s[2])) || spots[2]; p.lx = Math.max(6, Math.min(W - w - 6, s[0])); p.ly = s[1]; boxes.push([p.lx - 3, p.ly - 9, p.lx + w + 3, p.ly + 9]); } return ps; };
  stage.show({ mode: 'sky', full: small ? .92 : .7, rect: (w, h) => w < 860 ? { l: 14, r: w - 56, t: 30, b: h - 46 } : { l: 40, r: w - 92, t: 44, b: h - 52 }, cam: fullCam(), lit, faint: lit ? .16 : .42, boost: 1.9, quiet: small ? null : [who.left - sheet.left - 24, who.top - sheet.top - 20, who.width + 40, who.height + 20], names: small ? 6 : 12, tip: s => s.kind === 'investor' ? `<b>${esc(s.name)}</b><span>Investor</span>` : starTip(s), onsize: () => {},
    extras: () => place().filter(p => p.e.kind === 'investor').map((p, i) => ({ key: 'n' + p.e.x.id, kind: 'investor', id: p.e.x.id, name: p.e.x.name, x: p.x, y: p.y, r: 6, a: 1, h: i / 9 })), get avoid() { return boxes; },
    under: (e, pen) => { if (ps.length < 2) return; const g = pen.g, seg = ps.slice(1).map((p, i) => Math.hypot(p.x - ps[i].x, p.y - ps[i].y)), all = seg.reduce((s, x) => s + x, 0); let left = all * e; g.globalAlpha = 1; g.strokeStyle = pen.C('--ink'); g.lineWidth = 1.5; g.lineJoin = 'round'; g.beginPath(); g.moveTo(ps[0].x, ps[0].y); for (let i = 0; i < seg.length && left > 0; i++) { const k = Math.min(1, left / (seg[i] || 1)); g.lineTo(ps[i].x + (ps[i + 1].x - ps[i].x) * k, ps[i].y + (ps[i + 1].y - ps[i].y) * k); left -= seg[i]; } g.stroke(); },
    over: (e, pen) => { for (const p of ps) if (p.lx != null) { pen.g.globalAlpha = e; pen.text(p.e.x.name, p.lx, p.ly, { size: 13, weight: 500, color: '--ink', halo: true }); } pen.g.globalAlpha = 1; },
    onpick: s => { if (s) location.hash = s.kind === 'investor' ? `#/investor/${s.id}` : `#/startup/${s.id}`; } }, P ? 900 : 0);
}
function showRec() { const k = recKey(), o = k && open[k]; if (!o) return shut(); records(o[0], '', o[1], { key: k, note: o[2] }); }
function citeParts() {
  const text = s => `${s.from.x.name} and ${s.to.x.name}, ${what(s.r)} of ${s.r.co.name} (${said(s.r)})`;
  return { sentence: P ? `The shortest chain of tracked rounds from ${a.x.name} to ${b.x.name}: ${P.steps.map(text).join('; ')}.` : `No chain of tracked rounds joins ${a.x.name} and ${b.x.name}.`, numbers: P ? [`rounds in the chain: ${P.steps.length}`] : [], counted: 'A step is one round of a tracked startup that names both investors, or one of the startup’s own rounds at an end that is a startup. Being in one round is not proof that people know each other. Rounds that name no investor cannot join anyone.', sources: P ? [...new Set(P.steps.map(s => s.r.url).filter(Boolean))] : ['news and press releases'], asOf: D.meta.as_of, link: location.href.split('#')[0] + bare() };
}
function load(id) { [a, b] = String(id || '').split(',').map(readEnd); a ||= null; b ||= null; if (!a && b) { a = b; b = null; } was = bare(); document.title = `${a && b ? `${a.x.name} to ${b.x.name}` : 'Paths'} · Asterism`; }
export async function render(main, id) {
  await loadSky(); load(id); main.innerHTML = '<article class="dossier path"><header class="dhead"><div class="sheet"></div><div class="who"></div><p class="figcap"></p></header><div class="dbody"></div></article>'; root = main.firstElementChild;
  root.addEventListener('input', e => { if (!e.target.list) return; e.target.setCustomValidity(''); const t = e.target.value.trim().toLowerCase(); if (t.length < 2) return; const rank = n => { n = n.toLowerCase(); return n.startsWith(t) ? 0 : n.includes(' ' + t) ? 1 : 9; }, hit = (l, k, w) => l.map(x => [rank(x.name), -w(x), { kind: k, x }]).filter(h => h[0] < 9).sort((p, q) => p[0] - q[0] || p[1] - q[1]).slice(0, 7); root.querySelector('datalist').innerHTML = [...hit(D.investors, 'investor', v => v.n_tx || 0), ...hit(D.companies.filter(c => c.label < 2), 'startup', c => c.equity || 0)].sort((p, q) => p[0] - q[0]).map(h => `<option value="${esc(label(h[2]))}">${h[2].kind}</option>`).join(''); });
  root.addEventListener('submit', e => { e.preventDefault(); const f = e.target, got = ['a', 'b'].map(k => { const v = f[k].value.trim(), hit = v && findName(v); f[k].setCustomValidity(hit ? '' : v ? 'No tracked investor or startup by that name' : 'Name an investor or a startup'); return hit; }); if (!got[0] || !got[1]) return f.reportValidity(); location.hash = pathHref(...got); });
  root.onclick = e => { const t = e.target.closest('button'); if (!t) return; if (t.dataset.rec) openRec(t.dataset.rec); else if ('cite' in t.dataset) cite(t, citeParts()); };
  stage.mount(root.querySelector('.sheet'), a && b ? `The sky with the chain from ${a.x.name} to ${b.x.name} drawn as a line. The same chain is listed below.` : 'The sky'); draw(); showRec(); if (!b && innerWidth > 860) root.querySelector(a ? '[name=b]' : '[name=a]').focus();
}
export function update(main, id, q) { if (root && bare() === was) return showRec(); return render(main, id, q); }
export function leave() { root = null; shut(); stage.leave(); }
