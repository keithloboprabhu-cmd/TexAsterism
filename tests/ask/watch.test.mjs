// The watchlist: what counts as new is worked out again from core.json by separate code.
import test from 'node:test';
import assert from 'node:assert/strict';
import { as_of, table } from './raw.mjs';
let box = {}, no = false; globalThis.localStorage = { getItem: k => { if (no) throw new Error('refused'); return box[k] ?? null; }, setItem: (k, v) => { if (no) throw new Error('refused'); box[k] = v; }, removeItem: k => { delete box[k]; } };
const C = await import('../../site/js/core.js'); await C.load(); const { D } = C;
const S = await import('../../site/js/star.js'), W = await import('../../site/js/watch.js');
const cos = table('companies'), rounds = table('rounds'), grants = table('grants'), exits = table('exits'), links = table('links'), invs = table('investors');
const before = (y => `${y}${as_of.slice(4)}`)(+as_of.slice(0, 4) - 1);

test('a list with only a date shows the facts dated after it, as many as the raw rows hold', () => {
  let some = 0;
  for (const c of cos.slice(0, 1500)) { const i = cos.indexOf(c), late = r => r.c === i && r.date && r.date > before && r.date <= as_of, keys = new Set([...rounds.filter(late).map(r => `r${r.date}|${r.amount}|${r.kind}`), ...grants.filter(late).map(g => `g${g.date}|${g.amount}|${g.agency}`), ...exits.filter(late).map(x => `x${x.type}|${x.date}`)]); const got = W.changes({ k: 'startup', id: c.id, base: { d: before } }); assert.equal(new Set(got.map(f => f.key)).size, keys.size, c.name); if (keys.size) some++; }
  assert.ok(some > 50);
});
test('an investor’s new rounds are the tracked ones that name it', () => { for (const [i, v] of [...invs.entries()].filter(([, v]) => v.n_tx > 25)) { const want = rounds.filter(r => r.investors.includes(i) && cos[r.c].label < 2 && r.date > before && r.date <= as_of).length; assert.equal(W.changes({ k: 'investor', id: v.id, base: { d: before } }).length, want, v.name); } });
test('a fact that arrives late shows as new, whatever its date; its investors are not said twice', () => {
  const c = D.companies.find(x => x.label < 2 && x.rounds.filter(r => r.date && r.investors.length).length > 2), r = [...c.rounds].filter(x => x.investors.length && x.date).sort((a, b) => a.date.localeCompare(b.date))[0], all = W.facts('startup', c.id), key = all.find(f => f.date === r.date && f.inv).key;
  const got = W.changes({ k: 'startup', id: c.id, base: { d: '2026-01-01', f: all.filter(f => f.key !== key && !(f.link && r.investors.some(i => D.investors[i].id === f.link))).map(f => f.key) } }); assert.equal(got.length, 1); assert.equal(got[0].date, r.date); assert.deepEqual(W.changes({ k: 'startup', id: c.id, base: { d: '2026-01-01', f: all.map(f => f.key) } }), []);
});
test('the base moves only when the data does', () => {
  W.add([{ k: 'startup', id: 'saronic' }, { k: 'investor', id: 'liveoak-ventures' }, { k: 'startup', id: 'saronic' }, { k: 'startup', id: 'no-such-thing' }]); assert.equal(S.load().length, 2); assert.deepEqual(W.current().map(x => x.base), [null, null]); assert.ok(box['asterism-watch'].length > 20);
  const l = S.load().map(x => ({ ...x, now: { d: '2026-01-01', f: x.now.f.slice(3) } })); S.save(l); const moved = W.current(); assert.ok(moved.every(x => x.base.d === '2026-01-01' && x.now.d === as_of)); assert.ok(W.changes(moved[0]).length > 0); assert.deepEqual(W.current(), moved); S.drop('startup', 'saronic'); assert.equal(S.has('startup', 'saronic'), false);
});
test('the link carries names and a date, and a refused store still holds the list', () => {
  const q = new URLSearchParams(W.toLink([{ k: 'startup', id: 'saronic' }, { k: 'investor', id: '8vc' }]).split('?')[1]); assert.equal(q.get('since'), as_of); assert.deepEqual(W.fromLink(q), [{ k: 'startup', id: 'saronic', base: null }, { k: 'investor', id: '8vc', base: null }]); q.set('since', '2026-02-03'); assert.deepEqual(W.fromLink(q)[0].base, { d: '2026-02-03' }); assert.equal(W.fromLink(new URLSearchParams('')), null);
  no = true; assert.equal(S.kept(), false); assert.equal(W.add([{ k: 'startup', id: 'saronic' }]), false); assert.ok(S.has('startup', 'saronic')); no = false; assert.equal(S.kept(), true);
});
