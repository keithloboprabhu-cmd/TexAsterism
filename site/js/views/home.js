// The two front doors, sharing one map and one set of filters.
//   map:      the map over the metro horizon, beside a list of what is in view
//   overview: every instrument at once
import { D, F, coLink, day, esc, group, href, indName, invLink, num, pct, sel, sum, typeLabel, uniq, usd } from '../core.js';
import { bars, openLedger, opener } from '../ui.js';
import { skyline } from '../skyline.js';
import * as map from './map.js';
import { drawArcs, lower48 } from './flow.js';
import { lines } from '../charts.js';

const view = () => document.body.dataset.view === 'overview' ? 'overview' : 'map';
let sky = null, offs = [], mode = null, usP;
const on = (name, fn) => { addEventListener(name, fn); offs.push(() => removeEventListener(name, fn)); };
function pickMetro(k) { window.wc.setFilters(f => { f.metros.has(k) ? f.metros.delete(k) : f.metros.add(k); }); }

export async function render(main) {
  mode = view();
  if (mode === 'overview') return renderConsole(main);
  main.innerHTML = '<div class="atlas"><div class="home-map"></div><aside class="atlas-list" aria-label="What is in the visible map area"><header><div class="seg" role="group" aria-label="List"><button data-tab="co" aria-pressed="true">Startups<span></span></button><button data-tab="inv" aria-pressed="false">Investors<span></span></button></div><h2></h2><p></p></header><ol></ol></aside></div>';
  const list = main.querySelector('.atlas-list'), box = main.querySelector('.home-map'); let tab = 'co';
  const where = o => o.addr ? esc(o.addr) : esc(o.city || 'Texas') + (o.was ? ' (only a filed address)' : ' (no public street address)');
  const locate = o => o.addr ? `<button class="linkbtn" data-go aria-label="Show ${esc(o.name)} on the map">Locate</button>` : '';
  const fill = () => {
    const m = map.current(), last = map.last; if (!last) return;
    const b = m?.getBounds?.(), inView = o => !b || b.contains(map.posOf(o));
    const cos = last.cos.filter(inView).sort((x, y) => y.equity - x.equity || y.grants - x.grants || x.name.localeCompare(y.name));
    const inv = last.inv.filter(v => v.lat && inView(v)).sort((x, y) => y.n_tx - x.n_tx || x.name.localeCompare(y.name));
    const [a, c] = list.querySelectorAll('[data-tab] span'); a.textContent = num(cos.length); c.textContent = num(inv.length);
    const here = tab === 'co' ? cos : inv;
    const one = here.length === 1, unmapped = last.inv.filter(v => !v.lat).length;
    list.querySelector('h2').textContent = `${num(here.length)} ${tab === 'co' ? (one ? 'startup' : 'startups') : (one ? 'Texas investor' : 'Texas investors')} in view`;
    list.querySelector('p').textContent = tab === 'co' ? 'Sorted by equity raised. The list follows the map.' : `Sorted by tracked Texas startups linked to each.${unmapped ? ` ${num(unmapped)} more have no mapped city.` : ''}`;
    list.querySelector('ol').innerHTML = here.slice(0, 60).map(o => tab === 'co'
      ? `<li data-i="${o.i}"><span>${coLink(o)}<small>${where(o)}</small><small>${esc(indName(o.inds[0]))}</small></span><b>${o.equity ? usd(o.equity) : ''}${locate(o)}</b></li>`
      : `<li data-v="${o.i}"><span>${invLink(o)}<small>${where(o)}</small><small>${esc(typeLabel[o.typeName])}</small></span><b>${num(o.n_tx)} <small class="muted">startups</small>${locate(o)}</b></li>`).join('')
      + (here.length > 60 ? `<li class="more"><button class="btn small" data-all>See all ${num(here.length)}</button></li>` : '') || '<li class="more muted">Nothing tracked in this part of the map. Zoom out or clear a filter.</li>';
    list.querySelector('[data-all]')?.addEventListener('click', () => tab === 'co' ? openLedger('companies', here, 'Startups in this part of the map') : openLedger('investors', here, 'Texas investors in this part of the map'));
  };
  const rowOf = e => { const li = e.target.closest('[data-i], [data-v]'); return li ? (li.dataset.i ? D.companies[+li.dataset.i] : D.investors[+li.dataset.v]) : null; };
  list.querySelector('.seg').onclick = e => { const t = e.target.closest('[data-tab]'); if (!t) return; tab = t.dataset.tab; list.querySelectorAll('[data-tab]').forEach(x => x.setAttribute('aria-pressed', String(x === t))); list.scrollTop = 0; fill(); };
  list.addEventListener('pointerover', e => { const o = rowOf(e); if (o) map.spot(o); });
  list.addEventListener('pointerleave', () => map.spot(null));
  list.addEventListener('click', e => { const o = rowOf(e); if (!o || !e.target.closest('[data-go]')) return; map.current()?.jumpTo({ center: map.posOf(o), zoom: 16 }); map.spot(o); });
  list.addEventListener('focusin', e => { const o = rowOf(e); if (o) map.spot(o); });
  on('caprock:paint', fill); on('caprock:view', fill);
  const ready = map.render(box);
  const band = document.createElement('div'); band.className = 'horizon'; box.querySelector('.mapwrap').append(band);
  band.append(box.querySelector('.scrub'));
  const holder = document.createElement('div'); holder.className = 'sky-holder'; band.append(holder);
  sky = skyline(holder, pickMetro);
  on('caprock:paint', e => sky?.set(e.detail.cos, e.detail.year));
  if (map.last) sky.set(map.last.cos, map.last.year);
  await ready; fill();
}

// ---- console ---------------------------------------------------------------------------------------
const tile = (cls, title, to, body = '') => `<section class="tile ${cls}"><header><h2>${title}</h2>${to ? `<a href="${href(to)}">Open</a>` : ''}</header><div class="tile-body">${body}</div></section>`;
async function renderConsole(main) {
  main.innerHTML = `<h1 class="sr">Overview</h1><div class="console">${tile('t-num', 'In these filters', null)}${tile('t-year', 'Equity raised each year', 'startups')}${tile('t-raise', 'Latest raises', 'pulse')}${tile('t-sky', 'Startups by metro, west to east', 'metros')}${tile('t-flow', 'Where investors are based', 'flow')}${tile('t-ind', 'Industries', 'industries')}${tile('t-inv', 'Most linked investors', 'investors')}</div>`;
  const q = c => main.querySelector(`.${c} .tile-body`);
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
    + fig(known.length ? pct(out.length / known.length) : 'n/a', `of ${num(known.length)} located investor links come from outside Texas (indicative)`, () => openLedger('links', out, 'Links from out-of-state investors'));
  const yb = q('t-year'), ys = d3.range(F.y0, F.y1 + 1), byY = group(s.equity, r => r.year); yb.innerHTML = '';
  if (ys.length > 1) { lines(yb, { h: 230, series: [{ name: 'Equity raised', color: '--flare', pts: ys.map(y => [y, sum(byY.get(y) || [], r => r.amount)]) }], fmt: usd, area: true, onYear: y => openLedger('rounds', byY.get(y) || [], `Equity raised in ${y}`) }); yb.insertAdjacentHTML('beforeend', `<p class="muted">Select a year to open its rounds.${F.y1 === D.maxYear ? ` ${D.maxYear} is a part year.` : ''}</p>`); }
  else yb.innerHTML = `<p class="muted">Choose more than one year to see a trend.</p>`;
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
  if (arcs.length) drawArcs(el, us, arcs.slice(0, 70));
}

export async function update(main) {
  if (view() !== mode) { leave(); main.innerHTML = ''; return render(main); }
  if (mode === 'overview') { const y = main.scrollTop; leave(); main.innerHTML = ''; await renderConsole(main); main.scrollTop = y; return; }
  map.update();
}
export function leave() { offs.forEach(f => f()); offs = []; sky?.destroy(); sky = null; map.leave(); }
