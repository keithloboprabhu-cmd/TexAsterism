// The front door's own rules: which findings make a night, where a star stands, and that the sentence says the request.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
globalThis.document = { documentElement: {} };
const read = n => JSON.parse(readFileSync(new URL(`../../site/data/${n}.json`, import.meta.url)));
globalThis.fetch = async u => ({ json: async () => read(u.replace(/^data\/|\.json$/g, '')) });
const { SKY, choose, layout, loadSky, lv, topV } = await import('../../site/js/sky.js');
const { ORDER, sentence } = await import('../../site/js/request.js');
await loadSky();

test('a night has three to five findings, one from each family, and as few as there are', () => {
  const list = read('insights').insights, night = choose(list);
  assert.ok(night.length >= Math.min(3, list.length) && night.length <= 5);
  if (new Set(list.map(x => x.family)).size >= night.length) assert.equal(new Set(night.map(x => x.family)).size, night.length);
  assert.deepEqual(choose([]), []); assert.equal(choose(list.slice(0, 1)).length, 1);
  const one = [1, 2, 3, 4, 5, 6].map(id => ({ id, family: 'a' })); assert.equal(choose(one).length, 3);
});
test('every star stands on the chart, and metros keep their order from west to east', () => {
  const L = layout(.7); for (let i = 1; i < L.cols.length; i++) { assert.ok(L.cols[i].x > L.cols[i - 1].x); assert.ok(L.cols[i].m.lon >= L.cols[i - 1].m.lon); }
  for (const s of SKY.stars) { const u = L.u(s); assert.ok(u > -.02 && u < 1.02, `${s.name} at ${u}`); assert.ok(lv(s.eq) <= topV()); }
});
test('more equity is never lower, and more recent is never dimmer', () => {
  const by = [...SKY.stars].sort((a, b) => a.eq - b.eq); for (let i = 1; i < by.length; i++) assert.ok(lv(by[i].eq) >= lv(by[i - 1].eq));
  const at = [...SKY.stars].filter(s => s.last).sort((a, b) => a.last - b.last); for (let i = 1; i < at.length; i++) assert.ok(at[i].b >= at[i - 1].b - 1e-9);
});
test('the sentence has one part for every condition, and each part adds only itself', () => {
  const V = { names: { metros: { houston: 'Houston' }, inds: { space: 'Space' }, stages: {}, investors: { x: 'X Fund' }, regions: {}, cities: {} } };
  const f = { subject: 'startups', metros: ['houston'], inds: ['space'], raised: { over: 5e6 }, date: { from: '2024-01-01' }, backed: ['x'] }, parts = sentence(f, V);
  assert.equal(parts.map(p => p.text).join(' '), 'Startups in Houston in Space raised over $5M since 2024 backed by X Fund');
  assert.deepEqual(parts.at(-1).f, f); parts.slice(1).forEach((p, i) => assert.equal(Object.keys(p.f).length, Object.keys(parts[i].f).length + 1));
  assert.ok(Object.keys(f).filter(k => k !== 'subject').every(k => ORDER.includes(k)));
});
