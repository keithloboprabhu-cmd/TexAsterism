// Two or three investors side by side: the same measures in the same order, and the startups they share, by name.
// Each investor keeps one colour in the sky, in the table and in the list; a shared startup is white.
import { D, day, esc, indName, metroName, num, stageName, usd } from '../core.js';
import { SKY, loadSky } from '../sky.js';
import { fullCam, stage, starTip } from '../stage.js';
import { bare, openRec, recKey, records, shut } from '../records.js';
import { cite, citeBtn } from '../cite.js';

const INK = ['--brand', '--sage', '--violet'];
let root, vs = [], P = [], open = {}, was = '';
const plural = (n, w) => `${num(n)} ${n === 1 ? w : w + 's'}`, pct = (a, b) => b ? `${Math.round(100 * a / b)}%` : '';
const coItem = c => ({ name: c.name, href: `#/startup/${c.id}`, meta: [c.city, indName(c.inds[0])].filter(Boolean).join(', '), amount: c.equity ? usd(c.equity) : 'no equity round found', n: c.equity || 0 });
const rItem = v => r => ({ name: r.co.name, href: `#/startup/${r.co.id}`, meta: [day(r.date), r.stage === 'unstated' ? '' : stageName(r.stage), r.leads.includes(v.i) ? 'led' : r.leads.length ? 'joined' : 'no lead named'].filter(Boolean).join(', '), amount: r.amount ? usd(r.amount) : 'not stated', n: r.amount ?? null, url: r.url, rk: r.date ? `${r.co.id}|${r.date}` : null });
// everything the page says about one investor, counted once
function profile(v) {
  const today = D.meta.as_of, cos = [...new Set(v.links.map(l => l.co))].filter(c => c.label < 2), rs = D.rounds.filter(r => r.investors.includes(v.i) && r.co.label < 2 && (!r.date || r.date <= today)).sort((a, b) => (b.date || '').localeCompare(a.date || ''));
  const named = rs.filter(r => r.leads.length), led = rs.filter(r => r.leads.includes(v.i)), dated = rs.filter(r => r.date), eq = cos.filter(c => c.equity > 0).sort((a, b) => b.equity - a.equity);
  const top = key => { const m = new Map(); for (const c of cos) for (const k of [].concat(key(c))) m.set(k, (m.get(k) || []).concat(c)); return [...m].sort((a, b) => b[1].length - a[1].length)[0]; };
  return { v, cos, rs, named, led, first: dated.at(-1), last: dated[0], median: eq.length ? eq[Math.floor(eq.length / 2)] : null, sector: top(c => c.inds.length ? c.inds : [-1]), metro: top(c => c.metroKey), exits: cos.filter(c => ['acquired', 'public'].includes(c.statusName)) };
}
const ids = id => [...new Set(String(id || '').split(',').map(decodeURIComponent).filter(i => D.invById.has(i)))].slice(0, 3);
const here = list => `#/compare/${list.map(encodeURIComponent).join(',')}`;

function page() {
  open = {}; const names = P.map(p => p.v.name), both = c => P.filter(p => p.cos.includes(c)), all = [...new Set(P.flatMap(p => p.cos))], shared = all.filter(c => both(c).length > 1).sort((a, b) => both(b).length - both(a).length || b.equity - a.equity);
  const cell = (k, text, title, sub, items, note) => { if (!items.length) return `<span class="un">${text}</span>`; open[k] = [title, sub, items, note]; return `<button class="num" data-rec="${k}">${text}</button>`; };
  const rows = [
    ['Tracked Texas startups', (p, i) => cell(`cos${i}`, num(p.cos.length), `Startups linked to ${p.v.name}`, p.v.name, [...p.cos].sort((a, b) => b.equity - a.equity).map(coItem), 'Most equity first.')],
    ['Rounds that name it', (p, i) => cell(`rs${i}`, num(p.rs.length), `Rounds that name ${p.v.name}`, p.v.name, p.rs.map(rItem(p.v)), 'Newest first. An amount is the whole round, never this investor’s part.')],
    ['Lead', (p, i) => p.named.length ? `${cell(`led${i}`, num(p.led.length), `Rounds ${p.v.name} led`, p.v.name, p.led.map(rItem(p.v)), 'Newest first.')} of the ${cell(`nm${i}`, num(p.named.length), `Rounds naming a lead, with ${p.v.name} in them`, p.v.name, [...p.named].sort((a, b) => p.led.includes(b) - p.led.includes(a)).map(r => ({ ...rItem(p.v)(r), group: p.led.includes(r) ? 'Led by it' : 'Led by another' })), '')} that name a lead <small>${pct(p.led.length, p.named.length)}</small>` : '<span class="un">no round names a lead</span>'],
    ['Largest sector', p => p.sector ? `${esc(p.sector[0] < 0 ? 'Not classified' : indName(p.sector[0]))} <small>${num(p.sector[1].length)} of ${num(p.cos.length)}</small>` : '<span class="un">none</span>'],
    ['Largest metro', p => p.metro ? `${esc(metroName(p.metro[0]))} <small>${num(p.metro[1].length)} of ${num(p.cos.length)}</small>` : '<span class="un">none</span>'],
    ['Acquired or public', (p, i) => cell(`ex${i}`, num(p.exits.length), `${p.v.name}: acquired or public`, p.v.name, p.exits.map(coItem), '')],
    ['First tracked deal', p => p.first ? `${p.first.date.slice(0, 4)} <small>${esc(p.first.co.name)}</small>` : '<span class="un">no dated round</span>'],
    ['Latest tracked deal', p => p.last ? `${day(p.last.date)} <small>${esc(p.last.co.name)}</small>` : '<span class="un">no dated round</span>'],
    ['Median startup has raised', p => p.median ? `${usd(p.median.equity)} <small>whole-company total</small>` : '<span class="un">not known</span>'],
  ];
  if (shared.length) open.shared = [`Startups ${names.join(' and ')} share`, names.join(', '), shared.map(c => ({ ...coItem(c), meta: both(c).map(p => p.v.name).join(' and ') })), 'A startup is shared when two of them are on its record. It does not mean they invested in the same round.'];
  const role = (p, c) => { const rs = p.rs.filter(r => r.co === c && r.date), r = rs.at(-1); return r ? `${r.leads.includes(p.v.i) ? 'led' : 'in'} ${r.date.slice(0, 4)}${rs.length > 1 ? `, ${rs.length} rounds` : ''}` : 'listed, no dated round'; };
  const others = D.investors.filter(x => x.n_tx > 1 && !vs.includes(x.id)).sort((a, b) => b.n_tx - a.n_tx);
  root.querySelector('.who').innerHTML = `<p class="dateline"><a href="#/investors">Investors</a>, side by side</p><h1 tabindex="-1">${P.map((p, i) => `<span class="cname" style="--c:var(${INK[i]})">${esc(p.v.name)}</span>`).join('<span class="amp"> and </span>')}</h1>
    <p class="lead">${shared.length ? `They share <button class="num" data-rec="shared">${plural(shared.length, 'tracked Texas startup')}</button>${P.length > 2 ? `; ${num(shared.filter(c => both(c).length === P.length).length)} are on all three records` : ''}.` : 'No tracked Texas startup is on more than one of their records.'}</p>
    <div class="acts">${citeBtn()}${P.length < 3 ? '<button class="btn" data-add>Add an investor</button>' : ''}</div>
    <form class="adder" hidden><input list="cmp-list" name="v" placeholder="Name an investor" aria-label="Investor to add" autocomplete="off"><datalist id="cmp-list">${others.slice(0, 600).map(x => `<option value="${esc(x.name)}">`).join('')}</datalist><button class="btn">Add</button></form>`;
  root.querySelector('.dbody').innerHTML = `<section class="wide"><h2>The same measures</h2><div class="cmp" style="--n:${P.length}" role="table" aria-label="The investors compared"><div class="chead" role="row"><span role="columnheader"></span>${P.map((p, i) => `<span role="columnheader" style="--c:var(${INK[i]})"><a href="#/investor/${p.v.id}">${esc(p.v.name)}</a>${P.length > 1 ? `<button class="x" data-drop="${p.v.id}" aria-label="Remove ${esc(p.v.name)} from the comparison">×</button>` : ''}</span>`).join('')}</div>${rows.map(([l, f]) => `<div class="crow" role="row"><span role="rowheader">${l}</span>${P.map((p, i) => `<span role="cell">${f(p, i)}</span>`).join('')}</div>`).join('')}</div><p class="soft">Each figure counts what the records show for one investor. Only rounds that say who led can show a lead, so “of the rounds that name a lead” is the fair base. Nothing here ranks them.</p></section>
    <section class="wide"><h2>Startups they share</h2>${shared.length ? `<ol class="shared">${shared.slice(0, 40).map(c => `<li><a href="#/startup/${c.id}">${esc(c.name)}</a><span>${esc([c.city || metroName(c.metroKey), indName(c.inds[0])].filter(Boolean).join(', '))}</span><em>${both(c).map(p => `<i style="--c:var(${INK[P.indexOf(p)]})">${esc(p.v.name)}: ${role(p, c)}</i>`).join('')}</em><b>${c.equity ? usd(c.equity) : '<span class="un">none known</span>'}</b></li>`).join('')}</ol>${shared.length > 40 ? `<button class="btn" data-rec="shared">All ${num(shared.length)}</button>` : ''}<p class="soft">The amount is all the equity the startup has raised, not what either put in. Sharing a startup is not the same as investing together.</p>` : '<p class="lede">None found. Investors are known from news of rounds and from their own portfolio pages; a Form D filing never names them, so a shared startup can be missing.</p>'}</section>`;
  scene(shared);
}
function scene(shared) {
  const of = new Map(); P.forEach((p, i) => p.cos.forEach(c => { const s = SKY.byId.get(c.id); if (s) of.set(s.n, of.has(s.n) ? -1 : i); }));
  const W = stage.T.W, small = W < 860, sheet = root.querySelector('.sheet').getBoundingClientRect(), who = root.querySelector('.who').getBoundingClientRect(), lit = new Set(of.keys()), sh = new Set(shared.map(c => c.id));
  stage.show({ mode: 'sky', full: small ? .92 : .7, rect: (w, h) => w < 860 ? { l: 14, r: w - 56, t: 30, b: h - 46 } : { l: 40, r: w - 92, t: 44, b: h - 52 }, cam: fullCam(), tally: true, lit, faint: .18, boost: 1.5, ink: s => of.get(s.n) === -1 ? '--ink' : INK[of.get(s.n)] || '--steel', quiet: small ? null : [who.left - sheet.left - 24, who.top - sheet.top - 20, who.width + 40, who.height + 20], names: small ? 4 : 10, tip: starTip, onsize: () => {},
    onpick: s => { if (s) location.hash = `#/startup/${s.id}`; } }, 0);
  root.querySelector('.figcap').innerHTML = P.map((p, i) => `<span class="k" style="--c:var(${INK[i]})">${esc(p.v.name)}</span>`).join('') + (sh.size ? '<span class="k" style="--c:var(--ink)">on more than one record</span>' : '');
}
function showRec() { const k = recKey(), o = k && open[k]; if (!o) return shut(); records(o[0], o[1], o[2], { key: k, note: o[3], groups: o[2].some(x => x.group) ? [['Led by it', ''], ['Led by another', '']] : null }); }
function citeParts() {
  const all = [...new Set(P.flatMap(p => p.cos))], shared = all.filter(c => P.filter(p => p.cos.includes(c)).length > 1);
  return { sentence: `${P.map(p => p.v.name).join(' and ')} share ${plural(shared.length, 'tracked Texas startup')}${shared.length ? `: ${shared.slice(0, 8).map(c => c.name).join(', ')}${shared.length > 8 ? ' and others' : ''}` : ''}.`, numbers: P.map(p => `${p.v.name}: ${plural(p.cos.length, 'tracked Texas startup')}, named in ${plural(p.rs.length, 'round')}${p.named.length ? `, lead in ${num(p.led.length)} of the ${num(p.named.length)} that name a lead` : ''}`),
    counted: 'A startup is on an investor’s record when a round naming the investor, or the investor’s own portfolio page, lists it. Unconfirmed startups are left out. Form D filings never name investors, so these lists can be short.', sources: ['news and press releases', 'investors’ own portfolio pages'], asOf: D.meta.as_of, link: location.href.split('#')[0] + bare() };
}
export async function render(main, id) {
  await loadSky(); vs = ids(id); P = vs.map(i => profile(D.invById.get(i))); document.title = `${P.map(p => p.v.name).join(' and ') || 'Compare'} · Asterism`;
  if (!P.length) { main.innerHTML = '<p class="empty">Name two investors to set side by side, from any investor’s page. <a href="#/investors">All investors</a></p>'; root = null; return; }
  main.innerHTML = '<article class="dossier compare"><header class="dhead"><div class="sheet"></div><div class="who"></div><p class="figcap"></p></header><div class="dbody"></div></article>'; root = main.firstElementChild; was = bare();
  root.onclick = e => { const t = e.target.closest('button'); if (!t) return; const d = t.dataset; if (d.rec) openRec(d.rec); else if ('cite' in d) cite(t, citeParts()); else if ('add' in d) { const f = root.querySelector('.adder'); f.hidden = !f.hidden; if (!f.hidden) f.v.focus(); } else if (d.drop) location.hash = here(vs.filter(i => i !== d.drop)); };
  root.addEventListener('submit', e => { e.preventDefault(); const name = e.target.v.value.trim().toLowerCase(), hit = D.investors.find(x => x.name.toLowerCase() === name) || D.investors.filter(x => x.name.toLowerCase().includes(name)).sort((a, b) => b.n_tx - a.n_tx)[0]; if (name && hit && !vs.includes(hit.id)) location.hash = here([...vs, hit.id]); else { e.target.v.setCustomValidity(name && !hit ? 'No tracked investor by that name' : ''); e.target.v.reportValidity(); e.target.v.oninput = () => e.target.v.setCustomValidity(''); } });
  stage.mount(root.querySelector('.sheet'), `The sky with the startups of ${P.map(p => p.v.name).join(' and ')} lit, each investor in its own colour.`); page(); showRec();
}
export function update(main, id, q) { if (bare() === was && root) return showRec(); return render(main, id, q); }
export function leave() { root = null; shut(); stage.leave(); }
