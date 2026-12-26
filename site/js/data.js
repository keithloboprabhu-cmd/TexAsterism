// Loads core.json and applies the shared filters. Every number on the site is computed
// here from the rows that are listed when the number is clicked.
export const D = {};

const objects = (t) => t.rows.map((r) => Object.fromEntries(t.cols.map((c, i) => [c, r[i]])));

export async function load() {
  const res = await fetch('data/core.json');
  if (!res.ok) throw new Error(`core.json ${res.status}`);
  const core = await res.json();
  D.meta = core.meta;
  D.metros = core.metros;
  D.industries = core.industries;
  D.programs = core.programs;
  D.companies = objects(core.companies);
  D.investors = objects(core.investors);
  D.rounds = objects(core.rounds);
  D.grants = objects(core.grants);
  D.links = objects(core.links);
  D.exits = objects(core.exits);
  D.funds = objects(core.funds);
  D.companies.forEach((c, i) => {
    c.i = i;
    const dates = [c.first_seen, c.founded].filter(Boolean);
    c.since = dates.length ? Math.min(...dates) : null;
  });
  D.investors.forEach((v, i) => { v.i = i; });
  return D;
}

const filterKeys = ['metro', 'ind', 'label', 'from', 'to'];

export function readFilters(params) {
  const list = (k) => (params.get(k) ? params.get(k).split(',') : []);
  return {
    metro: list('metro'),
    ind: list('ind'),
    label: list('label').length ? list('label') : ['VERIFIED', 'LIKELY'],
    from: Number(params.get('from')) || null,
    to: Number(params.get('to')) || null,
  };
}

export { filterKeys };

export function matchCompany(c, f, { ignoreTime = false } = {}) {
  if (!f.label.includes(D.meta.vocab.labels[c.label])) return false;
  if (f.metro.length && !f.metro.includes(D.metros[c.metro].key)) return false;
  if (f.ind.length && !c.inds.some((i) => f.ind.includes(D.industries[i].key))) return false;
  if (!ignoreTime) {
    if (f.to && c.since && c.since > f.to) return false;
    if (f.from && c.since && c.since < f.from) return false;
    if ((f.from || f.to) && !c.since) return false;
  }
  return true;
}

export const filtered = (f, opts) => D.companies.filter((c) => matchCompany(c, f, opts));
