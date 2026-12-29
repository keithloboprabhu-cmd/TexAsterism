// Paths, walked again from core.json by separate code.
import test from 'node:test';
import assert from 'node:assert/strict';
import { as_of, table } from './raw.mjs';
const C = await import('../../site/js/core.js'); await C.load(); const { D } = C;
const P = await import('../../site/js/path.js');
const cos = table('companies'), rounds = table('rounds').filter(r => cos[r.c].label < 2 && r.kind !== 'grant' && r.investors.length && !(r.date > as_of));
// who has shared a round with whom, as a plain list of neighbours
const friends = new Map(); for (const r of rounds) for (const a of r.investors) { const s = friends.get(a) || friends.set(a, new Set()).get(a); for (const b of r.investors) if (a !== b) s.add(b); }
function hops(from, to) { const goal = new Set(to); let edge = new Set(from), seen = new Set(from), n = 0; while (edge.size) { for (const x of edge) if (goal.has(x)) return n; const next = new Set(); for (const x of edge) for (const y of friends.get(x) || []) if (!seen.has(y)) { seen.add(y); next.add(y); } edge = next; n++; } return null; }
const inv = i => ({ kind: 'investor', x: D.investors[i] }), co = c => ({ kind: 'startup', x: D.companies[c] }), of = c => [...new Set(rounds.filter(r => r.c === c).flatMap(r => r.investors))];
let seed = 11; const pick = a => a[(seed = seed * 48271 % 2147483647) % a.length];
function sound(p, a, b) {
  assert.equal(P.keyOf(p.steps[0].from), P.keyOf(a)); assert.equal(P.keyOf(p.steps.at(-1).to), P.keyOf(b));
  p.steps.forEach((s, i) => { if (i) assert.equal(P.keyOf(s.from), P.keyOf(p.steps[i - 1].to)); for (const e of [s.from, s.to]) assert.ok(e.kind === 'investor' ? s.r.investors.includes(e.x.i) : s.r.co === e.x, 'a step rests on a round that does not name its end'); assert.ok(s.r.co.label < 2); });
}
test('200 pairs of investors: the same length as a second walk, and every step rests on a round naming both', () => {
  const ids = [...friends.keys()]; let none = 0, long = 0;
  for (let k = 0; k < 200; k++) { const a = pick(ids), b = pick(ids); if (a === b) continue; const want = hops([a], [b]), p = P.shortest(inv(a), inv(b)); if (want === null) { assert.equal(p, null); none++; continue; } assert.equal(p.steps.length, want); if (want > 2) long++; sound(p, inv(a), inv(b)); }
  assert.ok(none > 5 && long > 5);
});
test('startups at either end count their own round as a step, and are never passed through', () => {
  const ids = [...new Set(rounds.map(r => r.c))];
  for (let k = 0; k < 120; k++) {
    const a = pick(ids), b = pick(ids), v = pick([...friends.keys()]); if (a === b) continue;
    const h = hops(of(a), of(b)), p = P.shortest(co(a), co(b)); if (h === null) assert.equal(p, null); else { assert.equal(p.steps.length, h + 2); sound(p, co(a), co(b)); assert.ok(p.steps.slice(1).every(s => s.from.kind === 'investor')); }
    const h2 = hops(of(a), [v]), q = P.shortest(co(a), inv(v)); if (h2 === null) assert.equal(q, null); else { assert.equal(q.steps.length, h2 + 1); sound(q, co(a), inv(v)); }
  }
});
test('of equally short chains of two rounds, the one whose oldest round is most recent', () => {
  let n = 0; const by = i => rounds.filter(r => r.investors.includes(i));
  for (const [a, fs] of friends) { if (n >= 40) break; const b = [...fs].flatMap(f => [...friends.get(f)]).find(x => x !== a && !fs.has(x)); if (b == null) continue; let best = ''; for (const r of by(a)) for (const s of by(b)) if (r.investors.some(i => s.investors.includes(i))) { const old = [r.date || '0', s.date || '0'].sort()[0]; if (old > best) best = old; } const p = P.shortest(inv(a), inv(b)); assert.equal(p.steps.length, 2); assert.equal(p.steps.map(s => s.r.date || '0').sort()[0], best); n++; } assert.equal(n, 40);
});
test('nothing leads to an investor that no round names, or from a thing to itself', () => { const lone = D.investors.find(v => !friends.has(v.i)); assert.equal(P.shortest(inv(lone.i), inv([...friends.keys()][0])), null); assert.equal(P.shortest(inv(0), inv(0)), null); });
test('typed paths and addresses', () => {
  const names = t => P.readPath(t)?.map(P.keyOf); assert.deepEqual(names('path from LiveOak Ventures to 8VC'), ['investor:liveoak-ventures', 'investor:8vc']); assert.deepEqual(names('LiveOak Ventures to Saronic'), ['investor:liveoak-ventures', 'startup:saronic']); assert.deepEqual(names('path between liveoak and saronic'), ['investor:liveoak-ventures', 'startup:saronic']);
  for (const t of ['Houston to Austin', 'moved to Texas', 'startups backed by LiveOak Ventures and Silverton Partners', 'capital flow', 'zzqx to blorp']) assert.equal(names(t), undefined, t);
  assert.equal(P.keyOf(P.readEnd('startup:capital-factory')), 'startup:capital-factory'); assert.equal(P.keyOf(P.readEnd('8vc')), 'investor:8vc'); assert.equal(P.readEnd('nobody-here'), null);
});
