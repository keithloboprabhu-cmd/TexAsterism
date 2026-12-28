// The map page: the map over the metro horizon, beside a list of what is in view.
import { D, coLink, esc, indName, invLink, num, typeLabel, usd } from '../core.js';
import { openLedger } from '../ui.js';
import { skyline } from '../skyline.js';
import * as map from './map.js';

let sky = null, offs = [];
const on = (name, fn) => { addEventListener(name, fn); offs.push(() => removeEventListener(name, fn)); };
function pickMetro(k) { window.wc.setFilters(f => { f.metros.has(k) ? f.metros.delete(k) : f.metros.add(k); }); }

export async function render(main) {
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

export function update() { map.update(); }
export function leave() { offs.forEach(f => f()); offs = []; sky?.destroy(); sky = null; map.leave(); }
