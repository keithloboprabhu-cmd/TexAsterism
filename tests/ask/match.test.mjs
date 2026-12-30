// Investor match, counted again from core.json by separate code.
import test from 'node:test';
import assert from 'node:assert/strict';
import { as_of, core, table } from './raw.mjs';
const C = await import('../../site/js/core.js'); await C.load();
const M = await import('../../site/js/match.js'), V = (await import('../../site/js/ask.js')).vocabulary(C.D);
const cos = table('companies'), rounds = table('rounds'), invs = table('investors'), ik = core.industries.map(i => i.key), mk = core.metros.map(m => m.key);
// who was in rounds like this, straight from the rows: investor id -> { startups, latest }
function count({ metro, ind, stage, lo = 0, hi = Infinity }) {
  const out = {}; let unnamed = 0;
  for (const r of rounds) {
    const c = cos[r.c]; if (r.kind !== 'equity' || c.label > 1 || !r.date || r.date > as_of) continue;
    if (metro && mk[c.metro] !== metro) continue; if (ind && !c.inds.map(i => ik[i]).includes(ind)) continue; if (stage && r.stage !== stage) continue;
    if ((lo || hi !== Infinity) && !(r.amount >= lo && r.amount <= hi && r.amount)) continue;
    if (!r.investors.length) unnamed++; for (const i of r.investors) { const o = out[invs[i].id] ||= { s: new Set(), d: '' }; o.s.add(c.id); if (r.date > o.d) o.d = r.date; }
  } return { out, unnamed };
}
test('the same investors, startups, dates and unnamed rounds as a second count', () => {
  for (const [metro, ind, stage, ask] of [['houston', 'energy-climate', 'seed', 5e6], ['austin', 'ai-software', 'series-a', 1e7], ['dfw', 'health-bio', null, 2e7], ['austin', null, 'seed', null], [null, 'space', null, null]]) {
    const w = {}; if (metro) w.metros = [metro]; if (ind) w.inds = [ind]; if (stage) w.stages = [stage]; if (ask) w.size = M.band(ask);
    const got = M.match(w), want = count({ metro, ind, stage, lo: ask ? ask / 2 : 0, hi: ask ? ask * 2 : Infinity });
    assert.ok(got.rows.length > 0); assert.deepEqual(got.rows.map(h => h.v.id).sort(), Object.keys(want.out).sort()); assert.equal(got.unnamed.length, want.unnamed);
    for (const h of got.rows) { assert.deepEqual(new Set(h.cos.map(x => x[0].id)), want.out[h.v.id].s); assert.equal(h.last, want.out[h.v.id].d); }
    for (let i = 1; i < got.rows.length; i++) { const a = got.rows[i - 1], b = got.rows[i]; assert.ok(a.cos.length > b.cos.length || (a.cos.length === b.cos.length && a.last >= b.last), 'not in the printed order'); }
    const late = M.match(w, 'recent').rows; for (let i = 1; i < late.length; i++) assert.ok(late[i - 1].last >= late[i].last);
  }
});
test('no debt, no unstated kind and no unconfirmed startup puts an investor in', () => { for (const h of M.match({ metros: ['austin'] }).rows) for (const r of h.rounds) assert.ok(r.kind === 'equity' && r.co.label < 2 && r.investors.includes(h.v.i)); });
test('plain words become a metro, an industry, a stage and a size', () => {
  const r = t => M.readWant(t, V);
  assert.deepEqual(r('We are a Houston energy startup raising a $5M seed round').want, { metros: ['houston'], inds: ['energy-climate'], stages: ['seed'], size: { min: 2.5e6, max: 1e7, ask: 5e6 } });
  assert.deepEqual(r('Seed round for a defense startup, $4M to $6M, Austin or Dallas').want.size, { min: 4e6, max: 6e6 }); assert.deepEqual(r('Seed round for a defense startup, $4M to $6M, Austin or Dallas').want.metros, ['austin', 'dfw']);
  assert.ok(M.empty(r('I need money').want)); assert.equal(r('medical device company in San Antonio, seed').want.words, 'device'); assert.deepEqual(r('Houston industrial heat seed').want, { metros: ['houston'], words: 'industrial heat', stages: ['seed'] }); assert.ok(r('profitable Houston seed').unread.includes('profitable')); assert.deepEqual(r('Round Rock robotics seed').want.metros, ['austin']);
});
test('an answer survives its address', () => { for (const w of [{ metros: ['houston', 'dfw'], inds: ['space'], stages: ['seed'], size: M.band(3e6) }, { size: { min: 4e6, max: 6e6 } }, { stages: ['series-a'], date: { from: '2023-01-01' } }, { words: 'industrial heat', stages: ['seed'] }]) assert.deepEqual(M.readParams(new URLSearchParams(M.wantParams(w))), w); assert.ok(M.empty(M.readParams(new URLSearchParams('metro=nope&stage=unstated&size=x')))); });
