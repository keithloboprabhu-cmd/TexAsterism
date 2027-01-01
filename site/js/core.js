// Data store, shared filters, aggregation and formatting. No view code here.
export const D = {};            // decoded data: companies, investors, rounds, grants, links, exits, funds, memberships, metros, industries, meta
export const REPO = 'https://github.com/keithloboprabhu-cmd/TexAsterism';

const table = t => t.rows.map(r => { const o = {}; t.cols.forEach((c, i) => { o[c] = r[i]; }); return o; });
const yr = s => s ? +s.slice(0, 4) : null;

export async function load() {
  // one dropped connection should not cost the reader the page: ask again once, then give up
  const get = async () => { const r = await fetch('data/core.json'); if (r.ok === false) throw new Error(`core.json: ${r.status}`); return r.json(); };
  const core = await get().catch(() => new Promise(ok => setTimeout(ok, 800)).then(get));
  Object.assign(D, { meta: core.meta, metros: core.metros, industries: core.industries, programs: Object.fromEntries(core.programs.map(p => [p.key, p])) });
  const V = core.meta.vocab;
  D.stages = V.stages.map(([key, label]) => ({ key, label }));
  D.companies = table(core.companies);
  D.investors = table(core.investors);
  D.companies.forEach((c, i) => {
    c.i = i; c.labelName = V.labels[c.label]; c.statusName = V.statuses[c.status]; c.metroKey = D.metros[c.metro]?.key;
    c.rounds = []; c.grantRows = []; c.exits = []; c.links = []; c.programs = [];
    c.signalNames = V.signals.filter((_, b) => c.signals & (1 << b)); c.lastYear = yr(c.last);
  });
  D.investors.forEach((v, i) => { v.i = i; v.typeName = V.investor_types[v.type]; v.links = []; v.metroKey = v.metro >= 0 ? D.metros[v.metro].key : null; });
  D.rounds = table(core.rounds).map((r, i) => Object.assign(r, { i, year: yr(r.date), co: D.companies[r.c] }));
  D.grants = table(core.grants).map((g, i) => Object.assign(g, { i, year: yr(g.date), co: D.companies[g.c], agencyName: V.agencies[g.agency], sub: V.grant_subtypes[g.subtype] }));
  D.links = table(core.links).map((l, i) => Object.assign(l, { i, co: D.companies[l.c], inv: D.investors[l.i], relName: V.relations[l.rel], roundRow: l.round >= 0 ? D.rounds[l.round] : null }));
  D.also = new Map((core.also || []).map(([i, ...names]) => [D.companies[i].id, names]));
  D.exits = table(core.exits).map((x, i) => Object.assign(x, { i, year: yr(x.date), co: D.companies[x.c] }));
  D.funds = table(core.funds).map((f, i) => Object.assign(f, { i, year: yr(f.date), metroKey: f.metro >= 0 ? D.metros[f.metro].key : null }));
  D.rounds.forEach(r => r.co.rounds.push(r)); D.grants.forEach(g => g.co.grantRows.push(g)); D.exits.forEach(x => x.co.exits.push(x));
  D.links.forEach(l => { l.co.links.push(l); l.inv.links.push(l); });
  table(core.memberships).forEach(m => D.companies[m.c].programs.push(m));
  D.byId = new Map(D.companies.map(c => [c.id, c])); D.invById = new Map(D.investors.map(v => [v.id, v]));
  D.maxYear = Math.max(...D.rounds.map(r => r.year || 0)); D.minYear = D.meta.start_year;
  D.companies.forEach(c => { if (c.first_seen > D.maxYear) c.first_seen = D.maxYear; });       // in January a startup can be dated a year no round has reached yet
  F.y0 = D.minYear; F.y1 = D.maxYear;
}

// ---- filters (one object, mirrored in the URL) ---------------------------------------------------
export const F = { y0: 2015, y1: 2026, metros: new Set(), inds: new Set(), stages: new Set(), investor: null, conf: 'std' };
export const CONF = { verified: 'Verified only', std: 'Verified and likely', all: 'Include unconfirmed' };

export function readFilters(q) {
  const set = k => new Set((q.get(k) || '').split(',').filter(Boolean));
  const [a, b] = (q.get('y') || '').split('-').map(Number);
  F.y0 = a >= D.minYear && a <= D.maxYear ? a : D.minYear; F.y1 = b >= F.y0 && b <= D.maxYear ? b : D.maxYear;
  F.metros = set('m'); F.inds = set('i'); F.stages = set('s'); F.investor = D.invById.has(q.get('v')) ? q.get('v') : null;
  F.conf = CONF[q.get('c')] ? q.get('c') : 'std';
}
export function filterParams() {
  const p = {};
  if (F.y0 !== D.minYear || F.y1 !== D.maxYear) p.y = `${F.y0}-${F.y1}`;
  if (F.metros.size) p.m = [...F.metros].join(','); if (F.inds.size) p.i = [...F.inds].join(',');
  if (F.stages.size) p.s = [...F.stages].join(','); if (F.investor) p.v = F.investor; if (F.conf !== 'std') p.c = F.conf;
  return p;
}
const okConf = c => F.conf === 'all' || (F.conf === 'verified' ? c.label === 0 : c.label < 2);
const okAttr = c => okConf(c) && (!F.metros.size || F.metros.has(c.metroKey))
  && (!F.inds.size || c.inds.some(i => F.inds.has(D.industries[i].key)))
  && (!F.investor || c.links.some(l => l.inv.id === F.investor));
export const inYears = y => y != null && y >= F.y0 && y <= F.y1;
const fullSpan = () => F.y0 === D.minYear && F.y1 === D.maxYear;

let cache = null;
export const invalidate = () => { cache = null; };
// The current selection. A company is in when its attributes match and it was around in the chosen years:
// first seen by the last year, and with a dated fact in or after the first year (undated companies count only for the full span).
export function sel() {
  if (cache) return cache;
  const attr = new Set(D.companies.filter(okAttr));
  let rounds = D.rounds.filter(r => attr.has(r.co) && (inYears(r.year) || (fullSpan() && r.year == null)));   // undated rounds are listed, but never added to totals
  if (F.stages.size) rounds = rounds.filter(r => F.stages.has(r.stage));
  const byStage = F.stages.size ? new Set(rounds.map(r => r.co)) : null;
  const companies = [...attr].filter(c => (fullSpan() || (c.first_seen != null && c.first_seen <= F.y1 && (c.lastYear == null || c.lastYear >= F.y0))) && (!byStage || byStage.has(c)));
  const cs = new Set(companies);
  rounds = rounds.filter(r => cs.has(r.co) || !fullSpan());
  const equity = rounds.filter(r => r.kind === 'equity' && r.amount && r.year != null);
  const unstated = rounds.filter(r => r.kind === 'undisclosed' && r.announced && r.amount && r.year != null);   // no source says equity or debt: shown beside equity, never in it
  const grants = D.grants.filter(g => cs.has(g.co) && inYears(g.year));
  const exits = D.exits.filter(x => cs.has(x.co) && (inYears(x.year) || (fullSpan() && x.year == null)));
  const links = D.links.filter(l => cs.has(l.co) && (fullSpan() || l.year == null || inYears(l.year)) && (!F.stages.size || (l.roundRow && F.stages.has(l.roundRow.stage))));
  const funds = D.funds.filter(f => inYears(f.year) && (!F.metros.size || F.metros.has(f.metroKey)));
  const invs = new Set(links.map(l => l.inv));
  cache = { companies, cs, rounds, equity, unstated, grants, exits, links, funds, investors: [...invs] };
  return cache;
}
// One investor backing one startup counts once, however many rounds or pages mention it.
export const uniq = ls => { const m = new Map(); ls.forEach(l => { const k = l.inv.id + '|' + l.co.id, p = m.get(k); if (!p || (l.roundRow && !p.roundRow)) m.set(k, l); }); return [...m.values()]; };
export const filtersOn = () => Object.keys(filterParams()).length > 0;

// ---- helpers --------------------------------------------------------------------------------------
export const sum = (a, f) => a.reduce((t, x) => t + (f(x) || 0), 0);
export function group(a, f) { const m = new Map(); for (const x of a) { const k = f(x); if (k == null) continue; if (!m.has(k)) m.set(k, []); m.get(k).push(x); } return m; }
export const num = n => Math.round(n).toLocaleString('en-US');
export function usd(n) {
  if (n == null) return 'undisclosed';
  const a = Math.abs(n);
  if (a >= 1e9) return `$${(n / 1e9).toFixed(a >= 1e11 ? 0 : 1)}B`; if (a >= 1e6) return `$${(n / 1e6).toFixed(a >= 1e8 ? 0 : 1).replace(/\.0$/, '')}M`;
  if (a >= 1e3) return `$${Math.round(n / 1e3)}K`; return `$${Math.round(n)}`;
}
export const pct = x => `${(100 * x).toFixed(x < .1 && x > 0 ? 1 : 0)}%`;
const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
export const day = s => s ? `${MON[+s.slice(5, 7) - 1]} ${+s.slice(8, 10)}, ${s.slice(0, 4)}` : 'no date';
// A round, award or exit's date, no more exact than its source: a day, a month or a year.
export const dateText = x => !x.date || !x.exact ? day(x.date) : x.exact > 1 ? x.date.slice(0, 4) : `${MON[+x.date.slice(5, 7) - 1]} ${x.date.slice(0, 4)}`;
export const esc = s => String(s ?? '').replace(/[&<>"']/g, m => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[m]));
export const safeUrl = u => /^https?:\/\//i.test(u || '') ? esc(u) : '#';
export const metroName = k => D.metros.find(m => m.key === k)?.name || 'Unplaced';
export const indName = i => D.industries[i]?.label;
export const stageName = k => D.stages.find(s => s.key === k)?.label || '';
export const typeLabel = { vc: 'Venture firm', cvc: 'Corporate venture', angel_group: 'Angel group', family_office: 'Family office', accelerator: 'Accelerator', university_fund: 'University fund', state_fund: 'State fund', growth_pe: 'Growth equity', unknown: 'Type not known' };
// rounds that are on record and not equity raised by a Texas startup: shown under these names, in no equity total
export const notVenture = { listed_sale: 'Sale by a listed company', tax_equity: 'Tax equity for projects', no_new_money: 'Shares or tokens given, no new money', outside_texas: 'Raised while based outside Texas', unconfirmed_amount: 'Amount not confirmed' };
export const kindLabel = { undisclosed: 'equity or debt not stated', mixed: 'equity and debt together', listed_sale: 'sale by a listed company', tax_equity: 'tax equity for projects', no_new_money: 'no new money', outside_texas: 'raised outside Texas', unconfirmed_amount: 'amount not confirmed' };
export const signalLabel = { portfolio: 'Listed in an investor’s portfolio', announced_round: 'Announced a round', formd_equity: 'Filed a Form D equity raise', sbir: 'Won an SBIR or STTR award', state_award: 'Won a state award', program: 'Took part in a tracked program', university_spinout: 'University spinout' };
export const statusLabel = { active: 'No exit found', acquired: 'Acquired', public: 'Went public', shut_down: 'Shut down', moved_out: 'HQ left Texas', exited: 'Listed as exited' };
export const HASH = () => { const [path, q] = location.hash.replace(/^#\/?/, '').split('?'); return { path: path || 'explore', q: new URLSearchParams(q || '') }; };
export function href(path, extra = {}) {
  const p = new URLSearchParams({ ...filterParams(), ...(document.body.classList.contains('embed') ? { embed: 1 } : {}), ...extra });
  const s = p.toString().replace(/%2C/g, ','); return `#/${path}${s ? '?' + s : ''}`;
}
export const coLink = c => `<a class="name" href="${href('startup/' + c.id)}">${esc(c.name)}</a>`;
export const invLink = v => `<a class="name" href="${href('investor/' + v.id)}">${esc(v.name)}</a>`;
export const badge = c => `<span class="badge ${c.labelName}">${{ VERIFIED: 'Verified', LIKELY: 'Likely', UNCONFIRMED: 'Unconfirmed', LEFT_TEXAS: 'Left Texas' }[c.labelName]}</span>`;
const fnv = s => { let h = 2166136261; for (const b of new TextEncoder().encode(s)) h = Math.imul(h ^ b, 16777619) >>> 0; return h; };
const shards = new Map();
export async function detail(kind, id) {
  const url = `data/${kind}/${fnv(id) % (kind === 'company' ? 96 : 32)}.json`;
  if (!shards.has(url)) shards.set(url, fetch(url).then(r => r.json()));
  return (await shards.get(url))[id];
}
export const css = v => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
export const still = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
export function download(name, rows) {
  const q = v => { const s = String(v ?? ''); return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : (/^[=+\-@]/.test(s) && Number.isNaN(+s) ? "'" + s : s); };
  const blob = new Blob(['\ufeff' + rows.map(r => r.map(q).join(',')).join('\n')], { type: 'text/csv' });
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}
// People are not data here, but company names repeat: rank by equity, then grants.
export const topBy = (a, f, n = 10) => [...a].sort((x, y) => f(y) - f(x)).slice(0, n);
