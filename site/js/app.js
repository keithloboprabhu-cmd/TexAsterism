import { $, el, num, money } from './util.js';
import { D, load, readFilters, filtered } from './data.js';
import { mapView } from './views/map.js';
import { startupsView, investorsView } from './views/directory.js';
import { coverageView } from './views/coverage.js';
import { flowView, networkView, industriesView, metrosView, pulseView } from './views/analysis.js';
import { momentumView } from './views/momentum.js';
import { storiesView } from './views/stories.js';

const ICONS = {
  map: '<path d="M3 6l6-2 6 2 6-2v14l-6 2-6-2-6 2z"/><path d="M9 4v14M15 6v14"/>',
  startups: '<path d="M4 6h16M4 12h16M4 18h10"/>',
  investors: '<path d="M12 3l9 9-9 9-9-9z"/>',
  coverage: '<circle cx="9" cy="12" r="6"/><circle cx="15" cy="12" r="6"/>',
  flow: '<path d="M3 7c8 0 10 10 18 10M3 17c8 0 10-10 18-10"/>',
  network: '<circle cx="6" cy="6" r="2.5"/><circle cx="18" cy="9" r="2.5"/><circle cx="9" cy="18" r="2.5"/><path d="M8.3 6.6l7.4 1.8M7 8.3l1.5 7.3M16 11l-5.3 5.4"/>',
  industries: '<path d="M4 4h9v16H4zM15 4h5v7h-5zM15 13h5v7h-5z"/>',
  metros: '<path d="M5 20V10M12 20V4M19 20v-7"/>',
  pulse: '<path d="M3 12h4l2-6 4 12 2-6h6"/>',
  momentum: '<path d="M4 18l6-6 4 4 6-8M15 8h5v5"/>',
  stories: '<path d="M4 5h7v14H4zM13 5h7v14h-7z"/>',
};
const VIEWS = [{ key: 'map', label: 'Live map', view: mapView }, { key: 'flow', label: 'Capital flow', view: flowView }, { key: 'investors', label: 'Investors', view: investorsView },
  { key: 'startups', label: 'Startups', view: startupsView }, { key: 'network', label: 'Network', view: networkView }, { key: 'industries', label: 'Industries', view: industriesView },
  { key: 'metros', label: 'Metro face-off', view: metrosView }, { key: 'momentum', label: 'Momentum', view: momentumView }, { key: 'pulse', label: 'The pulse', view: pulseView }, { key: 'stories', label: 'Stories', view: storiesView }, { key: 'coverage', label: 'Coverage', view: coverageView }];

export function route() {
  const [path, query = ''] = location.hash.replace(/^#\/?/, '').split('?');
  return { parts: path.split('/').filter(Boolean), params: new URLSearchParams(query) };
}

let current = null;

function render() {
  const { parts, params } = route();
  const def = VIEWS.find((v) => v.key === parts[0]) || VIEWS[0];
  const filters = readFilters(params);
  const main = $('#main');
  const id = parts[1] ? decodeURIComponent(parts[1]) : null;
  const key = `${def.key}/${id || ''}`;
  if (current?.key !== key) {
    current?.destroy?.();
    main.replaceChildren();
    main.scrollTop = 0;
    closeLedger();
    current = { key, ...def.view(main, id) };
  }
  current.update(filters);
  renderFilters(filters);
  $('#rail').replaceChildren(...VIEWS.map((v) => el('a', { href: `#/${v.key}`, 'aria-current': v.key === def.key ? 'page' : null, html: `<svg viewBox="0 0 24 24" aria-hidden="true">${ICONS[v.key]}</svg>${v.label}` })));
}

export function setFilter(key, values) {
  const { parts, params } = route();
  if (values && values.length) params.set(key, values.join(',')); else params.delete(key);
  const q = params.toString().replace(/%2C/g, ',');
  location.hash = `/${parts.join('/') || 'map'}${q ? `?${q}` : ''}`;
}

let openPop = null;

function chip(label, key, options, selected, shown) {
  const wrap = el('div', { class: 'f' });
  const btn = el('button', { class: `chip${shown ? ' on' : ''}`, 'aria-haspopup': 'true', 'aria-expanded': String(openPop === key) },
    label, shown ? el('span', { class: 'v' }, shown) : null, el('span', { class: 'caret', 'aria-hidden': 'true' }));
  btn.addEventListener('click', (e) => { e.stopPropagation(); openPop = openPop === key ? null : key; render(); });
  wrap.append(btn);
  if (openPop === key) {
    const pop = el('div', { class: 'pop', onclick: (e) => e.stopPropagation() });
    for (const o of options) {
      const box = el('input', { type: 'checkbox', value: o.key });
      box.checked = selected.includes(o.key);
      box.addEventListener('change', () => {
        const next = box.checked ? [...selected, o.key] : selected.filter((x) => x !== o.key);
        setFilter(key, next);
      });
      pop.append(el('label', {}, box, o.label, o.n != null ? el('span', { class: 'n' }, num(o.n)) : null));
    }
    wrap.append(pop);
  }
  return wrap;
}

function renderFilters(f) {
  const base = filtered({ ...f, metro: [], ind: [] });
  const metros = D.metros.map((m, i) => ({ key: m.key, label: m.name, n: base.filter((c) => c.metro === i).length }));
  const inds = D.industries.map((x, i) => ({ key: x.key, label: x.label, n: base.filter((c) => c.inds.includes(i)).length }));
  const labels = [
    { key: 'VERIFIED', label: 'Verified (two source families)' },
    { key: 'LIKELY', label: 'Likely (one source family)' },
    { key: 'UNCONFIRMED', label: 'Unconfirmed (not in totals)' },
  ];
  const summary = (sel, opts) => (!sel.length ? '' : sel.length === 1 ? opts.find((o) => o.key === sel[0])?.label : `${sel.length} selected`);
  const defaultLabels = f.label.join(',') === 'VERIFIED,LIKELY';
  $('#filters').replaceChildren(
    chip('Metro', 'metro', metros, f.metro, summary(f.metro, metros)),
    chip('Industry', 'ind', inds, f.ind, summary(f.ind, inds)),
    chip('Confidence', 'label', labels, f.label, defaultLabels ? '' : `${f.label.length} selected`),
    ...(f.metro.length || f.ind.length || !defaultLabels || f.to
      ? [el('button', { class: 'linkbtn', onclick: () => { location.hash = '/map'; } }, 'Clear filters')] : []),
    el('span', { class: 'spacer' }),
    el('span', { class: 'asof' }, `Data as of ${D.meta.as_of}`),
  );
}

// ---------- ledger: the records behind a number ----------
export function openLedger(title, sub, companies) {
  const panel = $('#ledger');
  const sorted = [...companies].sort((a, b) => (b.equity + b.grants) - (a.equity + a.grants) || a.name.localeCompare(b.name));
  const vocab = D.meta.vocab;
  panel.replaceChildren(
    el('div', { class: 'ledger-head' },
      el('div', {}, el('h2', {}, title), el('div', { class: 'sub' }, sub)),
      el('button', { class: 'btn small ghost x', onclick: closeLedger }, 'Close')),
    el('div', { class: 'ledger-body' },
      sorted.slice(0, 300).map((c) => el('div', { class: 'rec' },
        el('div', { class: 't' }, el('a', { href: `#/startups/${c.id}` }, el('b', {}, c.name)), el('span', { class: `badge ${vocab.labels[c.label]}` }, vocab.labels[c.label].toLowerCase()),
          el('span', { class: 'amt' }, c.grants ? `${money(c.grants)} grants` : '')),
        el('div', { class: 'm' }, [c.city, c.inds.map((i) => D.industries[i].label).join(', ')].filter(Boolean).join(' · ')),
        c.desc ? el('div', { class: 'm' }, c.desc) : null)),
      sorted.length > 300 ? el('div', { class: 'empty' }, `Showing 300 of ${num(sorted.length)}. Narrow the filters to see the rest.`) : null,
      !sorted.length ? el('div', { class: 'empty' }, 'No tracked records match these filters.') : null),
  );
  panel.hidden = false;
  $('#scrim').hidden = false;
}

export function openInvestors(title, investors) {
  const panel = $('#ledger');
  const companies = (v) => D.companies.filter((c) => c.investors.includes(v.i));
  panel.replaceChildren(
    el('div', { class: 'ledger-head' }, el('div', {}, el('h2', {}, title), el('div', { class: 'sub' }, 'From firm websites and SEC adviser filings')),
      el('button', { class: 'btn small ghost x', onclick: closeLedger }, 'Close')),
    el('div', { class: 'ledger-body' }, [...investors].sort((a, b) => a.name.localeCompare(b.name)).map((v) => el('div', { class: 'rec' },
      el('div', { class: 't' }, el('a', { href: `#/investors/${v.id}` }, el('b', {}, v.name))),
      el('div', { class: 'm' }, [v.city, v.state].filter(Boolean).join(', ')),
      v.desc ? el('div', { class: 'm' }, v.desc) : null,
      !v.desc && v.vc_funds ? el('div', { class: 'm' }, `Manages ${v.vc_funds} venture fund${v.vc_funds === 1 ? '' : 's'} (SEC Form ADV)`) : null,
      el('div', { class: 'm' },
        el('button', { class: 'linkbtn', onclick: () => openLedger(v.name, 'Tracked Texas companies it lists', companies(v)) }, `${num(companies(v).length)} tracked Texas companies`),
        v.website ? [' ', el('a', { href: v.website, target: '_blank', rel: 'noopener' }, 'Website')] : null)))),
  );
  panel.hidden = false;
  $('#scrim').hidden = false;
}

function setupSearch() {
  const input = $('#q');
  const list = $('#q-results');
  let hits = []; let at = 0;
  const hide = () => { list.hidden = true; input.setAttribute('aria-expanded', 'false'); };
  const pick = (h) => {
    hide(); input.value = '';
    location.hash = `/${h.kind === 'investor' ? 'investors' : 'startups'}/${h.item.id}`;
  };
  const paint = () => {
    list.replaceChildren(...hits.map((h, i) => el('li', { role: 'option', 'aria-selected': String(i === at), onmousedown: (e) => { e.preventDefault(); pick(h); } },
      el('span', {}, h.item.name), el('span', { class: 'k' }, h.kind === 'investor' ? 'Investor' : h.item.city || 'Startup'))));
    if (!hits.length) list.replaceChildren(el('li', {}, 'No tracked match'));
    list.hidden = false; input.setAttribute('aria-expanded', 'true');
  };
  input.addEventListener('input', () => {
    const q = input.value.trim().toLowerCase();
    if (q.length < 2) return hide();
    const rank = (n) => (n.toLowerCase().startsWith(q) ? 0 : 1);
    hits = [...D.investors.map((item) => ({ kind: 'investor', item })), ...D.companies.map((item) => ({ kind: 'company', item }))]
      .filter((h) => h.item.name.toLowerCase().includes(q))
      .sort((a, b) => rank(a.item.name) - rank(b.item.name) || a.item.name.localeCompare(b.item.name)).slice(0, 8);
    at = 0; paint();
  });
  input.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') return hide();
    if (!hits.length) return;
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); at = (at + (e.key === 'ArrowDown' ? 1 : hits.length - 1)) % hits.length; paint(); }
    if (e.key === 'Enter') pick(hits[at]);
  });
  input.addEventListener('blur', hide);
  document.addEventListener('keydown', (e) => { if (e.key === '/' && document.activeElement !== input) { e.preventDefault(); input.focus(); } });
}

export function closeLedger() {
  $('#ledger').hidden = true;
  $('#scrim').hidden = true;
}

async function start() {
  try {
    await load();
  } catch (e) {
    $('#main').replaceChildren(el('div', { class: 'empty' }, `The data did not load (${e.message}). Reload the page to try again.`));
    return;
  }
  $('#theme').addEventListener('click', () => {
    const next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem('wc-theme', next); } catch { /* private mode */ }
    current?.theme?.();
  });
  $('#filters-toggle').addEventListener('click', (e) => {
    const open = $('#filters').classList.toggle('open');
    e.currentTarget.setAttribute('aria-expanded', String(open));
  });
  document.addEventListener('click', () => { if (openPop) { openPop = null; render(); } });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') { closeLedger(); if (openPop) { openPop = null; render(); } } });
  $('#scrim').addEventListener('click', closeLedger);
  addEventListener('hashchange', render);
  setupSearch();
  render();
}

start();
