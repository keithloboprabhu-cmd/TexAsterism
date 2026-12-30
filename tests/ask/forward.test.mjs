// Old addresses of joined records lead to the record they were joined to.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { core } from './raw.mjs';
const moved = JSON.parse(readFileSync(new URL('../../site/data/moved.json', import.meta.url)));
const has = { startup: new Set(core.companies.rows.map(r => r[0])), investor: new Set(core.investors.rows.map(r => r[0])) };
const D = { byId: has.startup, invById: has.investor }; let asked = 0;
globalThis.fetch = async () => { asked++; return { ok: true, json: async () => moved }; };
const { forward, missing, renew } = await import('../../site/js/forward.js');
const [oldCo, newCo] = Object.entries(moved.startup)[0], [oldInv, newInv] = Object.entries(moved.investor)[0], co = [...has.startup][5], inv = [...has.investor][5];

test('every old address leads to a record that is here, and none hides one', () => {
  for (const k of ['startup', 'investor']) { assert.ok(Object.keys(moved[k]).length > 10, k); for (const [a, b] of Object.entries(moved[k])) { assert.ok(!has[k].has(a), a); assert.ok(has[k].has(b), b); } }
});
test('an address that names records that are here asks for nothing', async () => {
  for (const h of ['', '#/explore', `#/startup/${co}`, `#/investor/${inv}`, `#/compare/${inv},${[...has.investor][9]}`, `#/path/investor:${inv},startup:${co}`, `#/explore?a.backed=${inv}&a.metro=austin&lens=table`, `#/watch?s=${co}&i=${inv}&since=2026-11-25`, '#/insights/again.texas']) assert.equal(await forward(D, h), null, h);
  assert.equal(asked, 0);
});
test('an old address is rewritten in place', async () => {
  assert.equal(await forward(D, `#/startup/${oldCo}`), `#/startup/${newCo}`); assert.equal(await forward(D, `#/investor/${oldInv}?rec=a`), `#/investor/${newInv}?rec=a`);
  assert.equal(await forward(D, `#/compare/${oldInv},${inv}`), `#/compare/${newInv},${inv}`); assert.equal(await forward(D, `#/path/investor:${oldInv},startup:${oldCo}`), `#/path/investor:${newInv},startup:${newCo}`);
  assert.equal(await forward(D, `#/explore?a.backed=${oldInv}`), `#/explore?a.backed=${newInv}`); assert.equal(await forward(D, `#/watch?s=${co}|${oldCo}`), `#/watch?s=${co}|${newCo}`);
  assert.equal(await forward(D, '#/startup/never-was-here'), null); assert.equal(asked, 1); assert.deepEqual(missing(D, `#/startup/${oldCo}-x`).map(x => x[1]), [`${oldCo}-x`]);
});
test('a starred list follows its records and keeps each once', async () => {
  const a = { k: 'startup', id: oldCo, base: null }, b = { k: 'startup', id: newCo, base: null }, c = { k: 'investor', id: inv };
  assert.equal(await renew(D, [b, c]), null); assert.deepEqual((await renew(D, [a, c])).map(x => x.id), [newCo, inv]); assert.deepEqual((await renew(D, [b, a])).map(x => x.id), [newCo]);
});
