// Live map: startups (amber) and investors (blue diamonds) over Texas, with a year scrubber.
import { D, F, css, esc, group, href, inYears, metroName, num, sel, still, sum, usd, indName, badge, typeLabel } from '../core.js';
import { openLedger, opener } from '../ui.js';

let map, el, timer, year, markers = [], geoP, layers = { co: true, inv: true }, mlP, halo;
export let last = null;                                  // what the map is showing, for the views beside it
export const current = () => map;
const tell = name => dispatchEvent(new CustomEvent(name, { detail: last }));
export function spot(c) { halo?.remove(); halo = null; if (!c || !map) return; const d = document.createElement('div'); d.className = 'halo'; halo = new maplibregl.Marker({ element: d }).setLngLat([c.lon, c.lat]).addTo(map); }
const script = src => new Promise((ok, no) => { const s = document.createElement('script'); s.src = src; s.onload = ok; s.onerror = no; document.head.append(s); });
const ml = () => mlP ||= (document.head.insertAdjacentHTML('beforeend', '<link rel="stylesheet" href="vendor/maplibre-gl.css">'), script('vendor/maplibre-gl.js'));
const fc = f => ({ type: 'FeatureCollection', features: f });
// Where each label sits against its metro, so neighbors on I-35 do not print over each other.
const SIDE = { austin: ['right', [-34, 0]], 'san-antonio': ['right', [-26, 4]], 'killeen-temple': ['right', [-12, -4]], waco: ['left', [10, -4]], 'college-station': ['left', [18, -10]], houston: ['left', [34, 8]], beaumont: ['left', [10, -8]], 'corpus-christi': ['left', [10, 2]], rgv: ['left', [12, 2]], laredo: ['right', [-10, 2]] };
const TX = [[-106.7, 25.8], [-93.4, 36.6]];

// Street, water and place context comes from OpenFreeMap when it can be reached. The map works without it.
const TILES = 'https://tiles.openfreemap.org/planet';
function style(geo) {
  const v = css, base = [
    { id: 'bg', type: 'background', paint: { 'background-color': v('--map-water') } },
    { id: 'nb', type: 'fill', source: 'nb', paint: { 'fill-color': v('--map-outside-land') } },
    { id: 'nbl', type: 'line', source: 'nb', paint: { 'line-color': v('--map-line'), 'line-width': .6, 'line-opacity': .5 } },
    { id: 'tx', type: 'fill', source: 'tx', paint: { 'fill-color': v('--map-land') } },
    { id: 'county', type: 'line', source: 'county', paint: { 'line-color': v('--map-line'), 'line-width': .5, 'line-opacity': ['interpolate', ['linear'], ['zoom'], 5, .35, 9, .7] } },
    { id: 'txl', type: 'line', source: 'tx', paint: { 'line-color': v('--map-edge'), 'line-width': 1.4 } }];
  return { version: 8, sources: { nb: { type: 'geojson', data: geo.neighbors }, tx: { type: 'geojson', data: geo.tx }, county: { type: 'geojson', data: geo.countyLines } }, layers: base };
}
async function addTiles() {
  try {
    const r = await fetch(TILES); if (!r.ok) return; const tj = await r.json(); if (!map || map.getSource('ofm')) return;
    map.addSource('ofm', { type: 'vector', tiles: tj.tiles, maxzoom: tj.maxzoom, attribution: tj.attribution || '© OpenMapTiles, © OpenStreetMap contributors' });
    const under = 'heat';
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
function features() {
  const s = sel(), eq = group(s.rounds.filter(r => r.kind === 'equity' && r.year != null && r.year <= year), r => r.c);
  const cos = s.companies.filter(alive);
  const co = cos.map(c => { const raised = sum(eq.get(c.i) || [], r => r.amount); return { type: 'Feature', geometry: { type: 'Point', coordinates: [c.lon, c.lat] }, properties: { i: c.i, r: raised, u: c.label === 2 ? 1 : 0, fresh: c.first_seen === year ? 1 : 0 } }; });
  const on = new Set(s.links.map(l => l.inv));
  const inv = D.investors.filter(v => v.tx && (!F.metros.size || F.metros.has(v.metroKey)) && (!(F.inds.size || F.stages.size || F.investor) || on.has(v)));
  const seen = new Map();   // firms share a city centroid: fan them out in a small spiral
  const iv = inv.filter(v => v.lat).map(v => { const k = v.lat + ',' + v.lon, n = seen.get(k) || 0; seen.set(k, n + 1); const a = n * 2.4, d = .012 * Math.sqrt(n); return { type: 'Feature', geometry: { type: 'Point', coordinates: [v.lon + d * Math.cos(a) * 1.15, v.lat + d * Math.sin(a)] }, properties: { i: v.i, n: v.n_tx } }; });
  return { cos, inv, co, iv, equity: [...eq.values()].flat() };
}
function paint() {
  const f = features(); el._f = f;
  const src = map?.getSource('co'); if (src) { src.setData(fc(f.co)); map.getSource('iv').setData(fc(f.iv)); }
  const byM = group(f.cos, c => c.metroKey);
  markers.forEach(m => m.remove()); markers = [];
  if (map) for (const [k, cs] of byM) {
    const m = D.metros.find(x => x.key === k); if (!m || k === 'rest-of-texas' || !m.lat) continue;
    const d = document.createElement('button'); d.className = 'mlabel' + (cs.length > 150 ? ' big' : cs.length > 25 ? ' mid' : cs.length < 10 ? ' tiny' : ''); d.innerHTML = `<b>${esc(m.name)}</b><span>${num(cs.length)}</span>`;
    d.setAttribute('aria-label', `${m.name}: ${cs.length} startups. Zoom in`); d.onclick = () => map.flyTo({ center: [m.lon, m.lat], zoom: 9.4, animate: !still() });
    markers.push(new maplibregl.Marker({ element: d, ...(innerWidth > 820 && SIDE[k] ? { anchor: SIDE[k][0], offset: SIDE[k][1] } : innerWidth <= 820 && (k === 'austin' || k === 'san-antonio') ? { anchor: 'right', offset: [-16, 0] } : { anchor: 'top', offset: [0, 16] }) }).setLngLat([m.lon, m.lat]).addTo(map));
  }
  const total = sum(f.equity.filter(r => inYears(r.year)), r => r.amount), h = el.querySelector('.map-readout h1');
  const scope = F.metros.size === 1 ? metroName([...F.metros][0]) : F.metros.size ? `${F.metros.size} metros` : 'Texas';
  const what = F.inds.size === 1 ? D.industries.find(i => F.inds.has(i.key)).label.toLowerCase() + ' ' : '';
  h.innerHTML = `<button data-o="c">${num(f.cos.length)} tracked ${esc(what)}startups</button> in ${esc(scope)}${year < F.y1 ? ` by ${year}` : ''}, <button data-o="r">${usd(total)}</button> raised since ${F.y0}, <button class="inv" data-o="i">${num(f.inv.length)} Texas investors</button>`;
  el.querySelector('.yr').textContent = year; el.querySelector('.scrub input').value = year;
  el.querySelectorAll('.scrub-bars i').forEach(b => b.classList.toggle('on', +b.dataset.y <= year));
  const yrE = sum(f.equity.filter(r => r.year === year), r => r.amount), fresh = f.cos.filter(c => c.first_seen === year).length;
  el.querySelector('.ct').textContent = `${num(fresh)} startups first seen, ${usd(yrE)} raised${year === D.maxYear ? ' so far' : ''}`;
  last = { cos: f.cos, year }; tell('caprock:paint');
}
function open(k) {
  const f = el._f;
  if (k === 'c') openLedger('companies', f.cos, 'Tracked startups on the map', year < F.y1 ? `First seen by ${year}` : 'Placed at ZIP or city level, never at an address');
  if (k === 'r') openLedger('rounds', f.equity.filter(r => inYears(r.year)), 'Equity raised', 'Form D filings and announced rounds, matched so the same money counts once');
  if (k === 'i') openLedger('investors', f.inv, 'Texas-based investors', 'Number shown: tracked Texas startups linked to each');
}
function popup(lngLat, html) { new maplibregl.Popup({ closeButton: true, maxWidth: '300px', offset: 10 }).setLngLat(lngLat).setHTML(html).addTo(map); }
const coCard = c => `<div class="pc"><h4>${esc(c.name)}</h4><div class="w">${esc(c.city || '')} · ${esc(c.inds.map(indName).join(', '))} ${badge(c)}</div>${c.desc ? `<p>${esc(c.desc)}</p>` : ''}<div>${c.equity ? `<b>${usd(c.equity)}</b> raised` : ''}${c.equity && c.grants ? ' · ' : ''}${c.grants ? `<b>${usd(c.grants)}</b> in awards` : ''}</div><div class="go"><a class="btn small primary" href="${href('startup/' + c.id)}">Open profile</a></div></div>`;
const invCard = v => `<div class="pc"><h4>${esc(v.name)}</h4><div class="w">${esc(v.city || '')} · ${esc(typeLabel[v.typeName])}</div>${v.desc ? `<p>${esc(v.desc)}</p>` : ''}<div><b>${num(v.n_tx)}</b> tracked Texas startups</div><div class="go"><a class="btn small primary" href="${href('investor/' + v.id)}">Open profile</a></div></div>`;

export async function render(main) {
  year = F.y1;
  main.innerHTML = `<div class="mapwrap"><div id="map" role="application" aria-label="Map of tracked Texas startups and investors. The same records are in the Startups and Investors lists."></div>
    <div class="map-readout"><h1></h1><p>Open any number to see the records behind it. “Tracked” means found in public sources, not every startup in the state.</p></div>
    <div class="map-legend"><h3>Layers</h3><label><input type="checkbox" data-l="co" ${layers.co ? 'checked' : ''}><span class="sw dot"></span>Startups</label><label><input type="checkbox" data-l="inv" ${layers.inv ? 'checked' : ''}><span class="sw dia"></span>Texas investors</label>
      <div class="note">Dot size follows equity raised. Positions are ZIP or city centers, spread slightly.</div></div>
    <div class="scrub"><div class="scrub-top"><span class="yr"></span><span class="ct" aria-live="polite"></span><button class="btn small play">Play</button></div><div class="scrub-bars" aria-hidden="true"></div><input type="range" aria-label="Year" min="${F.y0}" max="${F.y1}" step="1"><div class="scrub-axis"><span>${F.y0}</span><span>Equity raised by year</span><span>${F.y1}</span></div></div></div>`;
  el = main.querySelector('.mapwrap');
  el.querySelector('.map-readout').onclick = e => { const b = e.target.closest('[data-o]'); if (b) open(b.dataset.o); };
  el.querySelector('.map-legend').onchange = e => { layers[e.target.dataset.l] = e.target.checked; vis(); };
  const rng = el.querySelector('.scrub input'); rng.oninput = () => { stop(); year = +rng.value; paint(); };
  el.querySelector('.play').onclick = () => timer ? stop() : play();
  barsUp(); paint();
  geoP ||= fetch('geo/texas.json').then(r => r.json());
  const [geo] = await Promise.all([geoP, ml()]); if (!el.isConnected) return;
  try {
    map = new maplibregl.Map({ container: 'map', style: style(geo), bounds: TX, fitBoundsOptions: { padding: pad() }, minZoom: 4, maxZoom: 13, attributionControl: { compact: true }, dragRotate: false, pitchWithRotate: false });
  } catch { el.querySelector('#map').innerHTML = '<div class="empty" style="padding-top:40vh">This browser can’t draw the map (WebGL is off). The Startups and Investors lists hold the same records.</div>'; return; }
  map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'bottom-right'); map.touchZoomRotate.disableRotation();
  map.on('error', e => console.warn('map', e.error?.message || e)); window.__wcmap = map;
  map.on('load', () => {
    map.addImage('dia', diamond(css('--bonnet'), css('--bg')));
    map.addSource('co', { type: 'geojson', data: fc([]) }); map.addSource('iv', { type: 'geojson', data: fc([]) });
    map.addLayer({ id: 'heat', type: 'heatmap', source: 'co', maxzoom: 9.5, paint: {
      'heatmap-weight': ['interpolate', ['linear'], ['log10', ['+', ['get', 'r'], 1]], 0, .25, 9, 1], 'heatmap-intensity': ['interpolate', ['linear'], ['zoom'], 4, .35, 9, 1.2],
      'heatmap-radius': ['interpolate', ['linear'], ['zoom'], 4, 16, 9, 42], 'heatmap-opacity': ['interpolate', ['linear'], ['zoom'], 6, .85, 9.5, 0],
      'heatmap-color': ['interpolate', ['linear'], ['heatmap-density'], 0, 'rgba(0,0,0,0)', .15, css('--glow-1'), .45, css('--glow-2'), .8, css('--glow-3'), 1, css('--glow-4')] } });
    map.addLayer({ id: 'co', type: 'circle', source: 'co', paint: {
      'circle-radius': ['interpolate', ['exponential', 1.5], ['zoom'], 5, ['+', 1.1, ['*', .22, ['log10', ['+', ['get', 'r'], 1]]]], 12, ['+', 3.5, ['*', 1.15, ['log10', ['+', ['get', 'r'], 1]]]]],
      'circle-color': ['case', ['==', ['get', 'u'], 1], css('--ink-3'), ['==', ['get', 'fresh'], 1], css('--flare-hot'), css('--flare')], 'circle-opacity': ['interpolate', ['linear'], ['zoom'], 5, .7, 9, .88],
      'circle-stroke-width': ['interpolate', ['linear'], ['zoom'], 7, 0, 10, 1], 'circle-stroke-color': css('--map-land') } });
    map.addLayer({ id: 'iv', type: 'symbol', source: 'iv', layout: { 'icon-image': 'dia', 'icon-allow-overlap': true, 'icon-size': ['interpolate', ['linear'], ['zoom'], 5, .26, 9, .5, 12, .85] } });
    for (const id of ['co', 'iv']) {
      map.on('mouseenter', id, () => { map.getCanvas().style.cursor = 'pointer'; }); map.on('mouseleave', id, () => { map.getCanvas().style.cursor = ''; });
    }
    map.on('click', e => { const r = 5, hit = map.queryRenderedFeatures([[e.point.x - r, e.point.y - r], [e.point.x + r, e.point.y + r]], { layers: ['iv', 'co'].filter(l => map.getLayoutProperty(l, 'visibility') !== 'none') })[0]; if (!hit) return; const i = hit.properties.i; popup(hit.geometry.coordinates, hit.layer.id === 'co' ? coCard(D.companies[i]) : invCard(D.investors[i])); });
    map.on('moveend', () => tell('caprock:view'));
    vis(); paint(); addTiles(); el.dataset.ready = 1; tell('caprock:view');
  });
}
// Room left for the headline and the year control, by layout and by the size of the box the map is in.
function pad() {
  const l = document.body.dataset.layout, w = el?.clientWidth || innerWidth;
  if (innerWidth <= 820) return { top: 90, bottom: l === 'horizon' ? 24 : 110, left: 14, right: 14 };
  if (l === 'console') return { top: 62, bottom: 104, left: 16, right: 16 };
  if (l === 'atlas') return { top: 110, bottom: 130, left: 30, right: 30 };
  return { top: 24, bottom: 24, left: Math.min(340, w * .28), right: 60 };
}
const vis = () => { if (!map?.getLayer('co')) return; for (const [k, ids] of [['co', ['co', 'heat']], ['inv', ['iv']]]) ids.forEach(i => map.setLayoutProperty(i, 'visibility', layers[k] ? 'visible' : 'none')); };
function barsUp() {
  const by = group(sel().equity, r => r.year), ys = []; for (let y = F.y0; y <= F.y1; y++) ys.push([y, sum(by.get(y) || [], r => r.amount)]);
  const mx = Math.max(1, ...ys.map(y => y[1])); el.querySelector('.scrub-bars').innerHTML = ys.map(([y, v]) => `<i data-y="${y}" style="height:${100 * v / mx}%" title="${y}: ${usd(v)}"></i>`).join('');
}
const stop = () => { clearInterval(timer); timer = null; const b = el?.querySelector('.play'); if (b) b.textContent = 'Play'; };
function play() { if (year >= F.y1) year = F.y0 - 1; const step = () => { if (year >= F.y1) return stop(); year++; paint(); }; step(); timer = setInterval(step, still() ? 1800 : 1000); el.querySelector('.play').textContent = 'Pause'; }
export function update() {
  stop(); year = F.y1; const r = el.querySelector('.scrub input'); r.min = F.y0; r.max = F.y1; const ax = el.querySelectorAll('.scrub-axis span'); ax[0].textContent = F.y0; ax[2].textContent = F.y1; barsUp(); paint();
  if (map && F.metros.size) { const ms = D.metros.filter(m => F.metros.has(m.key) && m.lat); if (ms.length) { const xs = ms.map(m => m.lon), ys = ms.map(m => m.lat); map.fitBounds([[Math.min(...xs) - .35, Math.min(...ys) - .3], [Math.max(...xs) + .35, Math.max(...ys) + .3]], { padding: pad(), animate: !still() }); } }
}
export function leave() { stop(); spot(null); map?.remove(); map = null; markers = []; }
