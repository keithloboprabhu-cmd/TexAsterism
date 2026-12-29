// Records drawer, table and chart-panel components shared by every view.
import { D, F, badge, coLink, day, download, esc, href, invLink, metroName, num, safeUrl, stageName, usd, indName, typeLabel } from './core.js';

const $ = s => document.querySelector(s);
let lastFocus = null;

// ---- ledger: "every number opens its records" -----------------------------------------------------
const KINDS = {
  companies: {
    sort: (a, b) => b.equity - a.equity || b.grants - a.grants || a.name.localeCompare(b.name),
    row: c => `<div class="rec"><div class="t"><b>${coLink(c)}</b> ${badge(c)}<span class="amt">${c.equity ? usd(c.equity) : ''}</span></div>
      <div class="m">${esc(c.city || '')}${c.city ? ' · ' : ''}${c.inds.map(indName).map(esc).join(', ')}</div></div>`,
    cols: ['name', 'city', 'metro', 'industries', 'label', 'status', 'founded', 'first_seen', 'equity_raised_usd', 'grants_usd', 'website'],
    csv: c => [c.name, c.city, metroName(c.metroKey), c.inds.map(indName).join('; '), c.labelName, c.statusName, c.founded, c.first_seen, c.equity, c.grants, c.domain],
  },
  rounds: {
    sort: (a, b) => (b.date || '').localeCompare(a.date || ''),
    row: r => `<div class="rec"><div class="t"><b>${coLink(r.co)}</b><span class="amt">${usd(r.amount)}</span></div>
      <div class="m">${day(r.date)} · ${r.stage === 'unstated' ? (r.formd && !r.announced ? 'Form D filing' : 'stage not stated') : esc(stageName(r.stage))}${r.kind !== 'equity' ? ' · ' + ({ undisclosed: 'equity or debt not stated', mixed: 'equity and debt together' }[r.kind] || esc(r.kind)) : ''}
      ${r.investors.length ? ' · ' + r.investors.slice(0, 4).map(i => esc(D.investors[i].name)).join(', ') + (r.investors.length > 4 ? ` and ${r.investors.length - 4} more` : '') : ' · investors not named'}
      ${r.url ? ` · <a href="${safeUrl(r.url)}" target="_blank" rel="noopener">source</a>` : ''}</div></div>`,
    cols: ['company', 'date', 'amount_usd', 'kind', 'stage', 'investors', 'in_form_d', 'announced', 'source_url'],
    csv: r => [r.co.name, r.date, r.amount, r.kind, r.stage, r.investors.map(i => D.investors[i].name).join('; '), r.formd, r.announced, r.url],
  },
  grants: {
    sort: (a, b) => (b.date || '').localeCompare(a.date || ''),
    row: g => `<div class="rec"><div class="t"><b>${coLink(g.co)}</b><span class="amt">${usd(g.amount)}</span></div><div class="m">${day(g.date)} · ${esc(g.agencyName)} · ${esc(g.sub.replace('state:', '').replace(/-/g, ' '))}</div></div>`,
    cols: ['company', 'date', 'amount_usd', 'agency', 'type'], csv: g => [g.co.name, g.date, g.amount, g.agencyName, g.sub],
  },
  links: {
    sort: (a, b) => a.inv.name.localeCompare(b.inv.name) || a.co.name.localeCompare(b.co.name),
    row: l => `<div class="rec"><div class="t"><b>${invLink(l.inv)}</b></div><div class="m">${{ portfolio: 'lists in its portfolio', cohort: 'had in its program', round_participant: 'joined a round of', round_lead: 'led a round of' }[l.relName]} ${coLink(l.co)}${l.year ? ' · ' + l.year : ''}</div></div>`,
    cols: ['investor', 'relation', 'company', 'year'], csv: l => [l.inv.name, l.relName, l.co.name, l.year],
  },
  investors: {
    sort: (a, b) => b.n_tx - a.n_tx || a.name.localeCompare(b.name),
    row: v => `<div class="rec"><div class="t"><b>${invLink(v)}</b><span class="amt">${num(v.n_tx)}</span></div><div class="m">${esc([v.city, v.state || v.country].filter(Boolean).join(', ') || 'HQ not known')} · ${esc(typeLabel[v.typeName])}</div></div>`,
    cols: ['name', 'type', 'city', 'state', 'country', 'region', 'tracked_texas_startups', 'website'], csv: v => [v.name, v.typeName, v.city, v.state, v.country, v.region, v.n_tx, v.website],
  },
  exits: {
    sort: (a, b) => (b.date || '').localeCompare(a.date || ''),
    row: x => `<div class="rec"><div class="t"><b>${coLink(x.co)}</b><span class="amt">${x.amount ? usd(x.amount) : ''}</span></div><div class="m">${day(x.date)} · ${esc(x.label)}${x.url ? ` · <a href="${safeUrl(x.url)}" target="_blank" rel="noopener">source</a>` : ''}</div></div>`,
    cols: ['company', 'type', 'date', 'price_usd', 'detail', 'source_url'], csv: x => [x.co.name, x.type, x.date, x.amount, x.label, x.url],
  },
  funds: {
    sort: (a, b) => (b.date || '').localeCompare(a.date || ''),
    row: f => `<div class="rec"><div class="t"><b>${esc(f.name)}</b><span class="amt">${usd(f.amount)}</span></div><div class="m">${day(f.date)} · ${esc(f.city || '')} · <a href="${safeUrl(f.url)}" target="_blank" rel="noopener">Form D</a></div></div>`,
    cols: ['fund', 'date', 'raised_usd', 'target_usd', 'city', 'source_url'], csv: f => [f.name, f.date, f.amount, f.target, f.city, f.url],
  },
};
export function openLedger(kind, rows, title, sub = '') {
  const K = KINDS[kind], L = $('#ledger'); rows = [...rows].sort(K.sort); let shown = 80;
  if (!L.contains(document.activeElement)) lastFocus = document.activeElement;
  L.innerHTML = `<div class="ledger-head"><div><h2 id="ledger-h" tabindex="-1">${esc(title)}</h2><div class="sub">${esc(sub)}</div></div><button class="btn small x" data-x aria-label="Close records">Close</button></div>
    <div class="ledger-tools"><span>${num(rows.length)} ${rows.length === 1 ? 'record' : 'records'}</span><button class="linkbtn" data-csv style="margin-left:auto">Download CSV</button></div><div class="ledger-body"></div>`;
  const body = L.querySelector('.ledger-body');
  const paint = () => { body.innerHTML = rows.slice(0, shown).map(K.row).join('') + (rows.length > shown ? `<div class="empty"><button class="btn" data-more>Show ${Math.min(200, rows.length - shown)} more</button></div>` : '') || '<div class="empty">No records match.</div>'; };
  paint(); L.hidden = false; $('#scrim').hidden = false; L.querySelector('#ledger-h').focus({ preventScroll: true });
  L.onclick = e => {
    if (e.target.closest('[data-x]')) closeLedger();
    else if (e.target.closest('[data-csv]')) download(`asterism-${kind}.csv`, [K.cols, ...rows.map(K.csv)]);
    else if (e.target.closest('[data-more]')) { shown += 200; paint(); }
  };
  window.dispatchEvent(new Event('resize'));
}
export function closeLedger() { const L = $('#ledger'); if (L.hidden) return; L.hidden = true; $('#scrim').hidden = true; lastFocus?.isConnected && lastFocus.focus(); window.dispatchEvent(new Event('resize')); }

// ---- figures ---------------------------------------------------------------------------------------
// Bind any element with data-open="n" to a function that opens the ledger.
export function opener(el) {
  const fns = [];
  el.addEventListener('click', e => { const b = e.target.closest('[data-open]'); if (b && el.contains(b)) { e.preventDefault(); fns[+b.dataset.open]?.(); } });
  el.addEventListener('keydown', e => { if ((e.key === 'Enter' || e.key === ' ') && e.target.matches?.('[data-open]:not(button)')) { e.preventDefault(); fns[+e.target.dataset.open]?.(); } });
  return fn => `data-open="${fns.push(fn) - 1}"`;
}
export const kpis = (open, items) => `<div class="kpis">${items.map(k => `<button class="kpi" ${open(k.open)}><span class="n">${k.n}</span><span class="l">${esc(k.l)}</span><span class="s">${esc(k.s || '')}</span></button>`).join('')}</div>`;

export function bars(open, items, cls = '') {
  const max = Math.max(1, ...items.map(x => x.v));
  return `<div class="bars">${items.map(x => `<span class="lab">${x.html || esc(x.l)}</span><button class="bar ${cls}" style="width:${Math.max(.5, 100 * x.v / max)}%" ${x.open ? open(x.open) : ''} aria-label="${esc(x.l)}: ${esc(x.t)}. Open records"></button><span class="val">${esc(x.t)}</span>`).join('')}</div>`;
}
// A chart panel always carries its caption and a table twin.
export function panel(el, { title, cap = '', draw, head, rows, wide = false, id }) {
  const p = document.createElement('section'); p.className = 'panel' + (wide ? ' wide' : ''); if (id) p.id = 'chart-' + id;
  p.innerHTML = `<div class="panel-head"><div><h2>${esc(title)}</h2><div class="cap">${cap}</div></div><div class="panel-tools"><button class="linkbtn" data-t aria-pressed="false">Table</button><button class="linkbtn" data-c>CSV</button>${id ? '<button class="linkbtn" data-e>Embed</button>' : ''}</div></div><div class="fig"></div>`;
  el.append(p); const fig = p.querySelector('.fig'); let asTable = false;
  const paint = () => {
    fig.innerHTML = '';
    if (asTable) fig.innerHTML = `<div class="tbl-wrap" style="max-height:420px"><table class="tbl"><thead><tr>${head.map((h, i) => `<th class="${i ? 'num' : ''}">${esc(h)}</th>`).join('')}</tr></thead><tbody>${rows.map(r => `<tr>${r.map((v, i) => `<td class="${i ? 'num' : ''}">${esc(typeof v === 'number' ? (Math.abs(v) >= 1000 ? num(v) : +v.toFixed(2)) : v)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
    else draw(fig);
  };
  p.querySelector('[data-t]').onclick = e => { asTable = !asTable; e.target.textContent = asTable ? 'Chart' : 'Table'; e.target.setAttribute('aria-pressed', asTable); paint(); };
  p.querySelector('[data-c]').onclick = () => download(`asterism-${(id || title).toLowerCase().replace(/[^a-z0-9]+/g, '-')}.csv`, [head, ...rows]);
  const eb = p.querySelector('[data-e]'); if (eb) eb.onclick = () => {
    const base = location.href.split('#')[0], path = location.hash.replace(/^#\/?/, '').split('?')[0];
    const url = base + href(path, { embed: 1, chart: id });
    const box = document.createElement('div'); box.className = 'embed-box';
    box.innerHTML = `<label>Paste this where you want the chart<textarea readonly rows="3">${esc(`<iframe src="${url}" width="100%" height="460" style="border:0" title="${title} (Asterism)"></iframe>`)}</textarea></label>`;
    p.querySelector('.embed-box')?.remove() ?? fig.before(box); box.querySelector('textarea')?.select();
  };
  paint(); return p;
}
// ---- sortable, paged table ----------------------------------------------------------------------------
export function dataTable(el, { cols, rows, sort = 0, desc = true, page = 50, name }) {
  let s = sort, d = desc, n = 0;
  const wrap = document.createElement('div'); el.append(wrap);
  const val = (c, r) => c.sort ? c.sort(r) : c.val(r);
  const paint = () => {
    const c = cols[s];
    const sorted = [...rows].sort((a, b) => { const x = val(c, a), y = val(c, b); const r = x == null ? 1 : y == null ? -1 : typeof x === 'number' ? x - y : String(x).localeCompare(String(y)); return (x == null || y == null) ? r : d ? -r : r; });
    const pages = Math.max(1, Math.ceil(rows.length / page)); n = Math.min(n, pages - 1);
    wrap.innerHTML = `<div class="tbl-wrap"><table class="tbl"><thead><tr>${cols.map((k, i) => `<th class="${k.num ? 'num' : ''} ${k.hide ? 'hide-phone' : ''} ${k.xl ? 'only-xl' : ''}" ${i === s ? `aria-sort="${d ? 'descending' : 'ascending'}"` : ''}><button data-s="${i}">${esc(k.label)}</button></th>`).join('')}</tr></thead>
      <tbody>${sorted.slice(n * page, (n + 1) * page).map(r => `<tr>${cols.map(k => `<td class="${k.num ? 'num' : ''} ${k.hide ? 'hide-phone' : ''} ${k.nw ? 'nw' : ''} ${k.xl ? 'only-xl' : ''}">${k.html ? k.html(r) : esc(k.val(r) ?? '')}</td>`).join('')}</tr>`).join('') || `<tr><td colspan="${cols.length}"><div class="empty">Nothing matches these filters.</div></td></tr>`}</tbody></table></div>
      <div class="pager"><button class="linkbtn" data-csv>Download CSV</button><span style="flex:1"></span><button class="btn small" data-p="-1" ${n ? '' : 'disabled'}>Previous</button><span>${num(Math.min(rows.length, n * page + 1))} to ${num(Math.min(rows.length, (n + 1) * page))} of ${num(rows.length)}</span><button class="btn small" data-p="1" ${n < pages - 1 ? '' : 'disabled'}>Next</button></div>`;
  };
  wrap.onclick = e => {
    const h = e.target.closest('[data-s]'), p = e.target.closest('[data-p]');
    if (h) { const i = +h.dataset.s; if (i === s) d = !d; else { s = i; d = !!cols[i].num; } n = 0; paint(); wrap.querySelector(`[data-s="${i}"]`).focus(); }
    else if (p) { n += +p.dataset.p; paint(); wrap.scrollIntoView({ block: 'start' }); }
    else if (e.target.closest('[data-csv]')) download(`asterism-${name}.csv`, [cols.map(c => c.label), ...rows.map(r => cols.map(c => c.csv ? c.csv(r) : c.val(r)))]);
  };
  paint();
}
// A method note shows its lead and first sentence; the rest opens on demand. Coverage keeps its note open.
export function foldNotes(root) {
  root.querySelectorAll('.note-box:not(details)').forEach(p => {
    if (p.closest('.v-coverage')) return; const b = p.querySelector('b'), html = p.innerHTML; if (!b) return;
    const rest = html.slice(html.indexOf('</b>') + 4).trim(), cut = rest.search(/\.\s/); if (cut < 0) return;
    const d = document.createElement('details'); d.className = 'note-box';
    d.innerHTML = `<summary>${b.outerHTML} ${rest.slice(0, cut + 1)}</summary><p>${rest.slice(cut + 1).trim()}</p>`; p.replaceWith(d);
  });
}
export const head = (title, lede, tools = '') => `<div class="page-head"><div><h1>${title}</h1><p class="lede">${lede}</p></div><div class="tools">${tools}</div></div>`;
// Lucide icons (ISC licence), 24px grid.
export const icon = {
  insights: '<path d="M15 14c.2-1 .7-1.7 1.5-2.5 1-.9 1.5-2.2 1.5-3.5A6 6 0 0 0 6 8c0 1 .2 2.2 1.5 3.5.7.7 1.3 1.5 1.5 2.5" /><path d="M9 18h6" /><path d="M10 22h4" />',
  map: '<path d="M14.106 5.553a2 2 0 0 0 1.788 0l3.659-1.83A1 1 0 0 1 21 4.619v12.764a1 1 0 0 1-.553.894l-4.553 2.277a2 2 0 0 1-1.788 0l-4.212-2.106a2 2 0 0 0-1.788 0l-3.659 1.83A1 1 0 0 1 3 19.381V6.618a1 1 0 0 1 .553-.894l4.553-2.277a2 2 0 0 1 1.788 0z" /><path d="M15 5.764v15" /><path d="M9 3.236v15" />',
  sky: '<path d="m10.065 12.493-6.18 1.318a.934.934 0 0 1-1.108-.702l-.537-2.15a1.07 1.07 0 0 1 .691-1.265l13.504-4.44" /><path d="m13.56 11.747 4.332-.924" /><path d="m16 21-3.105-6.21" /><path d="M16.485 5.94a2 2 0 0 1 1.455-2.425l1.09-.272a1 1 0 0 1 1.212.727l1.515 6.06a1 1 0 0 1-.727 1.213l-1.09.272a2 2 0 0 1-2.425-1.455z" /><path d="m6.158 8.633 1.114 4.456" /><path d="m8 21 3.105-6.21" /><circle cx="12" cy="13" r="2" />',
  flow: '<path d="m18 14 4 4-4 4" /><path d="m18 2 4 4-4 4" /><path d="M2 18h1.973a4 4 0 0 0 3.3-1.7l5.454-8.6a4 4 0 0 1 3.3-1.7H22" /><path d="M2 6h1.972a4 4 0 0 1 3.6 2.2" /><path d="M22 18h-6.041a4 4 0 0 1-3.3-1.8l-.359-.45" />',
  investors: '<path d="M2.7 10.3a2.41 2.41 0 0 0 0 3.41l7.59 7.59a2.41 2.41 0 0 0 3.41 0l7.59-7.59a2.41 2.41 0 0 0 0-3.41L13.7 2.71a2.41 2.41 0 0 0-3.41 0Z" />',
  startups: '<path d="M11.017 2.814a1 1 0 0 1 1.966 0l1.051 5.558a2 2 0 0 0 1.594 1.594l5.558 1.051a1 1 0 0 1 0 1.966l-5.558 1.051a2 2 0 0 0-1.594 1.594l-1.051 5.558a1 1 0 0 1-1.966 0l-1.051-5.558a2 2 0 0 0-1.594-1.594l-5.558-1.051a1 1 0 0 1 0-1.966l5.558-1.051a2 2 0 0 0 1.594-1.594z" />',
  network: '<path d="m10.586 5.414-5.172 5.172" /><path d="m18.586 13.414-5.172 5.172" /><path d="M6 12h12" /><circle cx="12" cy="20" r="2" /><circle cx="12" cy="4" r="2" /><circle cx="20" cy="12" r="2" /><circle cx="4" cy="12" r="2" />',
  industries: '<path d="M8.3 10a.7.7 0 0 1-.626-1.079L11.4 3a.7.7 0 0 1 1.198-.043L16.3 8.9a.7.7 0 0 1-.572 1.1Z" /><rect x="3" y="14" width="7" height="7" rx="1" /><circle cx="17.5" cy="17.5" r="3.5" />',
  metros: '<path d="M10 12h4" /><path d="M10 8h4" /><path d="M14 21v-3a2 2 0 0 0-4 0v3" /><path d="M6 10H4a2 2 0 0 0-2 2v7a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-2" /><path d="M6 21V5a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v16" />',
  momentum: '<path d="M16 7h6v6" /><path d="m22 7-8.5 8.5-5-5L2 17" />',
  pulse: '<path d="M22 12h-2.48a2 2 0 0 0-1.93 1.46l-2.35 8.36a.25.25 0 0 1-.48 0L9.24 2.18a.25.25 0 0 0-.48 0l-2.35 8.36A2 2 0 0 1 4.49 12H2" />',
  stories: '<path d="M12 5v16" /><path d="M20.001 19A2 2 0 0 0 22 17V5a2 2 0 0 0-1.999-2L16 3.002A5 5 0 0 0 12 5a5 5 0 0 0-4-2H4a2 2 0 0 0-2 2v12a2 2 0 0 0 1.999 2H8a5 5 0 0 1 4 2 5 5 0 0 1 4-2z" />',
  coverage: '<path d="M19.07 4.93A10 10 0 0 0 6.99 3.34" /><path d="M4 6h.01" /><path d="M2.29 9.62a10 10 0 1 0 19.02-1.27" /><path d="M16.24 7.76a6 6 0 1 0-8.01 8.91" /><path d="M12 18h.01" /><path d="M17.99 11.66a6 6 0 0 1-2.22 5.01" /><circle cx="12" cy="12" r="2" /><path d="m13.41 10.59 5.66-5.66" />',
  about: '<circle cx="12" cy="12" r="10" /><path d="M12 16v-4" /><path d="M12 8h.01" />',
  more: '<circle cx="12" cy="12" r="1" /><circle cx="19" cy="12" r="1" /><circle cx="5" cy="12" r="1" />',
};
