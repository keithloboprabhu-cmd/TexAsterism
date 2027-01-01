// What the Insights page says, worked out from the records: the year's rounds against the year before, who invests, and
// the tested lists, all cut to one metro and one industry. No page code here, so it can be tested on its own.
const shift = (iso, y) => `${+iso.slice(0, 4) + y}${iso.slice(4)}`;
export const MIN = 3;                                    // a line needs this many rounds in one of its two years
// Filings are the widest source, so both years end where they end.
export const years = D => { const end = D.meta.formd_through || D.meta.as_of; return { end, mid: shift(end, -1), start: shift(end, -2) }; };
const total = rs => rs.reduce((t, r) => t + r.amount, 0);

export function scope(D, { metro = '', ind = '' } = {}) {
  const k = ind ? D.industries.findIndex(i => i.key === ind) : -1;
  return c => c.label < 2 && (!metro || c.metroKey === metro) && (!ind || c.inds.includes(k));
}
export function money(D, want) {
  const W = years(D), ok = scope(D, want), eq = D.rounds.filter(r => r.kind === 'equity' && r.amount && r.date && r.date > W.start && r.date <= W.end && ok(r.co));
  const cut = rs => { const a = rs.filter(r => r.date > W.mid), b = rs.filter(r => r.date <= W.mid); return { a, b, $a: total(a), $b: total(b) }; };
  const by = (key, name) => { const m = new Map(); for (const r of eq) { const k = key(r.co); if (k == null) continue; (m.get(k) || m.set(k, []).get(k)).push(r); }
    return [...m].map(([k, rs]) => ({ k, name: name(k), ...cut(rs) })).filter(x => Math.max(x.a.length, x.b.length) >= MIN).sort((p, q) => q.a.length - p.a.length || q.b.length - p.b.length || p.name.localeCompare(q.name)); };
  return { ...W, ...cut(eq),
    inds: want.ind ? null : by(c => { const i = D.industries[c.inds[0]]; return i && i.key !== 'other' ? i.key : null; }, k => D.industries.find(i => i.key === k).label),
    metros: want.metro ? null : by(c => c.metroKey && c.metroKey !== 'rest-of-texas' ? c.metroKey : null, k => D.metros.find(m => m.key === k).name) };
}
// Investors named in rounds of the two years. A round counts once for each; its money is never given to any of them.
export function active(D, want) {
  const W = years(D), ok = scope(D, want), m = new Map(); let named = 0, rounds = 0;
  for (const r of D.rounds) { if (!r.date || r.date <= W.start || r.date > W.end || !ok(r.co) || !['equity', 'undisclosed', 'mixed'].includes(r.kind)) continue; rounds++; if (r.investors.length) named++; for (const i of new Set(r.investors)) (m.get(i) || m.set(i, []).get(i)).push(r); }
  return { named, rounds, rows: [...m].map(([i, rs]) => ({ v: D.investors[i], rounds: rs.sort((a, b) => b.date.localeCompare(a.date)), led: rs.filter(r => r.leads.includes(i)).length })).sort((a, b) => b.rounds.length - a.rounds.length || b.led - a.led || b.rounds[0].date.localeCompare(a.rounds[0].date) || a.v.name.localeCompare(b.v.name)) };
}
const tested = (ins, start) => ins.insights.find(x => x.id.split('.')[0] === start && (start !== 'awards' || x.id.startsWith('awards.list')));
// Investors from outside Texas whose first tracked Texas round came this year, from the tested list.
export function newcomers(D, ins, want) {
  const x = tested(ins, 'newcomers'), ok = scope(D, want), m = new Map(); if (!x) return { x: null, rows: [] };
  for (const [vid, cid] of x.sides.a.rows) { const v = D.invById.get(vid), c = D.byId.get(cid); if (!v || !c || !ok(c)) continue; const r = D.rounds.filter(r => r.co === c && r.date && r.investors.includes(v.i)).sort((a, b) => a.date.localeCompare(b.date))[0]; (m.get(v) || m.set(v, []).get(v)).push({ c, r }); }
  const last = y => y.cos.map(k => k.r?.date || '').sort().at(-1);
  return { x, rows: [...m].map(([v, cos]) => ({ v, cos })).sort((a, b) => b.cos.length - a.cos.length || last(b).localeCompare(last(a)) || a.v.name.localeCompare(b.v.name)) };
}
// Startups the tested lists name, largest first. One raise a startup: its largest in the list.
export const LISTS = [['quietmoney', 'Raised without an announcement'], ['gaps', 'In the usual window for a next raise'], ['awards', 'Public awards, no equity found'], ['quiet', 'Unusually long since a raise']];
export function lists(D, ins, want) {
  const ok = scope(D, want);
  return LISTS.map(([k, title]) => { const x = tested(ins, k); if (!x) return null; const m = new Map();
    for (const [rid, cid, amount] of x.sides.a.rows) { const c = D.byId.get(cid); if (!c || !ok(c)) continue; const date = rid.match(/:(\d{4}-\d\d-\d\d)$/)?.[1] || null, was = m.get(c); if (!was || (amount || 0) > (was.amount || 0)) m.set(c, { c, amount, date }); }
    return { k, title, x, rows: [...m.values()].sort((a, b) => (b.amount || 0) - (a.amount || 0) || a.c.name.localeCompare(b.c.name)) }; }).filter(Boolean);
}
