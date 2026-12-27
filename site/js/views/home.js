// The front door, in three layouts that share one map and one set of filters.
//   horizon: the map under a night sky, with the metro skyline along the bottom
//   console: every instrument at once
//   atlas:   the map beside a record list that follows what is on screen
import { D, F, badge, coLink, day, esc, group, href, indName, num, pct, sel, sum, uniq, usd } from '../core.js';
import { bars, openLedger, opener } from '../ui.js';
import { skyline } from '../skyline.js';
import * as map from './map.js';
import { drawArcs, lower48 } from './flow.js';

export const layout = () => document.body.dataset.layout || 'horizon';
let sky = null, offs = [], mode = null, usP;
const on = (name, fn) => { addEventListener(name, fn); offs.push(() => removeEventListener(name, fn)); };
function pickMetro(k) { window.wc.setFilters(f => { f.metros.has(k) ? f.metros.delete(k) : f.metros.add(k); }); }

export async function render(main) {
  mode = layout();
  if (mode === 'console') return renderConsole(main);
  if (mode === 'atlas') return renderAtlas(main);
  main.innerHTML = '<div class="home-map"></div>';
  const box = main.firstChild;
  const ready = map.render(box);
  const band = document.createElement('div'); band.className = 'horizon'; box.querySelector('.mapwrap').append(band);
  const note = document.createElement('p'); note.className = 'sky-note'; note.textContent = 'West to east. Each light is one tracked startup.'; band.append(note);
  const holder = document.createElement('div'); holder.className = 'sky-holder'; band.append(holder);
  sky = skyline(holder, pickMetro);
  on('caprock:paint', e => sky.set(e.detail.cos, e.detail.year));
  if (map.last) sky.set(map.last.cos, map.last.year);
  return ready;
}

// ---- atlas -----------------------------------------------------------------------------------------
async function renderAtlas(main) {
  main.innerHTML = '<div class="atlas"><div class="home-map"></div><aside class="atlas-list" aria-label="Startups in the visible map area"><header><h2></h2><p></p></header><ol></ol></aside></div>';
  const list = main.querySelector('.atlas-list');
  const fill = () => {
    const m = map.current(), last = map.last; if (!last) return;
    const b = m?.getBounds?.();
    const here = last.cos.filter(c => !b || b.contains(map.posOf(c))).sort((x, y) => y.equity - x.equity || y.grants - x.grants || x.name.localeCompare(y.name));
    list.querySelector('h2').textContent = `${num(here.length)} in view`;
    list.querySelector('p').textContent = `${usd(sum(here, c => c.equity))} raised, all years. Pan or zoom the map and this list follows.`;
    list.querySelector('ol').innerHTML = here.slice(0, 60).map(c => `<li data-i="${c.i}"><span>${coLink(c)}<small>${c.addr ? esc(c.addr) : esc(c.city || 'Texas') + (c.was ? ' (only a filed address)' : ' (no public street address)')}</small><small>${esc(indName(c.inds[0]))}</small></span><b>${c.equity ? usd(c.equity) : ''}${c.addr ? `<button class="linkbtn" data-go aria-label="Show ${esc(c.name)} on the map">Locate</button>` : ''}</b></li>`).join('')
      + (here.length > 60 ? `<li class="more"><button class="linkbtn" data-all>See all ${num(here.length)} in view</button></li>` : '') || '<li class="more muted">Nothing tracked in this part of the map.</li>';
    list.querySelector('[data-all]')?.addEventListener('click', () => openLedger('companies', here, 'Startups in this part of the map'));
  };
  list.addEventListener('pointerover', e => { const li = e.target.closest('[data-i]'); if (li) map.spot(D.companies[+li.dataset.i]); });
  list.addEventListener('pointerleave', () => map.spot(null));
  list.addEventListener('click', e => { const li = e.target.closest('[data-i]'); if (!li || !e.target.closest('[data-go]')) return; const c = D.companies[+li.dataset.i]; map.current()?.jumpTo({ center: map.posOf(c), zoom: 16 }); map.spot(c); });
  list.addEventListener('focusin', e => { const li = e.target.closest('[data-i]'); if (li) map.spot(D.companies[+li.dataset.i]); });
  on('caprock:paint', fill); on('caprock:view', fill);
  await map.render(main.querySelector('.home-map')); fill();
}

// ---- console ---------------------------------------------------------------------------------------
const tile = (cls, title, to, body = '') => `<section class="tile ${cls}"><header><h2>${title}</h2>${to ? `<a href="${href(to)}">Open ${title.toLowerCase()}</a>` : ''}</header><div class="tile-body">${body}</div></section>`;
async function renderConsole(main) {
  main.innerHTML = `<div class="console">${tile('t-map', 'Live map', null)}${tile('t-num', 'Right now', null)}${tile('t-raise', 'The Pulse', 'pulse')}${tile('t-sky', 'Metro face-off', 'metros')}${tile('t-flow', 'Capital flow', 'flow')}${tile('t-ind', 'Industries', 'industries')}${tile('t-inv', 'Investors', 'investors')}</div>`;
  const q = c => main.querySelector(`.${c} .tile-body`);
  map.render(q('t-map'));
  sky = skyline(q('t-sky'), pickMetro);
  fillConsole(main);
  usP ||= fetch('geo/us-albers.json').then(r => r.json()).then(lower48);
  const us = await usP; if (!q('t-flow')?.isConnected) return;
  drawFlow(q('t-flow'), us);
}
function fillConsole(main) {
  const s = sel(), q = c => main.querySelector(`.${c} .tile-body`);
  const pairs = uniq(s.links), known = pairs.filter(l => l.inv.region !== 'Unknown'), out = known.filter(l => !l.inv.tx), tx = s.investors.filter(v => v.tx);
  const num4 = q('t-num'), open = opener(num4);
  const fig = (n, label, f) => `<button class="fig4" ${open(f)}><b>${n}</b><span>${label}</span></button>`;
  num4.innerHTML = fig(num(s.companies.length), 'tracked startups', () => openLedger('companies', s.companies, 'Tracked startups'))
    + fig(usd(sum(s.equity, r => r.amount)), `equity raised, ${F.y0} to ${F.y1}`, () => openLedger('rounds', s.equity, 'Equity raised'))
    + fig(num(tx.length), `Texas investors with a tracked startup, of ${num(D.investors.filter(v => v.tx).length)} listed`, () => openLedger('investors', tx, 'Texas investors with a tracked startup'))
    + fig(known.length ? pct(out.length / known.length) : 'n/a', `of ${num(known.length)} located investor links are from outside Texas. Portfolio coverage is uneven, so read it as indicative`, () => openLedger('links', out, 'Links from out-of-state investors'));
  const rb = q('t-raise'), latest = s.equity.filter(r => r.date && r.date <= D.meta.as_of).sort((a, b) => b.date.localeCompare(a.date)).slice(0, 9);
  rb.innerHTML = `<ol class="ticker">${latest.map(r => `<li><time>${day(r.date)}</time><span>${coLink(r.co)}</span><b>${usd(r.amount)}</b></li>`).join('') || '<li class="muted">No dated raises in these filters.</li>'}</ol>`;
  sky.set(s.companies, F.y1);
  const ib = q('t-ind'), io = opener(ib);
  const inds = D.industries.map((d, i) => ({ d, list: s.companies.filter(c => c.inds[0] === i) })).filter(x => x.d.key !== 'other' && x.list.length).sort((a, b) => b.list.length - a.list.length).slice(0, 8);
  ib.innerHTML = bars(io, inds.map(x => ({ l: x.d.label, v: x.list.length, t: num(x.list.length), open: () => openLedger('companies', x.list, x.d.label) })));
  const vb = q('t-inv');
  const top = [...group(pairs, l => l.inv.id)].map(([, ls]) => ({ v: ls[0].inv, n: ls.length })).sort((a, b) => b.n - a.n).slice(0, 8);
  vb.innerHTML = `<p class="muted">Ranked by tracked startups linked in these filters. It reflects which portfolios could be read.</p><ol class="ticker two-col">${top.map(t => `<li><span><a class="name" href="${href('investor/' + t.v.id)}">${esc(t.v.name)}</a></span><b>${num(t.n)}</b></li>`).join('')}</ol>`;
}
function drawFlow(el, us) {
  const s = sel(), known = uniq(s.links).filter(l => l.inv.region !== 'Unknown'), loc = known.filter(l => l.inv.lat && l.co.metroKey);
  const arcs = [...group(loc, l => `${l.inv.tx ? l.inv.metroKey : l.inv.region}|${l.co.metroKey}`)].map(([k, ls]) => { const [a, b] = k.split('|'); return { a, b, ls, tx: ls[0].inv.tx, lon: d3.mean(ls, l => l.inv.lon), lat: d3.mean(ls, l => l.inv.lat) }; }).filter(x => x.a !== x.b).sort((x, y) => y.ls.length - x.ls.length);
  el.innerHTML = arcs.length ? '' : '<p class="muted">No sourced investor links match these filters.</p>';
  if (arcs.length) drawArcs(el, us, arcs.slice(0, 40));
}

export async function update(main) {
  if (layout() !== mode) { leave(); main.innerHTML = ''; return render(main); }
  if (mode === 'console') { const y = main.scrollTop; leave(); main.innerHTML = ''; await renderConsole(main); main.scrollTop = y; return; }
  map.update();
}
export function leave() { offs.forEach(f => f()); offs = []; sky?.destroy(); sky = null; map.leave(); }
