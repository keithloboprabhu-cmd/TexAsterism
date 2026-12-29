// Fund filings and program outcomes, counted again from core.json by separate code.
import test from 'node:test';
import assert from 'node:assert/strict';
import { as_of, core, table } from './raw.mjs';
const C = await import('../../site/js/core.js'); await C.load();
const F = await import('../../site/js/fundlist.js'), P = await import('../../site/js/cohorts.js');
const funds = table('funds'), cos = table('companies'), rounds = table('rounds'), mem = table('memberships');

test('first or later is read from the number in the name, and only from that', () => {
  const said = { 'Mercury Fund V-B, L.P.': 5, 'WSC Fund 10, LP': 10, 'Goldcrest Capital, LP': null, 'Fund 1 S2023SM, LP': 1, 'S3 Ventures Fund VIII, L.P.': 8, '3:10 Capital WPF III, LLC': 3, 'Gigafund 0.16, LP': null, 'Space Fund Two, LP': 2, 'Rice One Giant Leap Fund I, LP': 1, 'Anvil One USA LLC': null, 'TX APPTOPIA 2020 I LLC': 1, 'Capital Factory Partners 2019, L.P.': null, 'EnCap Energy Capital Fund XIII-B, L.P.': 13, 'Ironspring Venture Fund I-HM-B, LP': 1, 'Uma Ventures IV-I LLC': 4, 'Mucker B LLC': null, 'I Squared Capital, LP': null, 'Wings of Mercury XX LP': 20 };
  for (const [n, v] of Object.entries(said)) assert.equal(F.number(n), v, n); assert.deepEqual(['Fund I, LP', 'Fund II, LP', 'Growth Fund, LP'].map(name => F.turn({ name })), ['first', 'later', 'unstated']);
  for (const n of ['OPENLIGHT A SERIES OF VUVP FUND LLC', '8VC ANSF SPV I, LLC', 'EnCap Parliament Co-Invest B, L.P.', 'BROADVAIL FUND III SIDECAR I, L.P.']) assert.ok(F.single(n), n); assert.ok(!F.single('Silverton Partners V, L.P.'));
});
test('every filing of a period is in exactly one group', () => {
  const end = funds.map(f => f.date).sort().at(-1); assert.equal(F.lastFiling(), end);
  for (const y of ['last', 2016, 2021, 2026]) { const r = F.radar({ period: y }), want = funds.filter(f => y === 'last' ? f.date <= end && f.date > `${end.slice(0, 4) - 1}${end.slice(4)}` : f.date.startsWith(String(y))); assert.equal(r.funds.length + r.singles.length, want.length); assert.equal(r.first.length + r.later.length + r.unstated.length, r.funds.length); assert.ok(r.funds.every((f, i) => !i || r.funds[i - 1].date >= f.date)); }
  const a = core.metros.reduce((n, m) => n + F.radar({ period: 2021, metro: m.key }).funds.length, 0); assert.ok(a <= F.radar({ period: 2021 }).funds.length && a > 0);
});
test('earlier filings share the name up to the number and are earlier', () => { const f = C.D.funds.find(x => /^S3 VENTURES FUND VII/i.test(x.name)), e = F.earlier(f); assert.ok(e.length); for (const x of e) assert.ok(x.date < f.date && /^s3 ventures/i.test(x.name)); });
test('program members and raises, for every time allowed', () => {
  const end = +as_of.slice(0, 4) - 1;
  for (const years of [1, 2, 3, 5]) for (const o of P.outcomes(years)) {
    const first = {}; for (const m of mem) if (m.program === o.key) { first[m.c] ??= null; if (m.year && (first[m.c] === null || m.year < first[m.c])) first[m.c] = m.year; }
    const all = Object.entries(first), base = all.filter(([, y]) => y !== null && y >= 2009 && y + years <= end), hit = base.filter(([c, y]) => rounds.some(r => r.c === +c && r.kind === 'equity' && r.date && +r.date.slice(0, 4) >= y + 1 && +r.date.slice(0, 4) <= y + years));
    assert.equal(o.members.length, all.length, o.key); assert.equal(o.judged.length, base.length, o.key); assert.equal(o.raised.length, hit.length, o.key); assert.equal(o.judged.length + o.recent.length + o.undated.length + o.early.length, all.length, o.key);
  }
});
test('unconfirmed members stay in the base: leaving them out would flatter a program', () => { const o = P.outcomes(3)[0]; assert.ok(o.judged.some(h => h.c.label === 2)); assert.ok(o.judged.length > o.judged.filter(h => h.c.label < 2).length); });
test('a raise in the cohort year is not counted as after it', () => { for (const o of P.outcomes(2)) for (const h of o.raised) assert.ok(h.r.year > h.y && h.r.year <= h.y + 2); assert.ok(cos.length > 0); });
