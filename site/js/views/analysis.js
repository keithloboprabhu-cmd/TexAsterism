// Capital flow, industries, metro face-off, the pulse and the network.
import { el, num, money, reducedMotion } from '../util.js';
import { D, filtered } from '../data.js';
import { openLedger, setFilter, route } from '../app.js';

const NS = 'http://www.w3.org/2000/svg';
const svg = (tag, attrs = {}, ...kids) => {
  const n = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) { if (k.startsWith('on')) n.addEventListener(k.slice(2), v); else if (v != null) n.setAttribute(k, v); }
  n.append(...kids.flat().filter((x) => x != null));
  return n;
};
const head = (title, lede, tools) => el('div', { class: 'page-head' }, el('div', {}, el('h1', {}, title), el('p', { class: 'lede' }, lede)), tools ? el('div', { class: 'tools' }, tools) : null);
const panel = (title, cap, ...body) => el('div', { class: 'panel' }, el('h2', {}, title), cap ? el('div', { class: 'cap' }, cap) : null, ...body);
const simple = (header, rows) => el('div', { class: 'tbl-wrap' }, el('table', { class: 'tbl' },
  el('thead', {}, el('tr', {}, header.map((h) => el('th', { class: h.num ? 'num' : '' }, h.t)))),
  el('tbody', {}, rows.map((r) => el('tr', {}, r.map((v, i) => el('td', { class: header[i].num ? 'num' : '' }, v)))))));
const bar = (label, value, max, text, onclick) => [el('span', { class: 'lab' }, label),
  el('button', { class: 'bar', style: value ? `width:${(value / max) * 100}%` : 'visibility:hidden', onclick, 'aria-label': `${label}: ${text}` }), el('span', { class: 'val' }, text)];
const company = (c) => el('a', { class: 'name', href: `#/startups/${c.id}` }, c.name);
const year = (d) => (d ? Number(String(d).slice(0, 4)) : null);
const lastYear = () => year(D.meta.as_of);
const view = (root, paint) => { const page = el('div', { class: 'page' }); root.append(page); return { update(f) { paint(page, f); }, theme() {} }; };

// ---------------------------------------------------------------- the pulse
export function pulseView(root) {
  return view(root, (page, f) => {
    const list = filtered(f);
    const ids = new Set(list.map((c) => c.i));
    const raises = D.rounds.filter((r) => ids.has(r.c) && r.date && r.date <= D.meta.as_of && r.amount && r.kind === 'equity')
      .sort((a, b) => b.date.localeCompare(a.date) || b.amount - a.amount).slice(0, 25);
    const fresh = list.filter((c) => c.first_seen && c.first_seen >= lastYear()).sort((a, b) => String(b.last || '').localeCompare(String(a.last || ''))).slice(0, 25);
    const funds = [...D.funds].filter((x) => x.date && x.date <= D.meta.as_of).sort((a, b) => b.date.localeCompare(a.date)).slice(0, 15);
    const exits = D.exits.filter((x) => ids.has(x.c) && x.date).sort((a, b) => b.date.localeCompare(a.date)).slice(0, 20);
    const names = (r) => (r.investors.length ? r.investors.slice(0, 3).map((i) => D.investors[i].name).join(', ') + (r.investors.length > 3 ? ` and ${r.investors.length - 3} more` : '') : 'not disclosed');
    page.replaceChildren(
      head('The pulse', `The latest tracked events, as of ${D.meta.as_of}. SEC filings appear weeks after a raise, and many raises never appear.`),
      el('h2', { class: 'sec' }, 'Latest raises'),
      simple([{ t: 'Date' }, { t: 'Company' }, { t: 'Equity', num: true }, { t: 'Named investors' }, { t: 'Source' }],
        raises.map((r) => [r.date, company(D.companies[r.c]), money(r.amount), names(r), el('a', { href: r.url, target: '_blank', rel: 'noopener' }, r.announced ? 'Announcement' : 'SEC filing')])),
      el('div', { class: 'cols', style: 'margin-top:22px' },
        panel(`First seen in ${lastYear()}`, 'Newly visible to these sources, not necessarily newly founded.', el('div', { class: 'kv-list' }, fresh.map((c) => el('a', { href: `#/startups/${c.id}` }, el('b', {}, c.name), el('span', {}, c.city || ''))))),
        panel('New venture fund filings', 'Texas funds, from Form D. Not filtered by metro or industry. A fund filing is not a startup raise.', el('div', { class: 'kv-list' }, funds.map((x) => el('a', { href: x.url, target: '_blank', rel: 'noopener' }, el('b', {}, x.name), el('span', {}, [x.date.slice(0, 7), x.amount ? money(x.amount) : null].filter(Boolean).join(', ')))))),
        panel('Exits and closures', 'Acquisitions, listings and shutdowns found so far.', el('div', { class: 'kv-list' }, exits.map((x) => el('a', { href: `#/startups/${D.companies[x.c].id}` }, el('b', {}, D.companies[x.c].name), el('span', {}, `${x.date}, ${x.label}`)))))),
    );
  });
}

// ---------------------------------------------------------------- industries
export function industriesView(root) {
  let pick = null;
  return view(root, function paint(page, f) {
    const list = filtered(f);
    const groups = D.industries.map((x, i) => ({ ...x, i, list: list.filter((c) => c.inds[0] === i) })).filter((g) => g.list.length);
    const known = groups.filter((g) => g.key !== 'other').sort((a, b) => b.list.length - a.list.length);
    if (pick == null || !known.some((g) => g.i === pick)) pick = known[0]?.i ?? null;
    const unknown = groups.find((g) => g.key === 'other')?.list.length || 0;
    const W = 1000; const H = 420;
    const tree = d3.treemap().size([W, H]).paddingInner(3)(d3.hierarchy({ children: known }).sum((d) => d.list?.length || 0));
    const map = svg('svg', { viewBox: `0 0 ${W} ${H}`, class: 'treemap', role: 'group', 'aria-label': 'Tracked startups by primary industry' },
      tree.leaves().map((n) => {
        const g = n.data; const w = n.x1 - n.x0; const h = n.y1 - n.y0;
        const node = svg('g', { transform: `translate(${n.x0},${n.y0})`, tabindex: '0', role: 'button', class: g.i === pick ? 'on' : '', 'aria-label': `${g.label}: ${g.list.length}`,
          onclick: () => { pick = g.i; paint(page, f); }, onkeydown: (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick = g.i; paint(page, f); } } },
          svg('rect', { width: w, height: h, rx: 4 }));
        if (w > 90 && h > 40) node.append(svg('text', { x: 10, y: 22 }, g.label), svg('text', { x: 10, y: 42, class: 'n' }, num(g.list.length)));
        return node;
      }));
    const years = d3.range(D.meta.start_year, lastYear() + 1);
    const spark = (g) => {
      const vals = years.map((y) => g.list.filter((c) => c.first_seen === y).length);
      const x = d3.scaleLinear([0, years.length - 1], [2, 198]); const y = d3.scaleLinear([0, Math.max(1, ...vals)], [46, 4]);
      return el('div', { class: 'spark' }, el('div', {}, el('b', {}, g.label)),
        svg('svg', { viewBox: '0 0 200 50', role: 'img', 'aria-label': `${g.label} first seen per year: ${years.map((v, i) => `${v} ${vals[i]}`).join(', ')}` }, svg('path', { d: d3.line((d, i) => x(i), (d) => y(d))(vals) })),
        el('div', { class: 'muted' }, `${years[0]}: ${vals[0]}. ${years.at(-2)}: ${vals.at(-2)}.`));
    };
    const metroIdx = D.metros.map((m, i) => i).filter((i) => list.filter((c) => c.metro === i).length >= 30);
    const spec = known.slice(0, 10).map((g) => [g.label, ...metroIdx.map((m) => {
      const inMetro = list.filter((c) => c.metro === m && c.inds[0] !== D.industries.length - 1);
      const n = inMetro.filter((c) => c.inds[0] === g.i).length;
      const share = n / Math.max(1, inMetro.length);
      const base = g.list.length / Math.max(1, list.length - unknown);
      return n >= 5 ? `${(share / base).toFixed(1)}× (${n})` : el('span', { class: 'muted' }, `(${n})`);
    })]);
    const g = known.find((x) => x.i === pick);
    const inv = new Map();
    if (g) { const ids = new Set(g.list.map((c) => c.i)); for (const l of D.links) if (ids.has(l.c)) inv.set(l.i, (inv.get(l.i) || new Set()).add(l.c)); }
    page.replaceChildren(
      head('Industries', `By primary industry. ${num(unknown)} tracked companies are left out of this page because no source describes what they do.`),
      map,
      el('h2', { class: 'sec' }, 'Companies first seen each year'),
      el('p', { class: 'muted' }, `Each line has its own scale. ${lastYear()} is partial and recent years lag, so a falling end is not evidence of cooling.`),
      el('div', { class: 'sparks' }, known.slice(0, 12).map(spark)),
      el('h2', { class: 'sec' }, 'Metro specialization'),
      el('p', { class: 'muted' }, 'A metro’s share of an industry divided by the statewide share. 1.0× is average. Shown from five companies up; counts in brackets.'),
      simple([{ t: 'Industry' }, ...metroIdx.map((i) => ({ t: D.metros[i].short, num: true }))], spec),
      g ? el('div', { class: 'cols', style: 'margin-top:22px' },
        panel(`Largest tracked raises in ${g.label}`, 'Equity seen in filings and announcements.', el('div', { class: 'kv-list' }, [...g.list].sort((a, b) => b.equity - a.equity).slice(0, 12).map((c) => el('a', { href: `#/startups/${c.id}` }, el('b', {}, c.name), el('span', {}, c.equity ? money(c.equity) : 'none seen'))))),
        panel(`Investors linked to most ${g.label} startups`, 'Ranked by number of tracked companies linked, which depends on which portfolios could be read.', el('div', { class: 'kv-list' }, [...inv.entries()].sort((a, b) => b[1].size - a[1].size).slice(0, 12).map(([i, s]) => el('a', { href: `#/investors/${D.investors[i].id}` }, el('b', {}, D.investors[i].name), el('span', {}, `${s.size} companies`)))))) : null,
    );
  });
}

// ---------------------------------------------------------------- metro face-off
export function metrosView(root) {
  return view(root, function paint(page, f) {
    const { params } = route();
    const chosen = (params.get('cmp') || 'austin,dfw,houston').split(',').filter((k) => D.metros.some((m) => m.key === k));
    const base = filtered({ ...f, metro: [] });
    const since = lastYear() - 5;
    const stats = chosen.map((k) => {
      const i = D.metros.findIndex((m) => m.key === k); const m = D.metros[i];
      const cs = base.filter((c) => c.metro === i); const ids = new Set(cs.map((c) => c.i));
      const rs = D.rounds.filter((r) => ids.has(r.c) && r.kind === 'equity' && r.amount && year(r.date) >= since);
      const gs = D.grants.filter((g) => ids.has(g.c) && year(g.date) >= since);
      return { m, i, cs, startups: cs.length, pc: (cs.length / m.population) * 1e5, raised: d3.sum(rs, (r) => r.amount), median: d3.median(rs, (r) => r.amount) || 0,
        rounds: rs.length, grants: d3.sum(gs, (g) => g.amount || 0), inv: D.investors.filter((v) => v.metro === i && D.meta.vocab.investor_types[v.type] !== 'growth_pe').length };
    });
    const chart = (title, cap, get, fmt, clickable) => {
      const max = Math.max(1e-9, ...stats.map(get));
      return panel(title, cap, el('div', { class: 'bars' }, stats.flatMap((s) => bar(s.m.name, get(s), max, fmt(get(s)), clickable ? () => openLedger(`${s.m.name}: ${num(s.cs.length)} tracked startups`, 'Matching the current filters', s.cs) : null))));
    };
    page.replaceChildren(
      head('Metro face-off', 'Pick two or more metros. Per-person figures use Census 2024 county estimates.'),
      el('div', { class: 'picks', role: 'group', 'aria-label': 'Metros to compare' }, D.metros.filter((m) => m.key !== 'rest-of-texas').map((m) => {
        const on = chosen.includes(m.key);
        return el('button', { class: `chip${on ? ' on' : ''}`, 'aria-pressed': String(on), onclick: () => setFilter('cmp', on ? chosen.filter((x) => x !== m.key) : [...chosen, m.key]) }, m.name);
      })),
      el('div', { class: 'cols' },
        chart('Tracked startups', 'Matching the filters.', (s) => s.startups, num, true),
        chart('Per 100,000 residents', 'Tracked startups per person.', (s) => s.pc, (v) => v.toFixed(1), true),
        chart(`Equity raised since ${since}`, 'Totals are driven by a few very large raises, including holding companies.', (s) => s.raised, money),
        chart(`Raises since ${since}`, 'Equity rounds with a known amount.', (s) => s.rounds, num),
        chart('Median raise', 'Less affected by the largest rounds than the total.', (s) => s.median, money),
        chart(`Public research and state grants since ${since}`, 'SBIR, STTR and state awards. Not added to equity.', (s) => s.grants, money),
        chart('Venture investors based there', 'Firms with a stated headquarters in the metro.', (s) => s.inv, num)),
      el('h2', { class: 'sec' }, 'Leading industries'),
      el('div', { class: 'cols' }, stats.map((s) => panel(s.m.name, null, el('div', { class: 'kv-list' }, d3.rollups(s.cs.filter((c) => D.industries[c.inds[0]].key !== 'other'), (v) => v.length, (c) => c.inds[0]).sort((a, b) => b[1] - a[1]).slice(0, 6).map(([i, n]) => el('a', { href: `#/startups?metro=${s.m.key}&ind=${D.industries[i].key}` }, el('b', {}, D.industries[i].label), el('span', {}, num(n)))))))),
    );
  });
}

// ---------------------------------------------------------------- capital flow
let sankeyReady = null;
const loadSankey = () => sankeyReady || (sankeyReady = new Promise((ok, no) => { const s = el('script', { src: 'vendor/d3-sankey.min.js' }); s.onload = ok; s.onerror = no; document.head.append(s); }));

export function flowView(root) {
  let us = null;
  return view(root, async (page, f) => {
    if (!us) us = await (await fetch('data/us.json')).json();
    await loadSankey();
    const list = filtered(f); const ids = new Set(list.map((c) => c.i));
    const flows = [];   // one per investor taking part in an announced round
    let noNames = 0; let rounds = 0;
    for (const r of D.rounds) {
      if (!ids.has(r.c) || !r.announced) continue;
      rounds += 1;
      if (!r.investors.length) noNames += 1;
      for (const i of r.investors) flows.push({ v: D.investors[i], c: D.companies[r.c], stage: r.stage });
    }
    const region = (v) => (v.tx ? 'Texas' : v.region === 'Unknown' ? 'Location not stated' : v.region);
    const metro = (c) => D.metros[c.metro].name;
    const ind = (c) => (D.industries[c.inds[0]].key === 'other' ? 'Unclassified' : D.industries[c.inds[0]].label);
    const stage = (s) => (!s ? 'Stage not stated' : /^pre-?seed|^seed|angel/.test(s) ? 'Seed' : /series-?a/.test(s) ? 'Series A' : /series-?b/.test(s) ? 'Series B' : /series-?[c-z]|growth|late/.test(s) ? 'Series C and later' : 'Other stage');
    const top = (get, n) => new Set(d3.rollups(flows, (v) => v.length, get).sort((a, b) => b[1] - a[1]).slice(0, n).map((d) => d[0]));
    const tm = top((x) => metro(x.c), 5); const ti = top((x) => ind(x.c), 7);
    const path = (x) => [region(x.v), tm.has(metro(x.c)) ? metro(x.c) : 'Other metros', ti.has(ind(x.c)) ? ind(x.c) : 'Other industries', stage(x.stage)];

    // ---- arcs: investor headquarters -> company metro
    const W = 1000; const H = 560;
    const proj = d3.geoAlbersUsa().fitSize([W, H], us); const geo = d3.geoPath(proj);
    const pairs = d3.rollups(flows.filter((x) => x.v.lat != null && !x.v.tx), (v) => v.length, (x) => `${x.v.city}, ${x.v.state}`, (x) => x.c.metro);
    const arcs = [];
    for (const [place, per] of pairs) for (const [m, n] of per) {
      const v = flows.find((x) => `${x.v.city}, ${x.v.state}` === place).v;
      const a = proj([v.lon, v.lat]); const b = proj([D.metros[m].lon, D.metros[m].lat]);
      if (a && b) arcs.push({ place, m, n, a, b });
    }
    arcs.sort((x, y) => y.n - x.n);
    const shown = arcs.slice(0, 80);
    const located = flows.filter((x) => x.v.lat != null).length;
    const arcSvg = svg('svg', { viewBox: `0 0 ${W} ${H}`, class: `arcs${reducedMotion() ? '' : ' flow'}`, role: 'img', 'aria-label': 'Arcs from out-of-state investor headquarters to Texas metros. The same figures are in the table below.' },
      us.features.map((s) => svg('path', { d: geo(s), class: s.properties.st === 'TX' ? 'tx' : 'st' })),
      shown.map((x) => {
        const dx = x.b[0] - x.a[0]; const dy = x.b[1] - x.a[1];
        const c = [(x.a[0] + x.b[0]) / 2, (x.a[1] + x.b[1]) / 2 - Math.hypot(dx, dy) * 0.22];
        return svg('path', { d: `M${x.a}Q${c} ${x.b}`, class: 'arc', 'stroke-width': Math.min(7, 0.8 + Math.sqrt(x.n) * 0.7) }, svg('title', {}, `${x.place} to ${D.metros[x.m].name}: ${x.n} round participations`));
      }),
      [...new Set(shown.map((x) => x.place))].slice(0, 6).map((p) => { const x = shown.find((y) => y.place === p); return svg('text', { x: x.a[0], y: x.a[1] - 6, 'text-anchor': 'middle' }, p.split(',')[0]); }));

    // ---- sankey
    const nodes = new Map(); const links = new Map();
    const node = (col, name) => { const k = `${col}|${name}`; if (!nodes.has(k)) nodes.set(k, { k, col, name }); return k; };
    for (const x of flows) { const p = path(x).map((n, i) => node(i, n)); for (let i = 0; i < 3; i += 1) { const k = `${p[i]}>${p[i + 1]}`; if (!links.has(k)) links.set(k, { source: p[i], target: p[i + 1], value: 0, flows: [] }); const l = links.get(k); l.value += 1; l.flows.push(x); } }
    let sankeyEl = el('div', { class: 'empty' }, 'No named investors in announced rounds match these filters.');
    if (flows.length) {
      const g = d3.sankey().nodeId((d) => d.k).nodeWidth(12).nodePadding(9).nodeAlign((d) => d.col).extent([[1, 24], [999, 619]])({ nodes: [...nodes.values()].map((d) => ({ ...d })), links: [...links.values()].map((d) => ({ ...d })) });
      const records = (title, fl) => openLedger(title, `${num(fl.length)} investor participations in announced rounds`, [...new Set(fl.map((x) => x.c))]);
      sankeyEl = el('div', { class: 'scroll-x' }, svg('svg', { viewBox: '0 0 1000 624', class: 'sankey', role: 'group', 'aria-label': 'Flow from investor region to metro, industry and stage' },
        ['Investor region', 'Company metro', 'Industry', 'Stage'].map((t, i) => svg('text', { x: [1, 333, 665, 999][i], y: 12, class: 'colh', 'text-anchor': i === 3 ? 'end' : 'start' }, t)),
        g.links.map((l) => svg('path', { d: d3.sankeyLinkHorizontal()(l), class: 'band', 'stroke-width': Math.max(1, l.width), onclick: () => records(`${l.source.name} to ${l.target.name}`, l.flows) }, svg('title', {}, `${l.source.name} to ${l.target.name}: ${l.value}`))),
        g.nodes.map((n) => svg('g', {}, svg('rect', { x: n.x0, y: n.y0, width: n.x1 - n.x0, height: Math.max(1, n.y1 - n.y0), tabindex: '0', onclick: () => records(n.name, [...(n.sourceLinks.length ? n.sourceLinks : n.targetLinks)].flatMap((l) => l.flows)) }, svg('title', {}, `${n.name}: ${n.value}`)),
          (n.y1 - n.y0 > 9) ? svg('text', { x: n.col === 3 ? n.x0 - 6 : n.x1 + 6, y: (n.y0 + n.y1) / 2 + 4, 'text-anchor': n.col === 3 ? 'end' : 'start' }, `${n.name} ${n.value}`) : null))));
    }
    const byRegion = d3.rollups(flows, (v) => [v.length, new Set(v.map((x) => x.v.i)).size], (x) => region(x.v)).sort((a, b) => b[1][0] - a[1][0]);
    const stated = flows.filter((x) => region(x.v) !== 'Location not stated');
    const outShare = stated.length ? Math.round((stated.filter((x) => !x.v.tx).length / stated.length) * 100) : 0;
    page.replaceChildren(
      head('Capital flow', 'Who joins announced rounds in Texas startups. Width counts participations, not dollars: cheque sizes are not public, so nothing is split.'),
      el('div', { class: 'note-box' }, el('b', {}, stated.length >= flows.length / 2
        ? `${outShare}% of participations by investors whose location is stated come from outside Texas.`
        : `An out-of-state share cannot be given yet: a location is stated for only ${num(stated.length)} of ${num(flows.length)} participations.`),
        ` Based on ${num(flows.length)} participations in ${num(rounds)} announced rounds. ${num(noNames)} of those rounds name no investor, ${num(flows.length - stated.length)} participations have no stated investor location, and rounds known only from SEC filings name nobody at all.`),
      arcSvg,
      el('p', { class: 'muted' }, `Arcs show the ${num(shown.length)} largest out-of-state city to metro routes, among ${num(located)} participations where the investor’s city is stated.`),
      el('h2', { class: 'sec' }, 'Region to metro to industry to stage'),
      sankeyEl,
      el('h2', { class: 'sec' }, 'The same figures as a table'),
      simple([{ t: 'Investor region' }, { t: 'Participations', num: true }, { t: 'Investors', num: true }], byRegion.map(([r, [n, k]]) => [r, num(n), num(k)])),
    );
  });
}

// ---------------------------------------------------------------- network
export function networkView(root) {
  let open = null; let sim = null; let started = false;
  const v = view(root, function paint(page, f) {
    sim?.stop();
    const ids = new Set(filtered(f).map((c) => c.i));
    const byInv = new Map();
    for (const l of D.links) if (ids.has(l.c)) byInv.set(l.i, (byInv.get(l.i) || new Set()).add(l.c));
    const ranked = [...byInv.entries()].sort((a, b) => b[1].size - a[1].size);
    if (!started && ranked.length) { open = new Set([`i${ranked.find(([i]) => D.investors[i].tx)?.[0] ?? ranked[0][0]}`]); started = true; }
    open = open || new Set();
    const nodes = new Map(); const links = new Map();
    const add = (key) => { if (!nodes.has(key)) { const i = Number(key.slice(1)); nodes.set(key, key[0] === 'i' ? { key, inv: true, name: D.investors[i].name, id: D.investors[i].id } : { key, inv: false, name: D.companies[i].name, id: D.companies[i].id }); } return key; };
    const link = (i, c) => links.set(`${i}-${c}`, { source: add(`i${i}`), target: add(`c${c}`) });
    for (const key of open) {
      const i = Number(key.slice(1));
      add(key);
      if (key[0] === 'i') [...(byInv.get(i) || [])].sort((a, b) => D.companies[b].investors.length - D.companies[a].investors.length).slice(0, 25).forEach((c) => link(i, c));
      else (D.companies[i]?.investors || []).slice(0, 15).forEach((x) => { if (byInv.has(x)) link(x, i); });
    }
    const W = 1000; const H = 620;
    const ns = [...nodes.values()]; const ls = [...links.values()].map((l) => ({ ...l }));
    const lineEls = ls.map(() => svg('line', {}));
    const nodeEls = ns.map((n) => {
      const toggle = () => { if (open.has(n.key)) open.delete(n.key); else open.add(n.key); paint(page, f); };
      return svg('g', { class: `nd ${n.inv ? 'inv' : 'co'}${open.has(n.key) ? ' on' : ''}`, tabindex: '0', role: 'button', 'aria-label': `${n.name}. ${open.has(n.key) ? 'Collapse' : 'Expand'}`,
        onclick: toggle, onkeydown: (e) => { if (e.key === 'Enter') toggle(); } },
        n.inv ? svg('rect', { x: -6, y: -6, width: 12, height: 12, transform: 'rotate(45)' }) : svg('circle', { r: 5 }),
        svg('text', { x: 9, y: 4 }, n.name), svg('title', {}, n.name));
    });
    const place = () => {
      ls.forEach((l, i) => { lineEls[i].setAttribute('x1', l.source.x); lineEls[i].setAttribute('y1', l.source.y); lineEls[i].setAttribute('x2', l.target.x); lineEls[i].setAttribute('y2', l.target.y); });
      ns.forEach((n, i) => { n.x = Math.max(12, Math.min(W - 12, n.x)); n.y = Math.max(12, Math.min(H - 12, n.y)); nodeEls[i].setAttribute('transform', `translate(${n.x},${n.y})`); });
    };
    sim = d3.forceSimulation(ns).force('link', d3.forceLink(ls).id((d) => d.key).distance(80)).force('charge', d3.forceManyBody().strength(-260)).force('center', d3.forceCenter(W / 2, H / 2)).force('collide', d3.forceCollide(22)).force('x', d3.forceX(W / 2).strength(0.04)).force('y', d3.forceY(H / 2).strength(0.07)).stop();
    sim.tick(220);
    place();
    const pick = el('select', { class: 'btn', 'aria-label': 'Add an investor to the graph', onchange: (e) => { if (e.target.value) { open.add(e.target.value); paint(page, f); } } },
      el('option', { value: '' }, 'Add an investor'), ranked.slice(0, 150).map(([i, s]) => el('option', { value: `i${i}` }, `${D.investors[i].name} (${s.size})`)));
    page.replaceChildren(
      head('Network', 'Diamonds are investors, dots are startups. Select one to expand or collapse its links. Up to 25 companies show per investor.', [pick, el('button', { class: 'btn', onclick: () => { open.clear(); started = false; paint(page, f); } }, 'Start over')]),
      el('div', { class: 'scroll-x' }, svg('svg', { viewBox: `0 0 ${W} ${H}`, class: `net${ns.length > 70 ? ' dense' : ''}`, role: 'group', 'aria-label': 'Investor and company links' }, lineEls, nodeEls)),
      el('h2', { class: 'sec' }, 'The same links as a table'),
      simple([{ t: 'Investor' }, { t: 'Company' }], ls.slice(0, 100).map((l) => [el('a', { href: `#/investors/${l.source.id}` }, l.source.name), el('a', { href: `#/startups/${l.target.id}` }, l.target.name)])),
    );
  });
  return { ...v, destroy() { sim?.stop(); } };
}
