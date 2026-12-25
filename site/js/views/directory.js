// Startup directory and profiles, investor list and profiles.
import { el, num, money, downloadCSV } from '../util.js';
import { D, filtered } from '../data.js';

const PAGE = 50;

async function shardOf(key, n) {
  const hash = await crypto.subtle.digest('SHA-1', new TextEncoder().encode(key));
  return (new Uint8Array(hash)[0] % n).toString(16).padStart(2, '0');
}

async function detail(kind, id, n) {
  const res = await fetch(`data/${kind}/${await shardOf(id, n)}.json`);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  const rec = (await res.json())[id];
  if (!rec) throw new Error('not found');
  return rec;
}

const ext = (url, text) => (url && /^https?:\/\//.test(url) ? el('a', { href: url, target: '_blank', rel: 'noopener' }, text) : text);
const badge = (label) => el('span', { class: `badge ${label}` }, label.toLowerCase());
const industries = (c) => c.inds.map((i) => D.industries[i].label).join(', ');

function table(root, { columns, rows, sort, caption, filename }) {
  let key = sort; let dir = -1; let page = 0; let data = rows;
  const holder = el('div', {});
  const paint = () => {
    const col = columns.find((c) => c.key === key);
    const sorted = [...data].sort((a, b) => {
      const x = col.value(a); const y = col.value(b);
      const cmp = typeof x === 'number' && typeof y === 'number' ? x - y : String(x ?? '').localeCompare(String(y ?? ''));
      return cmp * dir || String(columns[0].value(a)).localeCompare(String(columns[0].value(b)));
    });
    const pages = Math.max(1, Math.ceil(sorted.length / PAGE));
    page = Math.min(page, pages - 1);
    holder.replaceChildren(
      el('div', { class: 'tbl-wrap' }, el('table', { class: 'tbl' },
        el('caption', { class: 'sr' }, caption),
        el('thead', {}, el('tr', {}, columns.map((c) => el('th', { class: `${c.num ? 'num' : ''} ${c.phone === false ? 'hide-phone' : ''}`, 'aria-sort': c.key === key ? (dir > 0 ? 'ascending' : 'descending') : null },
          el('button', { onclick: () => { dir = key === c.key ? -dir : (c.num ? -1 : 1); key = c.key; page = 0; paint(); } }, c.label))))),
        el('tbody', {}, sorted.slice(page * PAGE, (page + 1) * PAGE).map((r) => el('tr', {}, columns.map((c) => el('td', { class: `${c.num ? 'num' : ''} ${c.phone === false ? 'hide-phone' : ''}` }, c.cell ? c.cell(r) : c.value(r)))))))),
      !sorted.length ? el('div', { class: 'empty' }, 'No tracked records match. Clear a filter or change the search.') : null,
      el('div', { class: 'pager' }, `${num(sorted.length)} records, page ${page + 1} of ${num(pages)}`,
        el('button', { class: 'btn small', disabled: page === 0, onclick: () => { page -= 1; paint(); } }, 'Previous'),
        el('button', { class: 'btn small', disabled: page >= pages - 1, onclick: () => { page += 1; paint(); } }, 'Next'),
        el('button', { class: 'btn small', onclick: () => downloadCSV(filename, columns.map((c) => c.label), sorted.map((r) => columns.map((c) => c.value(r)))) }, 'Download CSV')),
    );
  };
  root.append(holder);
  paint();
  return (next) => { data = next; page = 0; paint(); };
}

function startupList(root) {
  const count = el('p', { class: 'lede' });
  const search = el('input', { type: 'search', class: 'btn', placeholder: 'Filter by name, city or description', 'aria-label': 'Filter startups by name, city or description', style: 'min-width:260px' });
  const page = el('div', { class: 'page' }, el('div', { class: 'page-head' }, el('div', {}, el('h1', {}, 'Startups'), count), el('div', { class: 'tools' }, search)));
  root.append(page);
  let filters; let setRows;
  const rows = () => {
    const q = search.value.trim().toLowerCase();
    const list = filtered(filters);
    return q ? list.filter((c) => `${c.name} ${c.city} ${c.desc || ''}`.toLowerCase().includes(q)) : list;
  };
  const refresh = () => {
    const list = rows();
    count.textContent = `${num(list.length)} tracked. Raised is what tracked SEC filings and announcements show as equity; many raises are never disclosed.`;
    if (setRows) setRows(list);
    else {
      setRows = table(page, {
        rows: list, sort: 'raised', caption: 'Tracked Texas startups', filename: 'wildcatter-startups.csv',
        columns: [
          { key: 'name', label: 'Company', value: (c) => c.name, cell: (c) => [el('a', { class: 'name', href: `#/startups/${c.id}` }, c.name), c.desc ? el('div', { class: 'd' }, c.desc) : null] },
          { key: 'city', label: 'City', value: (c) => c.city || '' },
          { key: 'ind', label: 'Industry', value: industries, phone: false },
          { key: 'raised', label: 'Equity raised', num: true, value: (c) => c.equity, cell: (c) => (c.equity ? money(c.equity) : el('span', { class: 'muted' }, 'none seen')) },
          { key: 'grants', label: 'Grants', num: true, phone: false, value: (c) => c.grants, cell: (c) => (c.grants ? money(c.grants) : '') },
          { key: 'inv', label: 'Investors', num: true, phone: false, value: (c) => c.investors.length },
          { key: 'label', label: 'Confidence', phone: false, value: (c) => D.meta.vocab.labels[c.label], cell: (c) => badge(D.meta.vocab.labels[c.label]) },
        ],
      });
    }
  };
  search.addEventListener('input', refresh);
  return { update(f) { filters = f; refresh(); } };
}

function timeline(r) {
  const items = [];
  for (const x of r.rounds) {
    items.push({ date: x.date, mk: 'equity', amt: x.amount,
      title: x.basis === 'announced' ? `${x.stage ? x.stage.replace(/-/g, ' ').replace(/^./, (ch) => ch.toUpperCase()) : 'Round'} announced` : `${x.kind === 'debt' ? 'Debt' : x.kind === 'equity' ? 'Equity' : 'Securities'} raise filed with the SEC`,
      sub: [x.investors.length ? `Named investors: ${x.investors.map((i) => i[1]).join(', ')}` : 'Investors not disclosed'],
      links: x.sources.map((s) => ext(s.source_url, s.name)) });
  }
  for (const g of r.grants) items.push({ date: g.date, mk: 'grant', amt: g.amount, title: g.label, sub: [g.title], links: [ext(g.url, g.source)] });
  for (const p of r.programs) items.push({ date: p.year ? `${p.year}` : null, mk: 'program', title: p.label, sub: [], links: [ext(p.url, 'Program page')] });
  for (const x of r.exits) items.push({ date: x.date, mk: 'exit', amt: x.amount, title: x.label, sub: [], links: [ext(x.url, 'Source')] });
  items.sort((a, b) => String(b.date || '').localeCompare(String(a.date || '')));
  return el('ul', { class: 'tl' }, items.map((i) => el('li', {},
    el('span', { class: 'when' }, i.date || 'Undated'), el('span', { class: `mk ${i.mk}`, 'aria-hidden': 'true' }),
    el('span', { class: 'what' }, el('b', {}, i.title), i.sub.filter(Boolean).map((s) => el('div', { class: 'sub' }, s)),
      el('div', { class: 'sub' }, i.links.flatMap((l, n) => (n ? [', ', l] : [l])))),
    el('span', { class: 'amt' }, i.amt ? money(i.amt) : ''))));
}

const section = (title, count, body) => el('section', {}, el('h2', {}, title, count != null ? el('span', { class: 'c' }, num(count)) : null), body);

function startupProfile(root, id) {
  const page = el('div', { class: 'page' }, el('div', { class: 'empty' }, 'Loading records'));
  root.append(page);
  const c = D.companies.find((x) => x.id === id);
  detail('company', id, 16).then((r) => {
    const similar = D.companies.filter((x) => x.id !== id && c && x.inds[0] === c.inds[0] && x.label !== 2)
      .map((x) => ({ x, s: (x.metro === c.metro ? 2 : 0) + x.inds.filter((i) => c.inds.includes(i)).length + x.investors.filter((i) => c.investors.includes(i)).length * 2 }))
      .sort((a, b) => b.s - a.s || b.x.equity + b.x.grants - a.x.equity - a.x.grants).slice(0, 6);
    const investors = [...new Map(r.investors.map((v) => [v.name, v])).values()];
    const events = r.rounds.length + r.grants.length + r.programs.length + r.exits.length;
    const where = [r.current.city, r.current.state].filter(Boolean).join(', ');
    page.replaceChildren(
      el('div', { class: 'crumbs' }, el('a', { href: '#/startups' }, 'Startups'), ` / ${r.name}`),
      el('div', { class: 'profile' },
        el('div', {},
          el('h1', {}, r.name),
          el('div', { class: 'where' }, where ? `${where}. ` : 'Location not stated. ', c ? [industries(c), ' ', badge(D.meta.vocab.labels[c.label])] : null),
          r.description ? el('p', { class: 'desc' }, r.description) : el('p', { class: 'desc muted' }, 'No public description found yet.'),
          r.description ? el('div', { class: 'src' }, 'Description from ', ext(r.description_source, 'this source')) : null,
          section('Timeline', events, events ? timeline(r) : el('p', { class: 'muted' }, 'No dated events found.')),
          section('Investors', investors.length, investors.length ? el('div', { class: 'kv-list' }, investors.map((v) => el('a', { href: v.id ? `#/investors/${v.id}` : v.url }, el('b', {}, v.name), el('span', {}, v.relation.replace('_', ' '))))) : el('p', { class: 'muted' }, 'No tracked investor lists this company. Form D filings do not name investors.'))),
        el('div', {},
          el('div', { class: 'side-card' }, el('h3', {}, 'Why it is listed'), el('ul', {}, r.reasons.map((x) => el('li', {}, x)))),
          el('div', { class: 'side-card' }, el('h3', {}, 'Sources'), el('ul', {}, r.evidence.map((e) => el('li', {}, ext(e.url, e.source), ` as “${e.seen_as}”, fetched ${e.retrieved_at}`)))),
          similar.length ? el('div', { class: 'side-card' }, el('h3', {}, 'Similar companies'), el('div', { class: 'kv-list' }, similar.map(({ x }) => el('a', { href: `#/startups/${x.id}` }, el('b', {}, x.name), el('span', {}, x.city || ''))))) : null,
          el('div', { class: 'side-card' }, el('h3', {}, 'Something wrong?'), el('p', { class: 'muted' }, 'Corrections are tracked as GitHub issues in the project repository.')))));
  }).catch((e) => page.replaceChildren(el('div', { class: 'empty' }, `No record for this company (${e.message}). `, el('a', { href: '#/startups' }, 'Back to the directory'))));
  return { update() {} };
}

export function startupsView(root, id) {
  return id ? startupProfile(root, id) : startupList(root);
}

const TYPE_NAMES = { vc: 'Venture capital', cvc: 'Corporate venture', angel_group: 'Angel group', family_office: 'Family office', accelerator: 'Accelerator', university_fund: 'University fund', state_fund: 'State fund', growth_pe: 'Growth equity', unknown: 'Not classified' };
const typeName = (v) => TYPE_NAMES[D.meta.vocab.investor_types[v.type]] || 'Not classified';

function investorList(root) {
  const count = el('p', { class: 'lede' });
  const where = el('select', { class: 'btn', 'aria-label': 'Investor location' },
    el('option', { value: 'all' }, 'Texas and elsewhere'), el('option', { value: 'tx' }, 'Based in Texas'), el('option', { value: 'out' }, 'Based outside Texas'));
  const search = el('input', { type: 'search', class: 'btn', placeholder: 'Filter by name or city', 'aria-label': 'Filter investors by name or city' });
  const kind = el('select', { class: 'btn', 'aria-label': 'Investor type' },
    el('option', { value: 'venture' }, 'Venture investors'), el('option', { value: 'growth_pe' }, 'Private and growth equity'), el('option', { value: 'every' }, 'Every type'));
  const page = el('div', { class: 'page' }, el('div', { class: 'page-head' }, el('div', {}, el('h1', {}, 'Investors'), count), el('div', { class: 'tools' }, kind, where, search)));
  root.append(page);
  let filters; let setRows;
  const refresh = () => {
    const ids = new Set(filtered(filters).map((c) => c.i));
    const n = new Map();
    for (const l of D.links) if (ids.has(l.c)) { if (!n.has(l.i)) n.set(l.i, new Set()); n.get(l.i).add(l.c); }
    const narrowed = filters.metro.length || filters.ind.length;
    const q = search.value.trim().toLowerCase();
    const list = D.investors.map((v) => ({ ...v, k: n.get(v.i)?.size || 0 }))
      .filter((v) => (kind.value === 'every' || (kind.value === 'growth_pe') === (D.meta.vocab.investor_types[v.type] === 'growth_pe')) && (!narrowed || v.k) && (where.value === 'all' || (where.value === 'tx') === Boolean(v.tx)) && (!q || `${v.name} ${v.city || ''}`.toLowerCase().includes(q)));
    count.textContent = `${num(list.length)} tracked. Ranked by tracked Texas startups linked to the firm, which reflects which portfolios could be read, not how much anyone invested.`;
    if (setRows) setRows(list);
    else {
      setRows = table(page, {
        rows: list, sort: 'k', caption: 'Tracked investors ranked by linked Texas startups', filename: 'wildcatter-investors.csv',
        columns: [
          { key: 'name', label: 'Investor', value: (v) => v.name, cell: (v) => [el('a', { class: 'name', href: `#/investors/${v.id}` }, v.name), v.desc ? el('div', { class: 'd' }, v.desc) : null] },
          { key: 'type', label: 'Type', value: typeName, phone: false },
          { key: 'hq', label: 'Headquarters', value: (v) => [v.city, v.state].filter(Boolean).join(', ') },
          { key: 'k', label: 'Texas startups', num: true, value: (v) => v.k },
          { key: 'listed', label: 'Companies listed', num: true, phone: false, value: (v) => v.n_listed },
          { key: 'funds', label: 'Venture funds', num: true, phone: false, value: (v) => v.vc_funds || 0, cell: (v) => v.vc_funds || '' },
        ],
      });
    }
  };
  search.addEventListener('input', refresh);
  where.addEventListener('change', refresh);
  kind.addEventListener('change', refresh);
  return { update(f) { filters = f; refresh(); } };
}

function investorProfile(root, id) {
  const page = el('div', { class: 'page' }, el('div', { class: 'empty' }, 'Loading records'));
  root.append(page);
  detail('investor', id, 16).then((r) => {
    const texas = r.portfolio.filter((p) => p.tracked);
    const others = r.portfolio.length - texas.length;
    const self = D.investors.find((v) => v.id === id);
    const mine = new Set(D.links.filter((l) => l.i === self?.i).map((l) => l.c));
    const co = new Map();
    for (const l of D.links) if (mine.has(l.c) && l.i !== self.i) co.set(l.i, (co.get(l.i) || new Set()).add(l.c));
    const coList = [...co.entries()].sort((a, b) => b[1].size - a[1].size).slice(0, 12);
    page.replaceChildren(
      el('div', { class: 'crumbs' }, el('a', { href: '#/investors' }, 'Investors'), ` / ${r.name}`),
      el('div', { class: 'profile' },
        el('div', {},
          el('h1', {}, r.name),
          el('div', { class: 'where' }, [TYPE_NAMES[r.type], [r.hq_city, r.hq_state].filter(Boolean).join(', ') || 'headquarters not stated'].filter(Boolean).join(', ')),
          r.description ? el('p', { class: 'desc' }, r.description) : null,
          el('div', { class: 'src' }, ext(r.source_url, r.profiled ? 'Profile source' : 'Named in this source'), r.retrieved_at ? `, fetched ${r.retrieved_at}` : ''),
          section('Tracked Texas startups', texas.length, texas.length ? el('div', { class: 'kv-list' }, texas.map((p) => el('a', { href: `#/startups/${p.id}` }, el('b', {}, p.name), el('span', {}, [p.hq, p.relation.join(', ').replace(/_/g, ' ')].filter(Boolean).join(' · '))))) : el('p', { class: 'muted' }, 'None found yet.')),
          others ? el('p', { class: 'muted', style: 'margin-top:8px' }, `${num(others)} other listed companies are not counted: outside Texas, or no source places them there.`) : null),
        el('div', {},
          el('div', { class: 'side-card' }, el('h3', {}, 'Facts'), el('dl', {},
            r.stages.length ? [el('dt', {}, 'Stages'), el('dd', {}, r.stages.join(', '))] : null,
            r.sectors.length ? [el('dt', {}, 'Sectors'), el('dd', {}, r.sectors.join(', '))] : null,
            self?.vc_funds ? [el('dt', {}, 'Venture funds'), el('dd', {}, self.vc_funds)] : null,
            r.founded_year ? [el('dt', {}, 'Founded'), el('dd', {}, r.founded_year)] : null,
            r.website ? [el('dt', {}, 'Website'), el('dd', {}, ext(r.website, 'Open'))] : null,
            r.portfolio_url ? [el('dt', {}, 'Portfolio'), el('dd', {}, ext(r.portfolio_url, 'Open'))] : null)),
          coList.length ? el('div', { class: 'side-card' }, el('h3', {}, 'Also backs the same Texas startups'), el('div', { class: 'kv-list' }, coList.map(([i, s]) => el('a', { href: `#/investors/${D.investors[i].id}` }, el('b', {}, D.investors[i].name), el('span', {}, `${s.size} shared`))))) : null)));
  }).catch((e) => page.replaceChildren(el('div', { class: 'empty' }, `No record for this investor (${e.message}). `, el('a', { href: '#/investors' }, 'Back to the list'))));
  return { update() {} };
}

export function investorsView(root, id) {
  return id ? investorProfile(root, id) : investorList(root);
}
