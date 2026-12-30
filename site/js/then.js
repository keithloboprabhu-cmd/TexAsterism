// The record as it stood at a moment, by the date of each event: not what this site knew then, but what had happened by then.
// at(moment) gives a copy of the store with the shape of D, so whatever counts D can count any quarter the same way.
//   a round, award or exit   is in from its date; one with no date is in no moment but today
//   an investor's link       is in from the date of its round, or from the end of the year its source names
//   a startup                is in from its first dated record; when only its year is known, from the end of that year
import { D } from './core.js';

const END = ['03-31', '06-30', '09-30', '12-31'], STATUS = { acquired: 1, ipo: 2, spac: 2, shutdown: 3, moved_out: 4 }, FIRST = 2010, KINDS = ['rounds', 'grants', 'exits', 'links', 'memberships'];
// a moment is the last day of a quarter, written 2019-q3 in an address, or 2019 for the end of the year; '' is today
export const dateOf = k => { const m = /^(\d{4})(?:-q([1-4]))?$/.exec(k || ''); return m ? `${m[1]}-${END[m[2] ? m[2] - 1 : 3]}` : ''; };
export function moments() { const out = []; for (let y = FIRST; y <= +D.meta.as_of.slice(0, 4); y++) for (let q = 1; q <= 4; q++) { const k = q === 4 ? String(y) : `${y}-q${q}`; if (dateOf(k) < D.meta.as_of) out.push(k); } return [...out, '']; }
export const readMoment = k => { const s = String(k || '').replace(/-q4$/, ''); return s && moments().includes(s) ? s : ''; };

let W = null;
const total = (a, f) => a.reduce((t, x) => t + (f(x) || 0), 0);
function world() {
  if (W?.of === D.companies) return W; const cos = D.companies.map(c => ({ ...c })), invs = D.investors.map(v => ({ ...v })), dated = f => x => ({ x, from: f(x) });
  const rounds = D.rounds.map(r => ({ ...r, co: cos[r.c] })), grants = D.grants.map(g => ({ ...g, co: cos[g.c] })), exits = D.exits.map(x => ({ ...x, co: cos[x.c] }));
  const links = D.links.map(l => ({ ...l, co: cos[l.c], inv: invs[l.i], roundRow: l.round >= 0 ? rounds[l.round] : null })); links.forEach((l, i) => { l.inv = invs[D.links[i].inv.i]; });
  const memberships = D.companies.flatMap((c, i) => c.programs.map(m => ({ ...m, co: cos[i] })));
  const yearEnd = y => y ? `${y}-12-31` : null, all = { rounds: rounds.map(dated(r => r.date)), grants: grants.map(dated(g => g.date)), exits: exits.map(dated(x => x.date)), links: links.map(dated(l => l.roundRow?.date || yearEnd(l.year))), memberships: memberships.map(dated(m => yearEnd(m.year))) };
  const own = cos.map(() => ({ rounds: [], grants: [], exits: [], links: [], memberships: [], from: null })), by = invs.map(() => []);
  for (const k of KINDS) for (const e of all[k]) { const o = own[e.x.co.i]; o[k].push(e); if (k === 'links') by[e.x.inv.i].push(e); }
  own.forEach((o, i) => { const c = cos[i], ds = [...o.rounds, ...o.grants, ...o.exits].map(e => e.from).filter(Boolean).sort(), y = c.first_seen; o.from = y && (!ds.length || +ds[0].slice(0, 4) > y) ? yearEnd(y) : ds[0] || null; });
  const steps = own.flatMap((o, i) => KINDS.flatMap(k => o[k].filter(e => e.from).map(e => [e.from, i]))).sort((a, b) => a[0] < b[0] ? -1 : 1);     // when each startup's records change
  return W = { of: D.companies, cos, invs, all, own, by, steps, day: null, cache: null };
}
function settle(c, o, day) {
  const got = k => o[k].filter(e => e.from && e.from <= day).map(e => e.x); c.rounds = got('rounds'); c.grantRows = got('grants'); c.exits = got('exits'); c.links = got('links'); c.programs = got('memberships');
  const sum = k => total(c.rounds.filter(r => r.kind === k), r => r.amount), end = c.exits.reduce((a, x) => !a || x.date >= a.date ? x : a, null), last = [...c.rounds, ...c.grantRows, ...c.exits].reduce((a, x) => x.date > a ? x.date : a, '');
  Object.assign(c, { equity: sum('equity'), unstated: sum('undisclosed'), grants: total(c.grantRows, g => g.amount), n_rounds: c.rounds.length, n_grants: c.grantRows.length, status: end ? STATUS[end.type] || 5 : 0, last: last || null, lastYear: last ? +last.slice(0, 4) : null, investors: [...new Set(c.links.map(l => l.inv.i))] }); c.statusName = D.meta.vocab.statuses[c.status];
}
export function at(moment) {
  const day = dateOf(moment); if (!day || day >= D.meta.as_of) return D; const w = world(); if (w.day === day) return w.cache;
  // only the startups with a record dated between the last moment and this one are counted again
  const lo = w.day && w.day < day ? w.day : day, hi = w.day && w.day > day ? w.day : day, touched = w.day ? new Set(w.steps.filter(([d]) => d > lo && d <= hi).map(x => x[1])) : w.cos.keys(), vs = new Set(w.day ? [] : w.invs.keys());
  for (const i of touched) { settle(w.cos[i], w.own[i], day); if (w.day) for (const e of w.own[i].links) vs.add(e.x.inv.i); }
  for (const i of vs) { const v = w.invs[i]; v.links = w.by[i].filter(e => e.from && e.from <= day).map(e => e.x); v.n_tx = new Set(v.links.filter(l => l.co.label < 2).map(l => l.co)).size; }
  const got = k => w.all[k].filter(e => e.from && e.from <= day).map(e => e.x), companies = w.cos.filter((c, i) => w.own[i].from && w.own[i].from <= day); w.day = day;
  return w.cache = { ...D, moment, meta: { ...D.meta, as_of: day }, companies, investors: w.invs, rounds: got('rounds'), grants: got('grants'), exits: got('exits'), links: got('links'), funds: D.funds.filter(f => f.date && f.date <= day), byId: new Map(companies.map(c => [c.id, c])), invById: new Map(w.invs.map(v => [v.id, v])), maxYear: +day.slice(0, 4) };
}
