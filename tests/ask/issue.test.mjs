// The weekly issue, counted again from core.json, and said in words. Run with the other node tests.
import test from 'node:test';
import assert from 'node:assert/strict';
import { read, table } from './raw.mjs';
import { change, issueOf, loadIndex, loadIssue, parts, shift, span, text } from '../../site/js/issue.js';

const src = [['news', 'https://news.test/a', 1]], base = { co: 'acme', name: 'Acme', city: 'Austin', ind: 'fintech', date: '2026-03-03', kind: 'equity', stage: '', lead: [], inv: [], src };
const issue = (x = {}) => ({ issue: '2026-03-09', from: '2026-03-02', to: '2026-03-08', set: '2026-03-10', back: false, formd_through: '2026-03-01', quiet: false, rounds: [], exits: [], funds: [], first: [], awards: [], since: [], ...x });
const file = { as_of: '2026-04-01', investors: { v: 'V Capital', w: 'W Partners' } };

test('any day leads to the issue that covers it, and a Monday is the date of an issue', () => {
  assert.equal(issueOf('2026-03-03'), '2026-03-09'); assert.equal(issueOf('2026-03-08'), '2026-03-09'); assert.equal(issueOf('2026-03-09'), '2026-03-09'); assert.equal(issueOf('2026-12-30'), '2027-01-04');
});
test('a span of days is said once', () => {
  assert.equal(span('2026-12-21', '2026-12-27'), 'December 21 to 27, 2026'); assert.equal(span('2026-06-29', '2026-07-05'), 'June 29 to July 5, 2026'); assert.equal(span('2025-12-29', '2026-01-04'), 'December 29, 2025 to January 4, 2026');
});
test('equity, loans and rounds of unstated kind are never added together', () => {
  const p = parts(issue({ rounds: [{ ...base, amount: 2e6 }, { ...base, amount: 3e6, kind: 'debt' }, { ...base, amount: 5e6, kind: 'undisclosed' }, { ...base, amount: 7e6, kind: 'mixed' }, { ...base, amount: null }] }), file);
  assert.equal(p.equity, 2e6); assert.equal(p.unstated, 12e6); assert.equal(p.raised.length, 4); assert.deepEqual(p.other.map(r => r.kind), ['debt']);
});
test('the text carries each record with its amount, investors, date and source', () => {
  const t = text(parts(issue({ quiet: true, rounds: [{ ...base, amount: 2e6, stage: 'series-a', lead: ['v'], inv: ['w'] }, { ...base, name: 'Bolt', amount: null }] }), file), 'https://x.test/#/issues/2026-03-09');
  assert.match(t, /^Texas startups, March 2 to 8, 2026\n/); assert.doesNotMatch(t, /quiet week/); assert.match(t, /- Acme \(Austin\), \$2M, Series A, led by V Capital, with W Partners, Mar 3\n {2}https:\/\/news\.test\/a/); assert.match(t, /- Bolt \(Austin\), amount not stated, Mar 3/); assert.match(t, /SEC filings read through March 1, 2026/); assert.ok(t.endsWith('#/issues/2026-03-09')); assert.doesNotMatch(t, /<|undefined|null|NaN/);
});
test('what changed since is said on its own', () => {
  const a = { ...base, amount: 1e6 };
  assert.equal(change({ how: ['amount'], old: a, new: { ...a, amount: 4e6 } }), '$1M → $4M'); assert.equal(change({ how: ['kind'], old: a, new: { ...a, kind: 'undisclosed' } }), 'equity → kind not stated'); assert.equal(change({ how: ['gone'], old: a, new: null }), 'no longer on record'); assert.equal(change({ how: ['date'], old: a, new: { ...a, date: '2026-02-20' } }), 'Mar 3 → February 20, 2026');
});
const plain = s => s.toLowerCase().replace(/[^a-z0-9]/g, '');       // an issue keeps the spelling of the day it was set
test('every issue on the site agrees with core.json and with the index', async () => {
  const cos = table('companies'), key = (c, d, a, k) => [c, d, a, k].join('|'), have = new Set(table('rounds').map(r => key(cos[r.c].id, r.date, r.amount, r.kind))), names = new Map(cos.map(c => [c.id, c.name])), IX = await loadIndex(); let n = 0;
  for (const r of IX.rows) {
    const p = await loadIssue(r.issue); assert.equal(p.raised.length, r.rounds, r.issue); assert.equal(Math.round(p.equity), r.equity); assert.equal(p.exits.length, r.exits); assert.equal(p.funds.length, r.funds); assert.equal(p.from, shift(r.issue, -7)); assert.equal(p.to, shift(r.issue, -1)); assert.doesNotMatch(text(p, 'x'), /undefined|NaN|null/);
    if (!p.since.length) for (const x of p.rounds) { assert.ok(have.has(key(x.co, x.date, x.amount, x.kind)), `${r.issue} ${x.co}`); assert.equal(plain(x.name), plain(names.get(x.co))); n++; }
  }
  assert.ok(n > 300, String(n)); assert.equal(IX.as_of, read('core').meta.as_of);
});
