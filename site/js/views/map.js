// The map: startups (points) and investors (blue diamonds) over Texas, with a year control.
import { D, F, HASH, css, esc, group, href, inYears, metroName, num, sel, still, sum, usd, indName, badge, typeLabel } from '../core.js';
import { openLedger, opener } from '../ui.js';

let map, el, sc, timer, year, markers = [], geoP, layers = { co: true, inv: true, old: false }, mlP, halo;
export let last = null;                                  // what the map is showing, for the views beside it
export const current = () => map;
const tell = name => dispatchEvent(new CustomEvent(name, { detail: last }));
// where a startup is drawn: its current address, or (if that layer is on) the last one it filed from
export const posOf = o => !o.addr && o.was && layers.old ? [o.was[1], o.was[0]] : [o.lon, o.lat];
export function spot(c) { halo?.remove(); halo = null; if (!c || !map) return; const d = document.createElement('div'); d.className = 'halo'; halo = new maplibregl.Marker({ element: d }).setLngLat(posOf(c)).addTo(map); }
const script = src => new Promise((ok, no) => { const s = document.createElement('script'); s.src = src; s.onload = ok; s.onerror = no; document.head.append(s); });
const ml = () => mlP ||= (document.head.insertAdjacentHTML('beforeend', '<link rel="stylesheet" href="vendor/maplibre-gl.css">'), script('vendor/maplibre-gl.js'));
const fc = f => ({ type: 'FeatureCollection', features: f });
// Where each label sits against its metro, so neighbors on I-35 do not print over each other.
const SIDE = { dfw: ['right', [-30, -6]], austin: ['right', [-34, 0]], 'san-antonio': ['right', [-26, 4]], 'killeen-temple': ['right', [-12, -4]], waco: ['left', [10, -4]], 'college-station': ['left', [18, -10]], houston: ['left', [34, 8]], beaumont: ['left', [10, -8]], 'corpus-christi': ['left', [10, 2]], rgv: ['left', [12, 2]], laredo: ['right', [-10, 2]] };
const TX = [[-106.7, 25.8], [-93.4, 36.6]];

// Street, water and place context comes from OpenFreeMap when it can be reached. The map works without it.
const TILES = 'https://tiles.openfreemap.org/planet';
function style(geo) {
  const v = css, base = [
    { id: 'bg', type: 'background', paint: { 'background-color': v('--map-water') } },
    { id: 'tx', type: 'fill', source: 'tx', paint: { 'fill-color': v('--map-land') } },
    { id: 'county', type: 'line', source: 'county', paint: { 'line-color': v('--map-line'), 'line-width': .5, 'line-opacity': ['interpolate', ['linear'], ['zoom'], 6.5, 0, 9, .8] } },
    { id: 'txl', type: 'line', source: 'tx', paint: { 'line-color': v('--map-edge'), 'line-width': 1 } }];
  return { version: 8, sources: { tx: { type: 'geojson', data: geo.tx }, county: { type: 'geojson', data: geo.countyLines } }, layers: base };
}
async function addTiles() {
  try {
    const r = await fetch(TILES); if (!r.ok) return; const tj = await r.json(); if (!map || map.getSource('ofm')) return;
    map.addSource('ofm', { type: 'vector', tiles: tj.tiles, maxzoom: tj.maxzoom, attribution: tj.attribution || '© OpenMapTiles, © OpenStreetMap contributors' });
    const under = 'cz';
    map.setGlyphs('https://tiles.openfreemap.org/fonts/{fontstack}/{range}.pbf');
    map.addLayer({ id: 'street-names', type: 'symbol', source: 'ofm', 'source-layer': 'transportation_name', minzoom: 13, layout: { 'symbol-placement': 'line', 'text-field': ['get', 'name'], 'text-font': ['Noto Sans Regular'], 'text-size': 11 }, paint: { 'text-color': css('--ink-2'), 'text-halo-color': css('--map-land'), 'text-halo-width': 1.4 } });
    map.addLayer({ id: 'water', type: 'fill', source: 'ofm', 'source-layer': 'water', minzoom: 6, paint: { 'fill-color': css('--map-water') } }, under);
    map.addLayer({ id: 'river', type: 'line', source: 'ofm', 'source-layer': 'waterway', minzoom: 7, paint: { 'line-color': css('--map-water'), 'line-width': 1.2 } }, under);
    for (const [id, cls, w0, w1, z] of [['r3', ['tertiary', 'minor'], .3, 2, 11], ['r2', ['secondary', 'primary'], .4, 3, 9], ['r1', ['trunk', 'motorway'], .6, 4, 6]])
      map.addLayer({ id, type: 'line', source: 'ofm', 'source-layer': 'transportation', minzoom: z, filter: ['in', ['get', 'class'], ['literal', cls]], paint: { 'line-color': css('--map-road'), 'line-width': ['interpolate', ['exponential', 1.4], ['zoom'], z, w0, 16, w1] } }, under);
  } catch { /* offline or blocked: the plain map stands on its own */ }
}
function diamond(color, edge) {
  const n = 28, c = document.createElement('canvas'); c.width = c.height = n; const g = c.getContext('2d');
  g.translate(n / 2, n / 2); g.rotate(Math.PI / 4); g.fillStyle = color; g.strokeStyle = edge; g.lineWidth = 2; g.fillRect(-7, -7, 14, 14); g.strokeRect(-7, -7, 14, 14);
  return g.getImageData(0, 0, n, n);
}
const alive = c => (c.first_seen ?? 0) <= year;
// Seen from far away, startups known only to a ZIP or city are scattered a little around its centre so density reads.
// Closer in they are drawn as one ring with a count at the centre itself, so nothing pretends to be an address.
const frac = x => x - Math.floor(x), rnd = (i, k) => frac(Math.sin(i * 12.9898 + k * 78.233) * 43758.5453);
const scatter = c => { const a = rnd(c.i, 1) * 6.283, d = (c.prec === 0 ? .012 : .03) * Math.sqrt(rnd(c.i, 2)); return [c.lon + d * Math.cos(a) * 1.15, c.lat + d * Math.sin(a)]; };
function features() {
  const s = sel(), eq = group(s.rounds.filter(r => r.kind === 'equity' && r.year != null && r.year <= year), r => r.c);
  const cos = s.companies.filter(alive);
  const co = [], cz = [], ap = [];
  for (const c of cos) { const raised = sum(eq.get(c.i) || [], r => r.amount), s = c.addr ? 1 : c.was && layers.old ? 2 : 0, p = { i: c.i, r: raised, u: c.label === 2 ? 1 : 0, s, fresh: c.first_seen === year ? 1 : 0 }, pt = xy => ({ type: 'Feature', geometry: { type: 'Point', coordinates: xy }, properties: p });
    if (s) co.push(pt(posOf(c))); else if (c.lat != null) { cz.push(pt(scatter(c))); ap.push(pt([c.lon, c.lat])); } }
  const on = new Set(s.links.map(l => l.inv));
  const inv = D.investors.filter(v => v.tx && (!F.metros.size || F.metros.has(v.metroKey)) && (!(F.inds.size || F.stages.size || F.investor) || on.has(v)));
  const seen = new Map();   // firms share a city centroid: fan them out in a small spiral
  const iv = inv.filter(v => v.lat).map(v => { const k = v.lat + ',' + v.lon, n = v.addr ? 0 : seen.get(k) || 0; seen.set(k, n + 1); const a = n * 2.4, d = .012 * Math.sqrt(n); return { type: 'Feature', geometry: { type: 'Point', coordinates: [v.lon + d * Math.cos(a) * 1.15, v.lat + d * Math.sin(a)] }, properties: { i: v.i, n: v.n_tx } }; });
  return { cos, inv, co, cz, ap, iv, equity: [...eq.values()].flat() };
}
function paint() {
  const f = features(); el._f = f;
  const src = map?.getSource('co'); if (src) { src.setData(fc(f.co)); map.getSource('cz').setData(fc(f.cz)); map.getSource('ap').setData(fc(f.ap)); map.getSource('iv').setData(fc(f.iv)); map.once('idle', tags); }
  const byM = group(f.cos, c => c.metroKey);
  markers.forEach(m => m.remove()); markers = [];
  if (map) for (const [k, cs] of byM) {
    const m = D.metros.find(x => x.key === k); if (!m || k === 'rest-of-texas' || !m.lat) continue;
    const d = document.createElement('button'); d.className = 'mlabel' + (cs.length > 150 ? ' big' : cs.length > 25 ? ' mid' : cs.length < 10 ? ' tiny' : ''); d.innerHTML = `<b>${esc(m.name)}</b><span>${num(cs.length)}</span>`;
    d.setAttribute('aria-label', `${m.name}: ${cs.length} startups. Zoom in`); d.onclick = () => map.flyTo({ center: [m.lon, m.lat], zoom: 9.4, animate: !still() });
    const mk = new maplibregl.Marker({ element: d, ...(innerWidth > 820 && SIDE[k] ? { anchor: SIDE[k][0], offset: SIDE[k][1] } : innerWidth <= 820 && (k === 'austin' || k === 'san-antonio') ? { anchor: 'right', offset: [-16, 0] } : { anchor: 'top', offset: [0, 16] }) }).setLngLat([m.lon, m.lat]).addTo(map); mk._n = cs.length; markers.push(mk);
  }
  requestAnimationFrame(declutter);
  const total = sum(f.equity.filter(r => inYears(r.year)), r => r.amount), h = el.querySelector('.map-readout h1'), st = el.querySelector('.stats');
  const scope = F.metros.size === 1 ? metroName([...F.metros][0]) : F.metros.size ? `${F.metros.size} metros` : 'Texas';
  const what = F.inds.size === 1 ? D.industries.find(i => F.inds.has(i.key)).label.toLowerCase() + ' ' : '';
  h.textContent = `${num(f.cos.length)} tracked ${what}startups in ${scope}${year < F.y1 ? ` by ${year}` : ''}, ${usd(total)} raised since ${F.y0}, ${num(f.inv.length)} Texas investors`;
  st.innerHTML = `<button data-o="c"><b>${num(f.cos.length)}</b><span>tracked ${esc(what)}startups${scope === 'Texas' ? '' : ' in ' + esc(scope)}${year < F.y1 ? ` by ${year}` : ''}</span></button><button data-o="r"><b>${usd(total)}</b><span>equity raised since ${F.y0}</span></button><button data-o="i"><b>${num(f.inv.length)}</b><span>Texas investors</span></button>`;
  sc.querySelector('.yr').textContent = year; sc.querySelector('input').value = year;
  sc.querySelectorAll('.scrub-bars i').forEach(b => b.classList.toggle('on', +b.dataset.y <= year));
  const yrE = sum(f.equity.filter(r => r.year === year), r => r.amount), fresh = f.cos.filter(c => c.first_seen === year).length;
  sc.querySelector('.ct').textContent = `${num(fresh)} startups first seen, ${usd(yrE)} raised${year === D.maxYear ? ' so far' : ''}`;
  last = { cos: f.cos, inv: f.inv, year }; tell('caprock:paint');
}
// Big metros keep their label. A smaller one that would print over it, or under a panel, waits for a closer zoom.
function declutter() {
  if (!el?.isConnected) return; const kept = [...el.querySelectorAll('.stats, .map-legend')].map(e => e.getBoundingClientRect()).filter(r => r.width), gap = 4;
  [...markers].sort((a, b) => b._n - a._n).forEach(m => { const e = m.getElement(); e.style.visibility = ''; const r = e.getBoundingClientRect();
    if (!r.width || kept.some(k => r.left < k.right + gap && r.right > k.left - gap && r.top < k.bottom + gap && r.bottom > k.top - gap)) e.style.visibility = 'hidden'; else kept.push(r); });
}
function open(k) {
  const f = el._f;
  if (k === 'c') openLedger('companies', f.cos, 'Tracked startups on the map', year < F.y1 ? `First seen by ${year}` : `${num(f.cos.filter(c => c.addr).length)} at a real business address, the rest at ZIP or city level`);
  if (k === 'r') openLedger('rounds', f.equity.filter(r => inYears(r.year)), 'Equity raised', 'Form D filings and announced rounds, matched so the same money counts once');
  if (k === 'i') openLedger('investors', f.inv, 'Texas-based investors', 'Number shown: tracked Texas startups linked to each');
}
const addrLine = o => !o.addr && o.was ? `<div class="addr">Filed from ${esc(o.was[2])}. It may have moved since, or be a virtual office.<small><a href="${esc(o.was[4])}" rel="noopener" target="_blank">${esc(o.was[3])}</a> <a href="https://www.openstreetmap.org/?mlat=${o.was[0]}&amp;mlon=${o.was[1]}#map=18/${o.was[0]}/${o.was[1]}" rel="noopener" target="_blank">Street map</a></small></div>` : o.addr ? `<div class="addr">${esc(o.addr)}<small><a href="${esc(o.addr_url)}" rel="noopener" target="_blank">${esc(o.addr_src)}</a> <a href="https://www.openstreetmap.org/?mlat=${o.lat}&amp;mlon=${o.lon}#map=18/${o.lat}/${o.lon}" rel="noopener" target="_blank">Street map</a></small></div>` : '<div class="addr"><small>Shown at its ZIP or city centre. No public business address was found.</small></div>';
const listCard = (list, what = 'at this spot') => `<div class="pc"><h4>${num(list.length)} ${what}</h4><ul class="here">${list.slice(0, 14).map(o => `<li><a href="${href((o.typeName === undefined ? 'startup/' : 'investor/') + o.id)}">${esc(o.name)}</a><small>${o.typeName === undefined ? (o.equity ? usd(o.equity) : esc(indName(o.inds[0]))) : esc(typeLabel[o.typeName])}</small></li>`).join('')}</ul>${list.length > 14 ? `<small>and ${num(list.length - 14)} more. Zoom in.</small>` : ''}</div>`;
// Close up, name the exact points on screen. HTML labels, so they work with or without street tiles.
let tagged = [];
function tags() {
  tagged.forEach(t => t.remove()); tagged = [];
  if (!map || !el?.isConnected) return; const z = map.getZoom(), b = map.getBounds();
  const mark = (cls, text, at, opt) => { const d = document.createElement('div'); d.className = cls; d.textContent = text; const k = new maplibregl.Marker({ element: d, ...opt }).setLngLat(at).addTo(map); tagged.push(k); return d; };
  if (z >= 9.4 && layers.co && map.getLayer('apc')) { const seen = new Set();
    for (const f of map.queryRenderedFeatures({ layers: ['apc'] })) { const id = f.properties.cluster ? f.properties.cluster_id : 'p' + f.properties.i; if (seen.has(id) || !f.properties.cluster) continue; seen.add(id); mark('ctag', num(f.properties.point_count), f.geometry.coordinates, { anchor: 'center' }); if (seen.size > 160) break; } }
  if (z < 10.6) return;
  const here = [...(layers.co ? el._f?.cos || [] : []), ...(layers.inv ? el._f?.inv || [] : [])].filter(o => (o.addr || (o.was && layers.old)) && b.contains(posOf(o)));
  const spots = [...group(here, o => posOf(o).join()).values()].sort((x, y) => (y[0].equity || 0) + (y[0].n_tx || 0) * 1e6 - (x[0].equity || 0) - (x[0].n_tx || 0) * 1e6), kept = [];
  for (const list of spots.slice(0, 220)) {
    const d = mark('ptag' + (list[0].typeName === undefined ? '' : ' inv'), list.length > 1 ? `${list[0].name} +${list.length - 1}` : list[0].name, posOf(list[0]), { anchor: 'left', offset: [12, 0] }), r = d.getBoundingClientRect();
    if (kept.some(k => r.left < k.right + 6 && r.right > k.left - 6 && r.top < k.bottom + 2 && r.bottom > k.top - 2)) { tagged.pop().remove(); continue; }
    kept.push(r); if (kept.length >= 60) break;
  }
}
// Highways ship with the site, so there is street context even where outside tiles are blocked.
let roadsP;
async function addRoads() {
  try {
    roadsP ||= fetch('geo/roads.json').then(r => r.ok ? r.json() : null); const g = await roadsP;
    if (!g || !map || map.getSource('roads')) return;
    map.addSource('roads', { type: 'geojson', data: g });
    map.addLayer({ id: 'roads', type: 'line', source: 'roads', minzoom: 6.5, paint: { 'line-color': css('--map-road'), 'line-width': ['interpolate', ['exponential', 1.4], ['zoom'], 7, .5, 15, 4] } }, 'cz');
  } catch { /* the map stands without them */ }
}
function popup(lngLat, html) { new maplibregl.Popup({ closeButton: true, maxWidth: '300px', offset: 10 }).setLngLat(lngLat).setHTML(html).addTo(map); }
const coCard = c => `<div class="pc"><h4>${esc(c.name)}</h4><div class="w">${esc(c.city || '')} · ${esc(c.inds.map(indName).join(', '))} ${badge(c)}</div>${addrLine(c)}${c.desc ? `<p>${esc(c.desc)}</p>` : ''}<div>${c.equity ? `<b>${usd(c.equity)}</b> raised` : ''}${c.equity && c.grants ? ' · ' : ''}${c.grants ? `<b>${usd(c.grants)}</b> in awards` : ''}</div><div class="go"><a class="btn small primary" href="${href('startup/' + c.id)}">Open profile</a></div></div>`;
const invCard = v => `<div class="pc"><h4>${esc(v.name)}</h4><div class="w">${esc(v.city || '')} · ${esc(typeLabel[v.typeName])}</div>${addrLine(v)}${v.desc ? `<p>${esc(v.desc)}</p>` : ''}<div><b>${num(v.n_tx)}</b> tracked Texas startups</div><div class="go"><a class="btn small primary" href="${href('investor/' + v.id)}">Open profile</a></div></div>`;

export async function render(main) {
  year = F.y1;
  main.innerHTML = `<div class="mapwrap"><div id="map" role="application" aria-label="Map of tracked Texas startups and investors. The same records are in the Startups and Investors lists."></div>
    <div class="map-readout"><h1 class="sr"></h1><div class="stats" role="group" aria-label="Totals. Open any number to see its records"></div></div>
    <div class="map-legend"><h3>Layers</h3><label><input type="checkbox" data-l="co" ${layers.co ? 'checked' : ''}><span class="sw dot"></span>Startups</label><label><input type="checkbox" data-l="inv" ${layers.inv ? 'checked' : ''}><span class="sw dia"></span>Texas investors</label><label><input type="checkbox" data-l="old" ${layers.old ? 'checked' : ''}><span class="sw dot old"></span><span>Filed<span class="wide"> addresses</span> (${num(D.companies.filter(c => c.was && c.label < 2).length)})</span></label>
      <details><summary>How to read the dots</summary><p class="note">Zoom in to see names. Solid dots sit at an address from the organisation’s own site or a page we read; spot checks found about 9 in 10 current. Closer in, a ring with a number is that many startups known only to a ZIP or city. Filed addresses come from government filings and are less reliable. Dot size follows equity raised.</p></details></div>
    <div class="scrub"><div class="scrub-top"><span class="yr"></span><span class="ct" aria-live="polite"></span><button class="btn small play">Play</button></div><div class="scrub-bars" aria-hidden="true"></div><input type="range" aria-label="Year" min="${F.y0}" max="${F.y1}" step="1"><div class="scrub-axis"><span>${F.y0}</span><span>Equity raised by year</span><span>${F.y1}</span></div></div></div>`;
  el = main.querySelector('.mapwrap'); sc = el.querySelector('.scrub');   // the page may move the year control out of the map
  el.querySelector('.map-readout').onclick = e => { const b = e.target.closest('[data-o]'); if (b) open(b.dataset.o); };
  el.querySelector('.map-legend').onchange = e => { layers[e.target.dataset.l] = e.target.checked; if (e.target.dataset.l === 'old') paint(); vis(); };
  const rng = sc.querySelector('input'); rng.oninput = () => { stop(); year = +rng.value; paint(); };
  sc.querySelector('.play').onclick = () => timer ? stop() : play();
  barsUp(); paint();
  geoP ||= fetch('geo/texas.json').then(r => r.json());
  const [geo] = await Promise.all([geoP, ml()]); if (!el.isConnected) return;
  try {
    map = new maplibregl.Map({ container: 'map', style: style(geo), bounds: TX, fitBoundsOptions: { padding: pad() }, minZoom: 4, maxZoom: 17, attributionControl: { compact: true }, dragRotate: false, pitchWithRotate: false });
  } catch { el.querySelector('#map').innerHTML = '<div class="empty" style="padding-top:40vh">This browser can’t draw the map (WebGL is off). The Startups and Investors lists hold the same records.</div>'; return; }
  map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'bottom-right'); map.touchZoomRotate.disableRotation();
  map.on('error', e => console.warn('map', e.error?.message || e)); window.__wcmap = map;
  map.on('load', () => {
    map.addImage('dia', diamond(css('--bonnet'), css('--bg')));
    for (const id of ['co', 'cz', 'iv']) map.addSource(id, { type: 'geojson', data: fc([]) });
    map.addSource('ap', { type: 'geojson', data: fc([]), cluster: true, clusterRadius: 34, clusterMaxZoom: 24 });
    const L = ['log10', ['+', ['get', 'r'], 1]], star = css('--star'), tint = ['case', ['==', ['get', 'u'], 1], css('--ink-3'), ['==', ['get', 'fresh'], 1], css('--flare-hot'), star];
    // far: every startup is a small point
    map.addLayer({ id: 'cz', type: 'circle', source: 'cz', maxzoom: 9.6, paint: { 'circle-radius': ['interpolate', ['linear'], ['zoom'], 5, ['+', .9, ['*', .16, L]], 9, ['+', 1.3, ['*', .2, L]]], 'circle-color': tint, 'circle-opacity': ['interpolate', ['linear'], ['zoom'], 5, .62, 8.6, .5, 9.6, 0] } });
    // near: those known only to a ZIP or city become one ring per place, sized by how many
    map.addLayer({ id: 'apc', type: 'circle', source: 'ap', minzoom: 8.6, paint: { 'circle-radius': ['case', ['has', 'point_count'], ['min', 30, ['+', 8, ['*', 2.4, ['sqrt', ['get', 'point_count']]]]], 5],
      'circle-color': star, 'circle-opacity': ['interpolate', ['linear'], ['zoom'], 8.6, 0, 9.6, .1], 'circle-stroke-color': star, 'circle-stroke-width': 1.2, 'circle-stroke-opacity': ['interpolate', ['linear'], ['zoom'], 8.6, 0, 9.6, .75] } });
    // an exact address is a solid point that grows gently as you close in
    map.addLayer({ id: 'co', type: 'circle', source: 'co', paint: {
      'circle-radius': ['interpolate', ['linear'], ['zoom'], 5, ['+', .9, ['*', .16, L]], 9, ['+', 1.6, ['*', .28, L]], 13, ['+', 3, ['*', .42, L]], 17, ['+', 4.5, ['*', .5, L]]],
      'circle-color': tint, 'circle-opacity': ['interpolate', ['linear'], ['zoom'], 5, .7, 9, ['match', ['get', 's'], 2, .5, .95]],
      'circle-stroke-width': ['interpolate', ['linear'], ['zoom'], 7, 0, 10, 1.2], 'circle-stroke-color': ['match', ['get', 's'], 2, css('--flare-hot'), css('--map-land')] } });
    map.addLayer({ id: 'iv', type: 'symbol', source: 'iv', layout: { 'icon-image': 'dia', 'icon-allow-overlap': true, 'icon-size': ['interpolate', ['linear'], ['zoom'], 5, .26, 9, .46, 13, .72, 17, .9] } });
    for (const id of ['co', 'iv', 'apc']) {
      map.on('mouseenter', id, () => { map.getCanvas().style.cursor = 'pointer'; }); map.on('mouseleave', id, () => { map.getCanvas().style.cursor = ''; });
    }
    map.on('click', e => {
      const r = 6, box = [[e.point.x - r, e.point.y - r], [e.point.x + r, e.point.y + r]], on = l => map.getLayer(l) && map.getLayoutProperty(l, 'visibility') !== 'none';
      const hits = map.queryRenderedFeatures(box, { layers: ['iv', 'co'].filter(on) });
      const found = [...new Map(hits.map(h => [h.layer.id + h.properties.i, h.layer.id === 'co' ? D.companies[h.properties.i] : D.investors[h.properties.i]])).values()];
      if (found.length) { const at = hits[0].geometry.coordinates;
        // several in one building: list them all rather than picking one
        if (found.length > 1 && map.getZoom() >= 11) popup(at, listCard(found)); else popup(at, found[0].typeName === undefined ? coCard(found[0]) : invCard(found[0])); return; }
      const ring = on('apc') && map.getZoom() >= 8.6 ? map.queryRenderedFeatures(box, { layers: ['apc'] })[0] : null; if (!ring) return;
      const at = ring.geometry.coordinates, show = fs => { const list = fs.map(f => D.companies[f.properties.i]).sort((a, b) => b.equity - a.equity); popup(at, list.length > 1 ? listCard(list, 'known only to this ZIP or city') : coCard(list[0])); };
      if (!ring.properties.cluster) return show([ring]);
      const p = map.getSource('ap').getClusterLeaves(ring.properties.cluster_id, 400, 0, (err, fs) => fs && show(fs)); p?.then?.(show);
    });
    map.on('moveend', () => { tags(); declutter(); tell('caprock:view'); map.once('idle', tags); });   // again once the rings for this zoom have drawn
    // close in, the statewide headline would sit on top of the streets
    map.on('zoom', () => el.classList.toggle('zoomed', map.getZoom() > 8.5));
    addRoads(); vis(); paint(); addTiles(); el.dataset.ready = 1; tell('caprock:view');
    const want = HASH().q.get('at'), hit = want && (D.byId.get(want) || D.invById.get(want));
    if (hit?.lat) { if (!hit.addr && hit.was) { layers.old = true; el.querySelector('[data-l="old"]').checked = true; paint(); } map.jumpTo({ center: posOf(hit), zoom: hit.addr || hit.was ? 15.5 : 11.5 }); popup(posOf(hit), hit.typeName === undefined ? coCard(hit) : invCard(hit)); }
  });
}
// Room left for the totals and the year control, by page and by the size of the box the map is in.
function pad() {
  if (innerWidth <= 820) return { top: 84, bottom: 52, left: 12, right: 12 };
  return { top: 104, bottom: 32, left: 32, right: 32 };
}
const vis = () => { if (!map?.getLayer('co')) return; tags(); for (const [k, ids] of [['co', ['co', 'cz', 'apc']], ['inv', ['iv']]]) ids.forEach(i => map.setLayoutProperty(i, 'visibility', layers[k] ? 'visible' : 'none')); };
function barsUp() {
  const by = group(sel().equity, r => r.year), ys = []; for (let y = F.y0; y <= F.y1; y++) ys.push([y, sum(by.get(y) || [], r => r.amount)]);
  const mx = Math.max(1, ...ys.map(y => y[1])); sc.querySelector('.scrub-bars').innerHTML = ys.map(([y, v]) => `<i data-y="${y}" style="height:${100 * v / mx}%" title="${y}: ${usd(v)}"></i>`).join('');
}
const stop = () => { clearInterval(timer); timer = null; const b = sc?.querySelector('.play'); if (b) b.textContent = 'Play'; };
function play() { if (year >= F.y1) year = F.y0 - 1; const step = () => { if (year >= F.y1) return stop(); year++; paint(); }; step(); timer = setInterval(step, still() ? 1800 : 1000); sc.querySelector('.play').textContent = 'Pause'; }
export function update() {
  stop(); year = F.y1; const r = sc.querySelector('input'); r.min = F.y0; r.max = F.y1; const ax = sc.querySelectorAll('.scrub-axis span'); ax[0].textContent = F.y0; ax[2].textContent = F.y1; barsUp(); paint();
  if (map && F.metros.size) { const ms = D.metros.filter(m => F.metros.has(m.key) && m.lat); if (ms.length) { const xs = ms.map(m => m.lon), ys = ms.map(m => m.lat); map.fitBounds([[Math.min(...xs) - .35, Math.min(...ys) - .3], [Math.max(...xs) + .35, Math.max(...ys) + .3]], { padding: pad(), animate: !still() }); } }
}
export function leave() { stop(); spot(null); tagged = []; map?.remove(); map = null; markers = []; }
