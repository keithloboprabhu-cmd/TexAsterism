// The Insights page's own sums: each list adds up, a choice only ever narrows, and no round is counted in both years.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const read = n => JSON.parse(readFileSync(new URL(`../../site/data/${n}.json`, import.meta.url)));
globalThis.fetch = async u => ({ ok: true, json: async () => read(u.replace(/^data\/|\.json$/g, '')) });
const { D, load } = await import('../../site/js/core.js');
const { LISTS, active, lists, money, newcomers } = await import('../../site/js/intel.js');
await load();
const INS = read('insights'), all = {}, one = { metro: 'houston', ind: 'energy-climate' };

test('the two years meet, do not overlap and end with the filings', () => {
  const M = money(D, all), a = new Set(M.a); assert.equal(M.end, D.meta.formd_through); assert.ok(M.a.length && M.b.length && !M.b.some(r => a.has(r)));
  for (const r of M.a) assert.ok(r.date > M.mid && r.date <= M.end); for (const r of M.b) assert.ok(r.date > M.start && r.date <= M.mid);
  for (const r of [...M.a, ...M.b]) assert.ok(r.kind === 'equity' && r.amount > 0 && r.co.label < 2);
});
test('a startup counts in one line of each breakdown, so the lines never pass the total', () => {
  const M = money(D, all); for (const by of [M.inds, M.metros]) { assert.ok(by.length > 2); assert.ok(by.reduce((t, x) => t + x.a.length, 0) <= M.a.length); assert.ok(by.reduce((t, x) => t + x.$a, 0) <= M.$a + 1); }
});
test('a metro and an industry narrow every part', () => {
  const M = money(D, one), T = money(D, all); assert.ok(M.a.length && M.a.length < T.a.length && M.inds === null && M.metros === null); for (const r of M.a) assert.equal(r.co.metroKey, 'houston');
  lists(D, INS, one).forEach((l, i) => { const t = lists(D, INS, all)[i], has = new Set(t.rows.map(r => r.c)); assert.ok(l.rows.length <= t.rows.length && l.rows.every(r => has.has(r.c) && r.c.metroKey === 'houston')); });
});
test('with no choice made, a list holds every startup its tested finding names, once', () => {
  for (const l of lists(D, INS, all)) { const ids = new Set(l.x.sides.a.rows.map(r => r[1])); assert.equal(l.rows.length, ids.size); } assert.ok(lists(D, { insights: [] }, all).length === 0 && LISTS.length === 4);
});
test('an investor is counted once a round, and new ones come from outside Texas', () => {
  const A = active(D, all); for (const x of A.rows) { assert.equal(new Set(x.rounds).size, x.rounds.length); assert.ok(x.led <= x.rounds.length); } assert.ok(A.named <= A.rounds);
  const N = newcomers(D, INS, all); for (const x of N.rows) assert.ok(!x.v.tx); assert.equal(newcomers(D, { insights: [] }, all).rows.length, 0);
});
