// Plain words that are no metro, industry or stage look into what the startups say they do.
import test from 'node:test'; import assert from 'node:assert/strict';
import * as K from '../../site/js/core.js'; import './raw.mjs'; import { parse, apply, withWords, vocabulary } from '../../site/js/ask.js';
await K.load(); const D = K.D, V = vocabulary(D), ask = t => withWords(parse(t, V), D);

test('a word from a description becomes a filter, and only startups that say it are shown', () => {
  const p = ask('Houston geothermal startups'); assert.equal(p.filters.words, 'geothermal'); assert.deepEqual(p.unread, []);
  const got = apply(p, D); assert.ok(got.length > 0); assert.ok(got.every(c => K.metroName(c.metroKey) === 'Houston' && c.label < 2));
});
test('words that ask for a judgment stay unread', () => { for (const t of ['best Houston startups', 'profitable Austin startups', 'women founders in Dallas']) assert.equal(ask(t).filters.words, undefined, t); });
test('a word no startup uses stays unread', () => { const p = ask('Austin zzyzxqv startups'); assert.equal(p.filters.words, undefined); assert.ok(p.unread.length); });
