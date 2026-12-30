// The record at a moment: every quarter is counted again from core.json, with none of the site's own code.
import test from 'node:test';
import assert from 'node:assert/strict';
import { core, table, as_of } from './raw.mjs';
import { D, load } from '../../site/js/core.js';
import { apply } from '../../site/js/ask.js';
import { at, dateOf, moments, readMoment } from '../../site/js/then.js';
await load();

const cos = table('companies'), rounds = table('rounds'), grants = table('grants'), exits = table('exits'), links = table('links'), sum = a => a.reduce((t, x) => t + (x.amount || 0), 0), by = d => x => x.date && x.date <= d;
const tracked = cos.map(c => c.label < 2), linkDay = l => (l.round >= 0 && rounds[l.round].date) || (l.year ? `${l.year}-12-31` : null);
function plain(d) {
  const R = rounds.filter(by(d)).filter(r => tracked[r.c]), G = grants.filter(by(d)).filter(g => tracked[g.c]), X = exits.filter(by(d)).filter(x => tracked[x.c]), early = new Map();
  for (const x of [...rounds, ...grants, ...exits]) if (x.date && (!early.has(x.c) || x.date < early.get(x.c))) early.set(x.c, x.date);
  const seen = cos.filter((c, i) => { if (!tracked[i]) return false; const e = early.get(i), y = c.first_seen; return y && (!e || +e.slice(0, 4) > y) ? `${y}-12-31` <= d : !!e && e <= d; });
  return { startups: seen.length, equity: sum(R.filter(r => r.kind === 'equity')), rounds: R.filter(r => ['equity', 'undisclosed', 'mixed'].includes(r.kind)).length, exited: new Set(X.map(x => x.c)).size, awards: sum(G), investors: new Set(links.filter(l => { const e = linkDay(l); return e && e <= d; }).map(l => l.i)).size };
}
const site = V => ({ startups: apply({ subject: 'startups' }, V).length, equity: V.companies.filter(c => c.label < 2).reduce((t, c) => t + c.equity, 0), rounds: apply({ subject: 'rounds' }, V).length, exited: V.companies.filter(c => c.label < 2 && c.status).length, awards: V.companies.filter(c => c.label < 2).reduce((t, c) => t + c.grants, 0), investors: apply({ subject: 'investors' }, V).length });

test('moments are quarter ends before the date of the data, then today; old year links mean the end of that year', () => {
  const m = moments(); assert.equal(m[0], '2010-q1'); assert.equal(m.at(-1), ''); assert.ok(m.every(k => !k || dateOf(k) < as_of)); assert.equal(dateOf('2019'), '2019-12-31'); assert.equal(dateOf('2019-q3'), '2019-09-30');
  assert.equal(readMoment('2019'), '2019'); assert.equal(readMoment('2019-q4'), '2019'); for (const bad of ['1999', '2099', '2019-q5', 'x', '', null]) assert.equal(readMoment(bad), '');
  assert.equal(at(''), D);
});
test('every quarter agrees with a plain count of core.json, forward, backward and in jumps', () => {
  const m = moments().filter(Boolean), order = [...m, ...[...m].reverse(), ...m.map((_, i) => m[i * 29 % m.length])], want = new Map(m.map(k => [k, plain(dateOf(k))]));
  for (const k of order) { const got = site(at(k)), w = want.get(k); for (const f in w) assert.ok(Math.abs(got[f] - w[f]) < 1, `${k} ${f}: ${got[f]} against ${w[f]}`); }
});
test('nothing after the moment shows, in any list', () => {
  for (const k of ['2012-q2', '2019-q3', '2024']) { const V = at(k), d = dateOf(k); for (const c of V.companies) { assert.ok(!c.last || c.last <= d); for (const r of c.rounds) assert.ok(r.date <= d && r.co === c); for (const x of c.exits) assert.ok(x.date <= d); for (const l of c.links) assert.ok(l.co === c && V.invById.get(l.inv.id) === l.inv); } assert.ok(V.funds.every(f => f.date <= d)); }
});
test('totals only grow, except the count with no exit, and today is left as it was', () => {
  const before = JSON.stringify(site(D)); let p = null; for (const k of moments().filter(Boolean)) { const s = site(at(k)); if (p) for (const f in s) assert.ok(s[f] >= p[f] - 1, `${k} ${f}`); p = s; } assert.equal(JSON.stringify(site(D)), before);
});
test('a request asked at a moment is answered from that moment', () => {
  const V = at('2019-q2'), rows = apply({ subject: 'startups', metros: ['austin'], raised: { min: 1e7 } }, V), key = core.metros.findIndex(m => m.key === 'austin'), eq = new Map(); for (const r of rounds) if (r.date && r.date <= '2019-06-30' && r.kind === 'equity') eq.set(r.c, (eq.get(r.c) || 0) + (r.amount || 0));
  assert.deepEqual(rows.map(c => c.id).sort(), cos.filter((c, i) => tracked[i] && c.metro === key && (eq.get(i) || 0) >= 1e7).map(c => c.id).sort()); assert.ok(rows.length > 20);
});
test('a step of one quarter is quick enough to play', () => {
  const m = moments().filter(Boolean); at(m[0]); const ts = m.slice(1).map(k => { const t = performance.now(); at(k); return performance.now() - t; }).sort((a, b) => a - b); assert.ok(ts[ts.length >> 1] < 16, `median ${ts[ts.length >> 1].toFixed(1)} ms`); console.log(`# step ms median ${ts[ts.length >> 1].toFixed(1)}, slowest ${ts.at(-1).toFixed(1)}`);
});
