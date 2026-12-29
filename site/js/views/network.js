// Co-investors: who has a sourced link to the same tracked Texas startups as a chosen investor.
import { D, esc, group, href, invLink, num, pct, sel, typeLabel, uniq } from '../core.js';
import { bars, dataTable, head, kpis, openLedger, opener, panel } from '../ui.js';
import { miniSky } from '../minisky.js';
const SERIES = ['--bonnet', '--sage', '--violet'];

export function render(main, id) {
  const s = sel(), page = document.createElement('div'); page.className = 'page'; main.append(page); const open = opener(page);
  const links = uniq(s.links), byInv = group(links, l => l.inv), byCo = group(links, l => l.co), cosOf = v => new Set((byInv.get(v) || []).map(l => l.co));
  // investors, by how many of their startups have another backer
  const ranked = [...byInv.keys()].map(v => [v, [...cosOf(v)].filter(c => byCo.get(c).length > 1).length]).filter(x => x[1]).sort((a, b) => b[1] - a[1] || a[0].name.localeCompare(b[0].name));
  const start = D.invById.get(id) && byInv.has(D.invById.get(id)) ? D.invById.get(id) : ranked[0]?.[0];
  if (!start) { page.innerHTML = head('Co-investors', 'Who backs the same tracked Texas startups.') + '<div class="empty">No investor in these filters shares a startup with another. Clear a filter to see more.</div>'; return; }
  const mine = cosOf(start), co = new Map();
  mine.forEach(c => byCo.get(c).forEach(l => { if (l.inv !== start) (co.get(l.inv) || co.set(l.inv, []).get(l.inv)).push(c); }));
  const rows = [...co].map(([v, cs]) => ({ v, cs, n: cs.length, total: cosOf(v).size })), shared = [...mine].filter(c => byCo.get(c).length > 1), max = Math.max(1, ...rows.map(r => r.n));
  const top = [...rows].sort((a, b) => b.n - a.n).slice(0, 2).map(r => r.v.id), inList = ranked.slice(0, 120).some(x => x[0] === start);
  page.innerHTML = head('Co-investors', 'Who backs the same tracked Texas startups. Choose an investor to see who it invests alongside.',
    `<select id="pick" class="find" aria-label="Investor">${inList ? '' : `<option value="${esc(start.id)}" selected>${esc(start.name)}</option>`}${ranked.slice(0, 120).map(([v]) => `<option value="${esc(v.id)}" ${v === start ? 'selected' : ''}>${esc(v.name)}</option>`).join('')}</select>`)
    + kpis(open, [{ n: num(mine.size), l: `tracked startups linked to ${start.name}`, open: () => openLedger('companies', [...mine], `Startups linked to ${start.name}`) },
      { n: num(shared.length), l: 'of them have another known investor', s: mine.size ? pct(shared.length / mine.size) + ' of its tracked startups' : '', open: () => openLedger('companies', shared, `Startups ${start.name} shares with another investor`) },
      { n: num(rows.length), l: 'co-investors', s: 'with at least one startup in common', open: () => openLedger('investors', rows.map(r => r.v), `Co-investors of ${start.name}`) }])
    + `<p class="note-box"><b>How to read this.</b> Two investors count as co-investors when both have a sourced link to the same startup. The links come from portfolio pages and named rounds, so they may not have invested in the same round, and investors whose portfolio pages could be read look more connected than the rest.</p>
    <figure class="minisky boxed"><div data-sky></div><figcaption><span class="keys">${[start, ...top.map(i => D.invById.get(i))].map((v, k) => `<span><i style="background:var(${SERIES[k]})"></i>${esc(v.name)}</span>`).join('')}</span><a href="${href('sky', { pin: [start.id, ...top].join(',') })}">Open in the night sky</a></figcaption></figure><div data-t></div><div class="stack" data-c style="margin-top:32px"></div>`;
  miniSky(page.querySelector('[data-sky]'), { investors: [start, ...top.map(i => D.invById.get(i))], h: 240 });
  page.querySelector('#pick').onchange = e => { location.hash = href('network/' + e.target.value); };
  dataTable(page.querySelector('[data-t]'), { name: 'co-investors-' + start.id, page: 25, sort: 3, rows, cols: [
    { label: 'Investor', val: r => r.v.name, html: r => `${invLink(r.v)}<div class="d meta">${esc([typeLabel[r.v.typeName], r.v.city].filter(Boolean).join(' · '))}</div>`, nw: true },
    { label: 'Type', val: r => typeLabel[r.v.typeName], hide: true, nw: true },
    { label: 'Based in', val: r => [r.v.city, r.v.state || r.v.country].filter(Boolean).join(', '), html: r => esc([r.v.city, r.v.state || r.v.country].filter(Boolean).join(', ')) || '<span class="muted">not known</span>', hide: true, nw: true },
    { label: `Startups shared with ${start.name}`, val: r => r.n, num: true, html: r => `<span class="share"><i style="width:${Math.max(3, 140 * r.n / max)}px"></i><button class="linkbtn" ${open(() => openLedger('companies', r.cs, `Backed by both ${start.name} and ${r.v.name}`))} aria-label="${r.n} startups shared with ${esc(r.v.name)}. Open them">${num(r.n)}</button></span>` },
    { label: 'Their tracked startups', val: r => r.total, num: true, hide: true },
    { label: 'Share of theirs', val: r => r.n / r.total, html: r => pct(r.n / r.total), csv: r => +(r.n / r.total).toFixed(3), num: true, hide: true }] });
  const crowd = shared.map(c => ({ c, n: byCo.get(c).length - 1 })).sort((a, b) => b.n - a.n || b.c.equity - a.c.equity).slice(0, 12);
  panel(page.querySelector('[data-c]'), { title: `${start.name}’s startups with the most other investors`, cap: 'Other investors with a sourced link to each startup.', head: ['Startup', 'Other investors'], rows: crowd.map(x => [x.c.name, x.n]),
    draw: f => { const o = opener(f); f.innerHTML = bars(o, crowd.map(x => ({ l: x.c.name, html: `<a class="name" href="${href('startup/' + x.c.id)}">${esc(x.c.name)}</a>`, v: x.n, t: num(x.n), open: () => openLedger('investors', byCo.get(x.c).map(l => l.inv).filter(v => v !== start), `Other investors in ${x.c.name}`) }))); } });
}
export const update = (main, id) => { const y = main.scrollTop; main.innerHTML = ''; render(main, id); main.scrollTop = y; };
