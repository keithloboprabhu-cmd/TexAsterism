// Co-investors. Nobody picked: the pairs named in the most rounds together. One picked: who has a link to the same startups.
import { D, esc, group, href, invLink, num, pct, sel, typeLabel, uniq } from '../core.js';
import { bars, dataTable, head, kpis, openLedger, opener, panel } from '../ui.js';
import { miniSky } from '../minisky.js';
const SERIES = ['--bonnet', '--sage', '--violet'];

export function render(main, id) {
  const s = sel(), page = document.createElement('div'); page.className = 'page'; main.append(page); const open = opener(page);
  const links = uniq(s.links), byInv = group(links, l => l.inv), byCo = group(links, l => l.co), cosOf = v => new Set((byInv.get(v) || []).map(l => l.co));
  // investors, by how many of their startups have another backer
  const ranked = [...byInv.keys()].map(v => [v, [...cosOf(v)].filter(c => byCo.get(c).length > 1).length]).filter(x => x[1]).sort((a, b) => b[1] - a[1] || a[0].name.localeCompare(b[0].name));
  const start = D.invById.get(id), pick = `<form data-pick><input class="find" list="pick-list" name="v" value="${start ? esc(start.name) : ''}" placeholder="Name an investor" aria-label="Investor" autocomplete="off" spellcheck="false"><datalist id="pick-list">${ranked.map(([v]) => `<option value="${esc(v.name)}"></option>`).join('')}</datalist></form>`;
  const byName = new Map(ranked.map(([v]) => [v.name.toLowerCase(), v])), go = e => { e?.preventDefault(); const f = page.querySelector('[data-pick] input'), v = byName.get(f.value.trim().toLowerCase()); if (v) { if (v !== start) location.hash = href('network/' + v.id); } else if (!f.value.trim() && start) location.hash = href('network'); };
  const ready = () => { const f = page.querySelector('[data-pick]'); f.onsubmit = go; f.onchange = go; f.firstElementChild.onfocus = e => e.target.select(); };
  if (!start) {
    const pairs = new Map(); s.rounds.forEach(r => { const vs = [...new Set(r.investors)].map(i => D.investors[i]).sort((a, b) => a.name.localeCompare(b.name)); vs.forEach((a, i) => vs.slice(i + 1).forEach(b => { const k = a.id + '|' + b.id; (pairs.get(k) || pairs.set(k, { a, b, rs: [] }).get(k)).rs.push(r); })); });
    const rows = [...pairs.values()].filter(x => x.rs.length > 1).map(x => ({ ...x, n: x.rs.length, cos: new Set(x.rs.map(r => r.co)).size, last: x.rs.map(r => r.date || '').sort().at(-1) }));
    page.innerHTML = head('Co-investors', '', pick) + '<p class="lede">Pairs named in the most rounds together.</p><div data-t style="margin-top:20px"></div>'; ready();
    if (!rows.length) { page.querySelector('[data-t]').innerHTML = '<div class="empty">No two investors are named in more than one round together in these filters.</div>'; return; }
    const max = Math.max(...rows.map(x => x.n)); dataTable(page.querySelector('[data-t]'), { name: 'co-investor-pairs', page: 25, sort: 1, rows: rows.sort((x, y) => y.cos - x.cos || y.last.localeCompare(x.last)), cols: [
      { label: 'Investors', val: x => `${x.a.name} and ${x.b.name}`, html: x => `${invLink(x.a)} and ${invLink(x.b)}` },
      { label: 'Rounds together', val: x => x.n, num: true, html: x => `<span class="share"><i style="width:${Math.max(3, 140 * x.n / max)}px"></i><button class="linkbtn" ${open(() => openLedger('rounds', x.rs, `${x.a.name} and ${x.b.name}`))} aria-label="${x.n} rounds naming ${esc(x.a.name)} and ${esc(x.b.name)}. Open them">${num(x.n)}</button></span>` },
      { label: 'Startups', val: x => x.cos, num: true, hide: true }] });
    return;
  }
  const mine = cosOf(start), co = new Map();
  mine.forEach(c => byCo.get(c).forEach(l => { if (l.inv !== start) (co.get(l.inv) || co.set(l.inv, []).get(l.inv)).push(c); }));
  const rows = [...co].map(([v, cs]) => ({ v, cs, n: cs.length, total: cosOf(v).size })), shared = [...mine].filter(c => byCo.get(c).length > 1), max = Math.max(1, ...rows.map(r => r.n));
  const top = [...rows].sort((a, b) => b.n - a.n).slice(0, 2).map(r => r.v.id);
  page.innerHTML = head('Co-investors', '', pick)
    + `<p class="lede">Linked to the same startups as ${esc(start.name)}, not always in the same round. <a href="${href('network')}">See top pairs</a></p>
    <figure class="minisky boxed" style="margin-top:20px"><div data-sky></div><figcaption><span class="keys">${[start, ...top.map(i => D.invById.get(i))].map((v, k) => `<span><i style="background:var(${SERIES[k]})"></i>${esc(v.name)}</span>`).join('')}</span><a href="${href('sky', { pin: [start.id, ...top].join(',') })}">Open in the night sky</a></figcaption></figure><div data-t></div><div class="stack" data-c style="margin-top:32px"></div>`;
  miniSky(page.querySelector('[data-sky]'), { investors: [start, ...top.map(i => D.invById.get(i))], h: 240 });
  ready();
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
