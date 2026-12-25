import { $, el, num, cssVar, rgb, reducedMotion } from '../util.js';
import { D, filtered } from '../data.js';
import { openLedger, openInvestors } from '../app.js';

const TEXAS_BOUNDS = [[-106.9, 25.6], [-93.3, 36.6]];

function loadScript(src) {
  return new Promise((resolve, reject) => {
    if (document.querySelector(`script[src="${src}"]`)) return resolve();
    const s = el('script', { src });
    s.onload = resolve;
    s.onerror = () => reject(new Error(`could not load ${src}`));
    document.head.append(s);
  });
}

// Base style built from our own tokens. Roads and city names come from OpenFreeMap when it
// answers; the map still works without them.
function style(texas, withTiles) {
  const sources = { texas: { type: 'geojson', data: texas, attribution: 'Boundary: U.S. Census Bureau' } };
  const layers = [
    { id: 'bg', type: 'background', paint: { 'background-color': cssVar('--map-water') } },
    { id: 'land', type: 'fill', source: 'texas', paint: { 'fill-color': cssVar('--map-land') } },
  ];
  if (withTiles) {
    sources.ofm = { type: 'vector', url: 'https://tiles.openfreemap.org/planet', attribution: '© OpenStreetMap contributors, OpenFreeMap' };
    layers.push(
      { id: 'water', type: 'fill', source: 'ofm', 'source-layer': 'water', paint: { 'fill-color': cssVar('--map-water') } },
      { id: 'roads', type: 'line', source: 'ofm', 'source-layer': 'transportation', filter: ['match', ['get', 'class'], ['motorway', 'trunk', 'primary'], true, false], paint: { 'line-color': cssVar('--map-line'), 'line-width': ['interpolate', ['linear'], ['zoom'], 5, 0.4, 11, 2], 'line-opacity': 0.8 } },
      { id: 'places', type: 'symbol', source: 'ofm', 'source-layer': 'place', minzoom: 6.5, filter: ['match', ['get', 'class'], ['city', 'town'], true, false], layout: { 'text-field': ['coalesce', ['get', 'name:en'], ['get', 'name']], 'text-font': ['Noto Sans Regular'], 'text-size': ['interpolate', ['linear'], ['zoom'], 6, 10, 11, 14] }, paint: { 'text-color': cssVar('--ink-3'), 'text-halo-color': cssVar('--map-land'), 'text-halo-width': 1.2 } },
    );
  }
  layers.push({ id: 'border', type: 'line', source: 'texas', paint: { 'line-color': cssVar('--flare'), 'line-width': 1.1, 'line-opacity': 0.55 } });
  return { version: 8, glyphs: 'https://tiles.openfreemap.org/fonts/{fontstack}/{range}.pbf', sources, layers };
}

export function mapView(root) {
  const wrap = el('div', { class: 'mapwrap' });
  const canvas = el('div', { id: 'map', role: 'application', 'aria-label': 'Map of tracked Texas startups and investors. The same records are listed in the panel opened by the counts above.' });
  const readout = el('div', { class: 'map-readout' });
  const legend = el('div', { class: 'map-legend' });
  const scrub = el('div', { class: 'scrub' });
  wrap.append(canvas, readout, legend, scrub);
  root.append(wrap);

  const layers = { startups: true, investors: true };
  let map; let overlay; let popup; let filters; let year = null; let timer = null; let dead = false;
  const ready = (async () => {
    await Promise.all([loadScript('vendor/maplibre-gl.js'), loadScript('vendor/deck.gl.min.js'),
      new Promise((r) => { if (!$('link[data-ml]')) document.head.append(el('link', { rel: 'stylesheet', href: 'vendor/maplibre-gl.css', 'data-ml': true })); r(); })]);
    const texas = await (await fetch('data/texas.json')).json();
    let tiles = false;
    try { tiles = (await fetch('https://tiles.openfreemap.org/planet', { signal: AbortSignal.timeout(2500) })).ok; } catch { tiles = false; }
    if (dead) return;
    map = new maplibregl.Map({ container: canvas, style: style(texas, tiles), bounds: TEXAS_BOUNDS, fitBoundsOptions: { padding: pad() }, maxZoom: 13, minZoom: 3.5, attributionControl: false, dragRotate: false });
    // phone: top-right, clear of the timeline; collapsed to its (i) button on every screen
    map.addControl(new maplibregl.AttributionControl({ compact: true }), innerWidth < 820 ? 'top-right' : 'bottom-right');
    const fold = () => canvas.querySelector('.maplibregl-ctrl-attrib')?.classList.remove('maplibregl-compact-show');
    map.once('load', fold); map.once('idle', fold);
    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'bottom-right');
    overlay = new deck.MapboxOverlay({ layers: [] });
    map.addControl(overlay);
    map.on('zoom', draw);
    map.texas = texas;
    map.tiles = tiles;
    draw();
  })().catch((e) => { canvas.replaceChildren(el('div', { class: 'empty' }, `The map could not start: ${e.message}. The counts above still open their records.`)); });

  function pad() {
    return innerWidth < 820 ? { top: 90, bottom: 150, left: 10, right: 10 } : { top: 120, bottom: 140, left: 40, right: 40 };
  }

  const visible = () => {
    const list = filtered(filters);
    return year == null ? list : list.filter((c) => c.since && c.since <= year);
  };

  function investorsFor(companies) {
    const ids = new Set(companies.flatMap((c) => c.investors));
    const narrowed = filters.metro.length || filters.ind.length;
    const pe = D.meta.vocab.investor_types.indexOf('growth_pe'); // venture investors only on the map
    return D.investors.filter((v) => v.tx && v.type !== pe && v.lat != null && (!narrowed || ids.has(v.i)));
  }

  function show(c, lngLat) {
    popup?.remove();
    const vocab = D.meta.vocab;
    popup = new maplibregl.Popup({ offset: 10, maxWidth: '300px' }).setLngLat(lngLat).setDOMContent(el('div', { class: 'pc' },
      el('h4', {}, el('a', { href: `#/startups/${c.id}` }, c.name)),
      el('div', { class: 'w' }, [c.city, c.inds.map((i) => D.industries[i].label).join(', ')].filter(Boolean).join(' · ')),
      c.desc ? el('p', {}, c.desc) : null,
      el('span', { class: `badge ${vocab.labels[c.label]}` }, vocab.labels[c.label].toLowerCase()),
      el('div', { class: 'w' }, c.investors.length ? `Listed by ${c.investors.map((i) => D.investors[i].name).join(', ')}` : 'No tracked investor link'))).addTo(map);
  }

  function draw() {
    if (!overlay || !filters) return;
    const list = visible();
    const zoom = map.getZoom();
    const flare = cssVar('--flare'); const bonnet = cssVar('--bonnet'); const hot = cssVar('--flare-hot');
    const dark = document.documentElement.dataset.theme === 'dark';
    const out = [];
    if (layers.startups) {
      // glow: two wide faint discs under each point; they add up to a heat where companies crowd
      const k = innerWidth < 820 ? 0.55 : 1;
      const thin = Math.min(1, 900 / Math.max(list.length, 1)); // keep the glow from saturating as counts grow
      for (const [id, radius, alpha] of [['glow-wide', 18 * k, dark ? 9 : 7], ['glow-near', 8 * k, dark ? 24 : 16]]) {
        out.push(new deck.ScatterplotLayer({ id, data: list, getPosition: (c) => [c.lon, c.lat], getRadius: radius, radiusUnits: 'pixels', getFillColor: rgb(flare, Math.max(3, Math.round(alpha * thin))), pickable: false }));
      }
      out.push(new deck.ScatterplotLayer({ id: 'companies', data: list, getPosition: (c) => [c.lon, c.lat], radiusUnits: 'pixels', getRadius: zoom < 7 ? 2.2 : zoom < 9 ? 3.4 : 5.5, getFillColor: rgb(dark ? hot : flare, 235), pickable: true, autoHighlight: true, highlightColor: rgb(bonnet, 255), onClick: ({ object, coordinate }) => object && show(object, coordinate), updateTriggers: { getFillColor: dark } }));
    }
    if (layers.investors) {
      const inv = investorsFor(list);
      out.push(new deck.TextLayer({ id: 'investors', data: inv, getPosition: (v) => [v.lon, v.lat], getText: () => '◆', characterSet: ['◆'], getSize: zoom < 7 ? 11 : 17, getColor: rgb(bonnet, 255), pickable: true, onClick: ({ object, coordinate }) => {
        if (!object) return;
        popup?.remove();
        popup = new maplibregl.Popup({ offset: 12 }).setLngLat(coordinate).setDOMContent(el('div', { class: 'pc' }, el('h4', {}, el('a', { href: `#/investors/${object.id}` }, object.name)), el('div', { class: 'w' }, `${object.city}, ${object.state}`), object.desc ? el('p', {}, object.desc) : null,
          el('div', { class: 'go' }, el('button', { class: 'btn small', onclick: () => openLedger(object.name, 'Tracked Texas companies it lists', list.filter((c) => c.investors.includes(object.i))) }, `${num(list.filter((c) => c.investors.includes(object.i)).length)} tracked Texas companies`)))).addTo(map);
      } }));
    }
    if (zoom < 7.5) {
      const per = D.metros.map((m, i) => ({ ...m, i, n: list.filter((c) => c.metro === i).length })).filter((m) => m.n && m.key !== 'rest-of-texas');
      // on a small map only the largest metros get a label, so none collide
      const phone = innerWidth < 820;
      const top = per.sort((a, b) => b.n - a.n).slice(0, phone ? 4 : zoom < 6.4 ? 7 : 17);
      // labels around the Austin / San Antonio / Houston / College Station cluster are pushed apart
      const nudge = { austin: [phone ? -34 : -46, -22], 'san-antonio': [phone ? -40 : -30, 24], houston: [phone ? 6 : 26, 26], 'college-station': [70, -26] };
      out.push(new deck.TextLayer({ id: 'metro-labels', data: top, getPosition: (m) => [m.lon, m.lat], getText: (m) => `${m.name} ${num(m.n)}`, characterSet: 'auto', fontFamily: 'Archivo, sans-serif', fontWeight: 650, getSize: phone ? 11 : 12.5, getColor: rgb(cssVar('--ink')), background: true, getBackgroundColor: rgb(cssVar('--surface'), 215), backgroundPadding: [6, 3], getPixelOffset: (m) => nudge[m.key] || [0, -22], pickable: true, onClick: ({ object }) => object && map.flyTo({ center: [object.lon, object.lat], zoom: 9.3, duration: reducedMotion() ? 0 : 1400 }), updateTriggers: { getText: list.length, getColor: dark, getBackgroundColor: dark } }));
    }
    overlay.setProps({ layers: out, getCursor: ({ isHovering }) => (isHovering ? 'pointer' : 'grab') });
  }

  function chrome() {
    const list = visible();
    const inv = investorsFor(list);
    const head = year == null ? '' : `By ${year}, `;
    readout.replaceChildren(
      el('h1', {}, head,
        el('button', { onclick: () => openLedger(`${num(list.length)} tracked startups`, year == null ? 'Matching the current filters' : `First seen ${year} or earlier`, list) }, `${num(list.length)} tracked startups`),
        ' and ', el('button', { class: 'inv', onclick: () => openInvestors(`${num(inv.length)} Texas investors`, inv) }, `${num(inv.length)} Texas investor${inv.length === 1 ? '' : 's'}`), ' on the map'),
      el('p', {}, 'Built only from public sources, so this is what is tracked, not everything that exists. Tap a point, a metro or a number to see the records.'),
    );
    const sw = (key, cls, label) => {
      const box = el('input', { type: 'checkbox' });
      box.checked = layers[key];
      box.addEventListener('change', () => { layers[key] = box.checked; draw(); });
      return el('label', {}, box, el('span', { class: `sw ${cls}`, 'aria-hidden': 'true' }), label);
    };
    legend.replaceChildren(el('h3', {}, 'Layers'), sw('startups', 'dot', 'Startups'), sw('investors', 'dia', 'Texas investors'),
      el('div', { class: 'note' }, 'Points sit at the middle of a ZIP code or city, never a street address.'));
    drawScrub();
  }

  function drawScrub() {
    const all = filtered(filters, { ignoreTime: true });
    const last = Number(D.meta.as_of.slice(0, 4));
    const years = d3.range(D.meta.start_year, last + 1);
    const counts = years.map((y) => all.filter((c) => c.since && c.since <= y).length);
    const max = Math.max(1, ...counts);
    const undated = all.filter((c) => !c.since).length;
    const at = year ?? last;
    const slider = el('input', { type: 'range', min: years[0], max: last, value: at, step: 1, 'aria-label': 'Show companies first seen by year' });
    slider.addEventListener('input', () => { stop(); year = Number(slider.value) >= last ? null : Number(slider.value); chrome(); draw(); scrub.querySelector('input').focus(); });
    scrub.replaceChildren(
      el('div', { class: 'scrub-top' }, el('span', { class: 'yr' }, at), el('span', { class: 'ct' }, `${num(counts[years.indexOf(at)])} tracked companies first seen by then${undated ? `, ${num(undated)} more undated` : ''}`),
        el('button', { class: 'btn small play', onclick: () => (timer ? (stop(), chrome()) : play(years)) }, timer ? 'Pause' : 'Play')),
      el('div', { class: 'scrub-bars', 'aria-hidden': 'true' }, years.map((y, i) => el('i', { class: y <= at ? 'on' : '', style: `height:${(counts[i] / max) * 100}%` }))),
      slider,
      el('div', { class: 'scrub-axis' }, el('span', {}, years[0]), el('span', {}, last)),
    );
  }

  function stop() { clearInterval(timer); timer = null; }

  function play(years) {
    let i = year == null ? 0 : years.indexOf(year);
    const step = () => {
      year = i >= years.length - 1 ? null : years[i];
      if (year == null) stop();
      chrome(); draw(); i += 1;
    };
    timer = setInterval(step, reducedMotion() ? 1400 : 700);
    step();
  }

  return {
    update(f) { filters = f; chrome(); draw(); },
    theme() { if (map?.texas) { map.setStyle(style(map.texas, map.tiles)); } chrome(); draw(); },
    destroy() { dead = true; stop(); popup?.remove(); map?.remove(); void ready; },
  };
}
