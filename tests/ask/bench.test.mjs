// Round benchmarks, counted again from core.json by separate code.
import test from 'node:test';
import assert from 'node:assert/strict';
import { as_of, core, table } from './raw.mjs';
const C = await import('../../site/js/core.js'); await C.load();
const B = await import('../../site/js/bench.js');
const cos = table('companies'), rounds = table('rounds'), inds = core.industries.map(i => i.key);
const mine = (stage, ind, y0, y1) => { const out = []; for (const r of rounds) { const c = cos[r.c]; if (r.kind !== 'equity' || !r.amount || !r.date || r.date > as_of || c.label > 1 || r.stage !== stage) continue; const y = Number(r.date.slice(0, 4)); if (y < y0 || y > y1) continue; if (ind && !c.inds.includes(inds.indexOf(ind))) continue; out.push(r.amount); } return out.sort((a, b) => a - b); };
// a median the long way: the middle one, or halfway between the two in the middle
const mid = v => v.length % 2 ? v[(v.length - 1) / 2] : (v[v.length / 2 - 1] + v[v.length / 2]) / 2;

test('count, median and middle half of every stage, industry and three-year period', () => {
  let n = 0, full = 0;
  for (const s of [...new Set(rounds.map(r => r.stage))].map(key => ({ key }))) for (const ind of [null, ...inds]) for (const y of [2015, 2019, 2022, 2025]) {
    if ([null, 'unstated', 'other'].includes(s.key)) continue;
    const want = mine(s.key, ind, y - 1, y + 1), got = B.sizes(B.pool({ stage: s.key, ind: ind || 'any', from: `${y - 1}-01-01`, to: `${y + 1}-12-31` })); n++;
    assert.equal(got.n, want.length, `${s.key} ${ind} ${y}`); if (!want.length) continue;
    assert.ok(Math.abs(got.median - mid(want)) < 1e-6);
    const below = want.filter(a => a < got.q1).length, above = want.filter(a => a > got.q3).length;       // a quarter on either side, to within one round
    assert.ok(below < want.length / 4 + 1 && above < want.length / 4 + 1 && want.filter(a => a <= got.q1 + 1e-6).length >= want.length / 4 - 1 && want.filter(a => a >= got.q3 - 1e-6).length >= want.length / 4 - 1 && got.q1 <= got.median && got.median <= got.q3);
    if (want.length >= 20) full++;
  }
  assert.ok(n > 300 && full > 20, `${full} of ${n} groups could be compared`);
});
test('quantiles of made-up sizes', () => { assert.equal(B.quantile([1, 2, 3, 4, 5], .5), 3); assert.equal(B.quantile([1, 2, 3, 4], .5), 2.5); assert.equal(B.quantile([10, 20, 30, 40, 50], .25), 20); assert.equal(B.quantile([7], .75), 7); });
test('only equity of tracked startups with a stated stage is ever compared', () => {
  for (const r of C.D.rounds.filter(B.fits)) assert.ok(r.kind === 'equity' && r.co.label < 2 && r.amount > 0 && r.date <= as_of && !['unstated', 'other', null, undefined].includes(r.stage));
  for (const kind of ['debt', 'mixed', 'undisclosed', 'grant']) assert.ok(!B.fits({ kind, amount: 5, date: '2024-01-01', stage: 'seed', co: { label: 0 } }), kind);
  assert.ok(!B.fits({ kind: 'equity', amount: 5, date: '2024-01-01', stage: 'seed', co: { label: 2 } })); assert.ok(!B.fits({ kind: 'equity', amount: 5, date: '2024-01-01', stage: 'unstated', co: { label: 0 } }));
});
test('a round is never compared with itself, and under 20 it is not placed', () => {
  let few = 0, many = 0; const btn = (k, t) => `<b data-k="${k}">${t}</b>`;
  for (const c of C.D.companies) for (const [i, x] of B.benches(c).entries()) {
    assert.ok(!x.s.rows.includes(x.r)); const want = mine(x.g.stage, x.g.ind === 'any' ? null : x.g.ind, x.r.year - 1, x.r.year + 1); assert.equal(x.s.n, want.length - 1);
    const html = B.benchHtml(c, btn, 640); x.s.n < 20 ? few++ : many++;
    if (x.s.n < 20) assert.ok(!html.includes(`data-k="${i}.median"`)); else { const [, items] = B.benchOpen(c, `${i}.all`); assert.equal(items.length, x.s.n); assert.equal(B.benchOpen(c, `${i}.under`)[1].length, want.filter(a => a < x.r.amount).length); }
  }
  assert.ok(few && many);
});
test('a group survives its address, and a broken one is refused', () => {
  const g = { stage: 'series-a', ind: 'any', from: '2023-01-01', to: '2025-12-31' }; assert.deepEqual(B.readGroup(B.groupKey(g)), g);
  for (const s of ['', 'unstated.any.2023-01-01.2025-12-31', 'seed.nope.2023-01-01.2025-12-31', 'seed.any.2025-01-01.2023-12-31', 'seed.any.x.y']) assert.equal(B.readGroup(s), null);
});

test('a startup that left Texas is shown and never counted', () => {
  const raw = JSON.parse(readFileSync(new URL('../../site/data/core.json', import.meta.url))), at = Object.fromEntries(raw.companies.cols.map((k, i) => [k, i])), out = raw.statuses.indexOf('moved_out'), rows = raw.companies.rows;
  assert.equal(raw.labels[3], 'LEFT_TEXAS');
  assert.ok(rows.some(r => r[at.label] === 3));
  assert.deepEqual(rows.filter(r => r[at.label] < 2 && (r[at.status] === out || r[at.moved_out])).map(r => r[at.id]), []);
});
