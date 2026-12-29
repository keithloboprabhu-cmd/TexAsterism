// Searchable lists of startups and investors.
import { D, F, badge, coLink, day, esc, href, indName, invLink, metroName, num, sel, statusLabel, sum, typeLabel, usd, HASH } from '../core.js';
import { dataTable, head, kpis, openLedger, opener } from '../ui.js';

export function render(main) {
  const inv = HASH().path.startsWith('investors'), s = sel(), page = document.createElement('div'); page.className = 'page'; main.append(page);
  const open = opener(page);
  if (!inv) {
    const eq = sum(s.equity, r => r.amount), withEq = new Set(s.equity.map(r => r.co)).size;
    page.innerHTML = head('Startups', 'Tracked companies with a Texas headquarters and at least one venture or innovation signal in a public source.', '<input id="find" type="search" class="find" placeholder="Filter this list" aria-label="Filter this list">')
      + kpis(open, [{ n: num(s.companies.length), l: 'tracked startups', s: `${num(s.companies.filter(c => c.label === 0).length)} verified`, open: () => openLedger('companies', s.companies, 'Tracked startups') },
        { n: usd(eq), l: 'equity raised since ' + F.y0, s: `${num(withEq)} companies with a known amount`, open: () => openLedger('rounds', s.equity, 'Equity rounds') },
        { n: usd(sum(s.grants, g => g.amount)), l: 'federal and state awards', s: `${num(s.grants.length)} awards, never added to equity`, open: () => openLedger('grants', s.grants, 'Awards') },
        { n: num(s.exits.length), l: 'sourced exits', s: 'acquired, listed, closed or left', open: () => openLedger('exits', s.exits, 'Exits') }]) + '<div data-t></div>';
    const cols = [
      { label: 'Company', val: c => c.name, html: c => `${coLink(c)} ${c.label ? badge(c) : ''}<div class="d meta">${esc([c.city, indName(c.inds[0])].filter(Boolean).join(' · '))}</div>`, nw: true },
      { label: 'What it does', val: c => c.desc || null, html: c => `<div class="d about" title="${esc(c.desc || '')}">${esc(c.desc || '')}</div>`, hide: true },
      { label: 'Where', val: c => c.city, html: c => { const m = metroName(c.metroKey); return `<span title="${esc(m)}">${esc(c.city || m)}</span>`; }, hide: true, nw: true },
      { label: 'Industry', val: c => c.inds.map(indName).join(', '), html: c => c.inds.length ? `<span title="${esc(c.inds.map(indName).join(', '))}">${esc(indName(c.inds[0]))}${c.inds.length > 1 ? ` <span class="muted">+${c.inds.length - 1}</span>` : ''}</span>` : '', hide: true, nw: true }, { label: 'Equity raised', val: c => c.equity, html: c => c.equity ? usd(c.equity) : '<span class="muted">none found</span>', num: true },
      { label: 'Awards', val: c => c.grants, html: c => c.grants ? usd(c.grants) : '', num: true, hide: true, xl: true }, { label: 'First seen', val: c => c.first_seen, num: true, hide: true, xl: true },
      { label: 'Investors', val: c => c.investors.length, html: c => c.investors.length || '', num: true, hide: true }, { label: 'Status', val: c => statusLabel[c.statusName], hide: true, nw: true }];
    wire(page, s.companies, cols, 4, 'startups', c => `${c.name} ${c.desc} ${c.city} ${c.domain}`);
  } else {
    const on = new Set(s.links.map(l => l.inv)), rows = D.investors.filter(v => (v.profiled || v.tx) && !Object.keys(sel.f || {}).length ? true : on.has(v)).filter(v => on.has(v) || v.tx);
    const n = new Map(), rd = new Map(), tot = new Map(), lastY = new Map();
    const seenR = new Set(); s.links.forEach(l => { if (!n.has(l.inv)) n.set(l.inv, new Set()); n.get(l.inv).add(l.co); if (l.roundRow) { const k = l.i + '|' + l.round; const kk = l.inv.id + l.round; if (!seenR.has(kk)) { seenR.add(kk); rd.set(l.inv, (rd.get(l.inv) || 0) + 1); tot.set(l.inv, (tot.get(l.inv) || 0) + (l.roundRow.amount || 0)); } } if (l.year && l.year <= D.maxYear) lastY.set(l.inv, Math.max(lastY.get(l.inv) || 0, l.year)); });
    const tx = rows.filter(v => v.tx), out = rows.filter(v => !v.tx && v.region !== 'Unknown'), unk = rows.filter(v => v.region === 'Unknown');
    page.innerHTML = head('Investors', 'Firms, angel groups, accelerators and funds with a sourced link to a tracked Texas startup, plus Texas-based investors.', '<input id="find" type="search" class="find" placeholder="Filter this list" aria-label="Filter this list">')
      + '<nav class="ways" aria-label="More about investors"><a href="#/match">Find investors for a raise</a><a href="#/path">Trace a path between two</a><a href="#/funds">Funds that filed to raise</a><a href="#/programs">Program outcomes</a><a href="#/watch">Watchlist</a></nav>'
      + kpis(open, [{ n: num(tx.length), l: 'based in Texas', open: () => openLedger('investors', tx, 'Texas-based investors') }, { n: num(out.length), l: 'based elsewhere', s: 'with a tracked Texas deal', open: () => openLedger('investors', out, 'Out-of-state investors with Texas deals') },
        { n: num(unk.length), l: 'headquarters not known', s: 'named in news only', open: () => openLedger('investors', unk, 'Investors whose headquarters we could not source') }, { n: num(s.links.length), l: 'investor to startup links', open: () => openLedger('links', s.links, 'Investor to startup links') }])
      + '<p class="note-box"><b>How to read the ranking.</b> “Startups” counts tracked Texas companies linked to the investor by its own portfolio page or by news of a round. Firms whose portfolio pages we read look bigger than firms we know only from news. “Size of rounds joined” is the full size of those rounds. It is not what the investor put in, which is almost never public.</p><div data-t></div>';
    const cols = [
      { label: 'Investor', val: v => v.name, html: v => `${invLink(v)}<div class="d meta">${esc([typeLabel[v.typeName], v.city].filter(Boolean).join(' · '))}</div>`, nw: true },
      { label: 'About', val: v => v.desc || null, html: v => `<div class="d about" title="${esc(v.desc || '')}">${esc(v.desc || '')}</div>`, hide: true }, { label: 'Type', val: v => typeLabel[v.typeName], hide: true },
      { label: 'Based in', val: v => [v.city, v.state || v.country].filter(Boolean).join(', '), html: v => esc([v.city, v.state || v.country].filter(Boolean).join(', ')) || '<span class="muted">not known</span>', hide: true },
      { label: 'Startups', val: v => n.get(v)?.size || 0, num: true }, { label: 'Rounds joined', val: v => rd.get(v) || 0, num: true, hide: true, xl: true },
      { label: 'Size of rounds joined', val: v => tot.get(v) || 0, html: v => tot.get(v) ? usd(tot.get(v)) : '', num: true, hide: true }, { label: 'Latest dated deal', val: v => lastY.get(v) || null, num: true, hide: true }];
    wire(page, rows, cols, 4, 'investors', v => `${v.name} ${v.desc} ${v.city} ${v.sectors.join(' ')} ${v.stages.join(' ')}`);
  }
}
function wire(page, rows, cols, sort, name, text) {
  const t = page.querySelector('[data-t]'), f = page.querySelector('#find'); let h;
  const draw = () => { const q = f.value.trim().toLowerCase(); t.innerHTML = ''; dataTable(t, { cols, rows: q ? rows.filter(r => text(r).toLowerCase().includes(q)) : rows, sort, name }); };
  f.oninput = () => { clearTimeout(h); h = setTimeout(draw, 140); }; draw();
}
