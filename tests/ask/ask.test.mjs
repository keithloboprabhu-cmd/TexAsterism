// Tests for site/js/ask.js. Run: node --test tests/ask/
// Parsing is tested against a small made-up world (fixture.mjs); applying is tested against it and against
// the real site/data/core.json, where each count is checked with code that does not use ask.js.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { apply, fromParams, label, money, parse, toParams, toText, vocabulary } from '../../site/js/ask.js';
import { TODAY, world } from './fixture.mjs';

const D = world(), V = vocabulary(D);
const read = q => parse(q, V, TODAY);
const names = q => apply(read(q), D).map(r => r.name || `${r.co.name} ${r.date}`);

// request, the exact filters expected (subject is startups unless given), and every unread span word for word
const CASES = [
  // places
  ['Austin startups', { metros: ['austin'] }],
  ['startups in the city of Austin', { cities: ['Austin'] }],
  ['Austin proper startups', { cities: ['Austin'] }],
  ['greater Austin startups', { metros: ['austin'] }],
  ['DFW startups', { metros: ['dfw'] }],
  ['Dallas startups', { metros: ['dfw'] }],
  ['Fort Worth companies', { metros: ['dfw'] }],
  ['startups in the Valley', { metros: ['rgv'] }],
  ['Plano startups', { cities: ['Plano'] }],
  ['Round Rock or Plano startups', { cities: ['Round Rock', 'Plano'] }],
  ['Houston area startups', { metros: ['houston'] }],
  ['Austin and Houston startups', { metros: ['austin', 'houston'] }],
  ['startups in Marfa or the Permian', { metros: ['permian'], cities: ['Marfa'] }],
  ['Texas startups', {}],
  ['AUSTIN STARTUPS', { metros: ['austin'] }],
  // industries and their everyday words
  ['climate startups', { inds: ['energy-climate'] }],
  ['energy startups', { inds: ['energy-climate'] }],
  ['AI startups', { inds: ['ai-software'] }],
  ['biotech companies', { inds: ['health-bio'] }],
  ['fintech', { inds: ['fintech'] }],
  ['space startups', { inds: ['space'] }],
  ['chips startups', { inds: ['semiconductors'] }],
  ['AI & software or cybersecurity startups', { inds: ['ai-software', 'cybersecurity'] }],
  // amounts, in every common form
  ['startups that raised over $5M', { raised: { over: 5e6 } }],
  ['raised at least 5 million', { raised: { min: 5e6 } }],
  ['raised under 5m', { raised: { under: 5e6 } }],
  ['raised at most $500k', { raised: { max: 5e5 } }],
  ['raised between $1M and $5M', { raised: { min: 1e6, max: 5e6 } }],
  ['raised 1.2B', { raised: { min: 1.2e9, max: 1.2e9 } }],
  ['raised $5M+', { raised: { min: 5e6 } }],
  ['raised $5M or more', { raised: { min: 5e6 } }],
  ['raised $5M or less', { raised: { max: 5e6 } }],
  ['raised $5M and over $1M in awards', { awards: { over: 1e6 }, raised: { min: 5e6, max: 5e6 } }],
  ['raised over $1M, under $5M in awards', { awards: { under: 5e6 }, raised: { over: 1e6 } }],          // a comma ends a sum
  ['between $999 and $250K', { raised: { min: 999, max: 250000 } }],                                   // no shared unit: 999 is not below 250
  ['founded in 2023, through 2024', { date: { to: '2024-12-31' }, founded: { from: 2023, to: 2023 } }],    // a comma ends a range of dates
  ['raised more than $750,000', { raised: { over: 750000 } }],
  ['raised $1-5M', { raised: { min: 1e6, max: 5e6 } }],
  ['raised over five million dollars', { raised: { over: 5e6 } }],
  ['raised over 2500000', { raised: { over: 2500000 } }],
  ['raised over $1M and under $5M', { raised: { over: 1e6, under: 5e6 } }],
  ['raised >= $5M', { raised: { min: 5e6 } }],
  ['raised 5MM', { raised: { min: 5e6, max: 5e6 } }],
  ['raised $2.5m', { raised: { min: 2.5e6, max: 2.5e6 } }],
  ['raised under 1 billion', { raised: { under: 1e9 } }],
  ['up to $5M', { raised: { max: 5e6 } }],
  ['between $5M and $1M', { raised: { min: 1e6, max: 5e6 } }],
  ['total funding over $5M', { raised: { over: 5e6 } }],
  ['startups that raised', { raised: {} }],
  ['funded startups in Austin', { metros: ['austin'], raised: {} }],
  ['$10M+ rounds', { subject: 'rounds', round: { min: 1e7 } }],
  ['rounds > 5m', { subject: 'rounds', round: { over: 5e6 } }],
  ['rounds of $5M', { subject: 'rounds', round: { min: 5e6, max: 5e6 } }],
  ['rounds between 2 and 5 million', { subject: 'rounds', round: { min: 2e6, max: 5e6 } }],
  ['startups with a round over $50M', { round: { over: 5e7 } }],
  // amounts it must not guess at
  ['raised over 5', { raised: {} }, ['over 5']],
  ['raised 5 M', { raised: {} }, ['5 M']],
  ['raised five hundred thousand', { raised: {} }, ['five hundred thousand']],
  ['raised over $5', { raised: { over: 5 } }],
  // dates
  ['since 2024', { date: { from: '2024-01-01' } }],
  ['in 2023', { date: { from: '2023-01-01', to: '2023-12-31' } }],
  ['before 2020', { date: { to: '2019-12-31' } }],
  ['after 2020', { date: { from: '2021-01-01' } }],
  ['last two years', { date: { from: '2024-12-28' } }],
  ['this year', { date: { from: '2026-01-01', to: '2026-12-31' } }],
  ['last year', { date: { from: '2025-01-01', to: '2025-12-31' } }],
  ['in the last year', { date: { from: '2025-12-28' } }],
  ['since last year', { date: { from: '2025-01-01' } }],
  ['from 2020 to 2022', { date: { from: '2020-01-01', to: '2022-12-31' } }],
  ['2019-2021', { date: { from: '2019-01-01', to: '2021-12-31' } }],
  ['between 2021 and 2023', { date: { from: '2021-01-01', to: '2023-12-31' } }],
  ['since March 2024', { date: { from: '2024-03-01' } }],
  ['since March 15, 2024', { date: { from: '2024-03-15' } }],
  ['since 3/15/2024', { date: { from: '2024-03-15' } }],
  ['since 2024-03-15', { date: { from: '2024-03-15' } }],
  ['in Q1 2024', { date: { from: '2024-01-01', to: '2024-03-31' } }],
  ['in the past 6 months', { date: { from: '2026-06-28' } }],
  ['last quarter', { date: { from: '2026-07-01', to: '2026-09-30' } }],
  ['prior to 2019', { date: { to: '2018-12-31' } }],
  ['up to 2020', { date: { to: '2020-12-31' } }],
  ['rounds in the last 18 months over $5M', { subject: 'rounds', round: { over: 5e6 }, date: { from: '2025-06-28' } }],
  // founded year
  ['founded since 2020', { founded: { from: 2020 } }],
  ['founded in 2019', { founded: { from: 2019, to: 2019 } }],
  ['founded before 2018', { founded: { to: 2017 } }],
  ['founded between 2018 and 2020', { founded: { from: 2018, to: 2020 } }],
  ['startups founded by women', {}, ['founded by women']],
  // stages
  ['seed startups', { stages: ['seed'] }],
  ['series A or series B rounds', { subject: 'rounds', stages: ['series-a', 'series-b'] }],
  ['pre-seed rounds', { subject: 'rounds', stages: ['pre-seed'] }],
  ['preseed rounds', { subject: 'rounds', stages: ['pre-seed'] }],
  ['late stage rounds', { subject: 'rounds', stages: ['growth'] }],
  ['growth rounds', { subject: 'rounds', stages: ['growth'] }],
  ['Series D+ rounds', { subject: 'rounds', stages: ['series-d-plus'] }],
  ['seed-stage companies in San Antonio', { metros: ['san-antonio'], stages: ['seed'] }],
  ['startups with 50% growth', {}, ['50% growth']],
  // investors named in the request
  ['startups backed by Cedar Ridge Partners', { backed: ['cedar-ridge-partners'] }],
  ['startups backed by Cedar Ridge', { backed: ['cedar-ridge-partners'] }],
  ['backed by NPC', { backed: ['north-pier-capital'] }],
  ['funded by the Bluebonnet Angels', { backed: ['bluebonnet-angels'] }],
  ['backed by Cedar Ridge and Harbor Light Ventures', { backed: ['cedar-ridge-partners', 'harbor-light-ventures'] }],
  ['rounds led by Harbor Light Ventures', { subject: 'rounds', led: ['harbor-light-ventures'] }],
  ['backed by Lantern', {}, ['backed by Lantern']],                               // two investors answer to "Lantern"
  ['backed by Nobody Capital in Houston', { metros: ['houston'] }, ['backed by Nobody Capital']],
  ['backed by Ceder Ridge', {}, ['backed by Ceder Ridge']],
  ['startups backed by accelerators', {}, ['backed by accelerators']],
  ['backed by Cedar Ridge Partners LLC', {}, ['backed by Cedar Ridge Partners LLC']],     // a longer name is some other firm
  ['backed by Cedar Ridge startups in Austin', { metros: ['austin'], backed: ['cedar-ridge-partners'] }],
  ['backed by Cedar Ridge, Harbor Light Ventures and NPC', { backed: ['cedar-ridge-partners', 'harbor-light-ventures', 'north-pier-capital'] }],
  ['led by Cedar Ridge or NPC', { led: ['cedar-ridge-partners'] }, ['NPC']],                // "or" between investors is not applied
  ['Cedar Ridge Partners startups', {}, ['Cedar Ridge Partners']],              // a name with no "backed by" is not applied
  ['science startups in Austin', { metros: ['austin'] }, ['science']],          // "Science" is an investor here, not an industry
  // where a startup's investors are
  ['with no Texas investor', { inv: ['no-tx'] }],
  ['without a Texas investor', { inv: ['no-tx'] }],
  ['startups with rounds', { raised: {} }],                                  // a second noun with nothing attached still says something
  ['startups with deals since 2024', { raised: {}, date: { from: '2024-01-01' } }],
  ['startups with more than 3 investors in Austin', { metros: ['austin'] }, ['more than 3 investors']],
  ['startups with at least 3 rounds', {}, ['at least 3 rounds']],              // counting is not understood; the comparison is reported whole
  ['with 10 investors', { inv: ['any'] }, ['10']],
  ['with no known Texas investor', { inv: ['no-known-tx'] }],        // the wider reading has to be asked for
  ['no known investors', { inv: ['none'] }],
  ['with out-of-state investors', { inv: ['outside'] }],
  ['with no tracked investor', { inv: ['none'] }],
  ['with Texas investors', { inv: ['tx'] }],
  ['with only Texas investors', { inv: ['only-tx'] }],
  ['with Bay Area investors', { inv: ['region:Bay Area'] }],
  ['Houston startups with Austin investors', { metros: ['houston'], inv: ['metro:austin'] }],
  ['startups with investors', { inv: ['any'] }],
  ['Series A rounds in 2024 with no Texas investor', { subject: 'rounds', stages: ['series-a'], date: { from: '2024-01-01', to: '2024-12-31' }, inv: ['no-tx'] }],
  // public awards
  ['with awards', { awards: {} }],
  ['over $1M in awards', { awards: { over: 1e6 } }],
  ['awards over $1M', { awards: { over: 1e6 } }],
  ['with more than $1M in grants', { awards: { over: 1e6 } }],
  ['public awards over $2M', { awards: { over: 2e6 } }],
  ['between $1M and $5M in awards since 2020', { awards: { min: 1e6, max: 5e6 }, date: { from: '2020-01-01' } }],
  ['no tracked equity', { noEquity: true }],
  ['no awards', { noAwards: true }],
  ['with grants and no equity', { noEquity: true, awards: {} }],
  // status
  ['acquired startups', { status: ['acquired'] }],
  ['closed startups', { status: ['shut_down'] }],
  ['no exit found', { status: ['active'] }],
  ['startups that went public', { status: ['public'] }],
  ['exited startups', { status: ['exit'] }],
  ['startups that left Texas', { status: ['moved_out'] }],
  ['acquisitions in 2024', { status: ['acquired'], date: { from: '2024-01-01', to: '2024-12-31' } }],
  ['startups that closed a seed round', { stages: ['seed'], raised: {} }],        // closing a round is a raise, not a shutdown
  ['closed its Series A in 2024', { stages: ['series-a'], raised: {}, date: { from: '2024-01-01', to: '2024-12-31' } }],
  ['closed on $5M', { raised: { min: 5e6, max: 5e6 } }],
  ['startups that closed its doors', { status: ['shut_down'] }, ['doors']],
  ['closed in 2023', { status: ['shut_down'], date: { from: '2023-01-01', to: '2023-12-31' } }],
  ['moved to Texas', { movedIn: true }],
  // confidence
  ['verified startups', { conf: 'verified' }],
  ['including unconfirmed', { conf: 'all' }],
  ['unconfirmed only', { conf: 'unconfirmed' }],
  ['verified unconfirmed only startups', { conf: 'verified' }, ['unconfirmed only']],
  // ordering
  ['largest startups', { order: 'largest' }],
  ["Texas's largest startups", { order: 'largest' }],
  ['most recent rounds', { subject: 'rounds', order: 'recent' }],
  ['top 10 startups', { order: 'largest', limit: 10 }],
  ['10 largest rounds', { subject: 'rounds', order: 'largest', limit: 10 }],
  ['latest 5 deals', { subject: 'rounds', order: 'recent', limit: 5 }],
  ['top 5 most recent', { order: 'recent', limit: 5 }],
  // investors as the subject
  ['investors', { subject: 'investors' }],
  ['Texas investors', { subject: 'investors', vfrom: ['tx'] }],
  ['Texas-based investors', { subject: 'investors', vfrom: ['tx'] }],
  ['out-of-state investors', { subject: 'investors', vfrom: ['outside'] }],
  ['non-Texas investors', { subject: 'investors', vfrom: ['outside'] }],
  ['investors outside Texas', { subject: 'investors', vfrom: ['outside'] }],
  ['investors based in Austin', { subject: 'investors', vfrom: ['metro:austin'] }],
  ['investors from California', { subject: 'investors', vfrom: ['region:Bay Area', 'region:Other California'] }],
  ['investors in Austin startups', { subject: 'investors', metros: ['austin'] }],
  ['startup investors in Houston', { subject: 'investors', metros: ['houston'] }],
  ['New York investors in Austin AI startups', { subject: 'investors', metros: ['austin'], inds: ['ai-software'], vfrom: ['region:New York'] }],
  ['Austin VCs', { subject: 'investors', vfrom: ['metro:austin'], types: ['vc'] }],
  ['accelerators', { subject: 'investors', types: ['accelerator'] }],
  ['venture firms based in Texas or in the Bay Area', { subject: 'investors', vfrom: ['tx', 'region:Bay Area'], types: ['vc'] }],
  ['largest investors in Houston', { subject: 'investors', metros: ['houston'], order: 'largest' }],
  ['most active investors since 2023', { subject: 'investors', date: { from: '2023-01-01' }, order: 'largest' }],
  ['investors like Cedar Ridge Partners', { subject: 'investors' }, ['like', 'Cedar Ridge Partners']],
  ['VC-backed startups', {}, ['VC-backed']],
  ['startups in California', {}, ['California']],
  ['out-of-state startups', {}, ['out-of-state']],
  // round kinds
  ['debt rounds in Houston', { subject: 'rounds', metros: ['houston'], kinds: ['debt'] }],
  ['equity rounds', { subject: 'rounds', kinds: ['equity'] }],
  // misspellings: reported, never corrected
  ['Huston startups', {}, ['Huston']],
  ['Austn fintech', { inds: ['fintech'] }, ['Austn']],
  ['climat startups', {}, ['climat']],
  ['seris a rounds', { subject: 'rounds' }, ['seris']],
  ['tech startups in Austin', { metros: ['austin'] }, ['tech']],
  // negation it does not apply takes the next understood part with it
  ['startups not in Austin', {}, ['not in Austin']],
  ["isn't in Austin", {}, ["isn't in Austin"]],
  ['excluding fintech', {}, ['excluding fintech']],
  // nothing understood
  ['', {}],
  ['hello world', {}, ['hello world']],
  ['what is the meaning of life', {}, ['meaning of life']],
  ['asdf qwer zxcv', {}, ['asdf qwer zxcv']],
  // whole sentences
  ['Houston climate startups that raised over $5M since 2024 with no Texas investor', { metros: ['houston'], inds: ['energy-climate'], raised: { over: 5e6 }, date: { from: '2024-01-01' }, inv: ['no-tx'] }],
  ['$500k+ seed rounds in Austin since 2022 led by Cedar Ridge', { subject: 'rounds', metros: ['austin'], stages: ['seed'], round: { min: 5e5 }, date: { from: '2022-01-01' }, led: ['cedar-ridge-partners'] }],
  ['show me all tracked startups', {}],
  ['How many Dallas biotech companies were acquired since 2022?', { metros: ['dfw'], inds: ['health-bio'], status: ['acquired'], date: { from: '2022-01-01' } }],
  ['who raised a series A in Houston last year?', { metros: ['houston'], stages: ['series-a'], raised: {}, date: { from: '2025-01-01', to: '2025-12-31' } }],
  ['raised less than $2 million before 2022', { raised: { under: 2e6 }, date: { to: '2021-12-31' } }],
  ['seed and series a startups in Austin or Houston founded after 2019', { metros: ['austin', 'houston'], stages: ['seed', 'series-a'], founded: { from: 2020 } }],
  ['largest verified acquired energy startups in houston, raised over $5M, since 2024', { metros: ['houston'], inds: ['energy-climate'], status: ['acquired'], conf: 'verified', raised: { over: 5e6 }, date: { from: '2024-01-01' }, order: 'largest' }],
];

test('there are at least 80 requests, each with its exact filters and unread spans', () => {
  assert.ok(CASES.length >= 80, `only ${CASES.length} requests`);
  for (const [q, filters, unread = []] of CASES) {
    const p = read(q);
    assert.deepEqual(p.filters, { subject: 'startups', ...filters }, `filters for “${q}”`);
    assert.deepEqual(p.unread.map(u => u.text), unread, `unread for “${q}”`);
    assert.equal(p.subject, p.filters.subject);
  }
});

test('unread spans and chips are the request word for word, and chips come in the order they appeared', () => {
  for (const [q] of CASES) {
    const p = read(q);
    for (const x of [...p.chips, ...p.unread]) assert.equal(x.text, q.slice(x.start, x.end), `span of “${x.text}” in “${q}”`);
    assert.deepEqual(p.chips.map(c => c.start), p.chips.map(c => c.start).sort((a, b) => a - b), `chip order in “${q}”`);
    for (const c of p.chips) assert.ok(c.kind && c.label && typeof c.label === 'string', `label for “${c.text}”`);
  }
});

test('an unknown word is never dropped: added to any request, it comes back in unread and changes nothing else', () => {
  for (const [q, filters] of CASES) {
    const p = read(`qwfp ${q}, zzyzx`), texts = p.unread.map(u => u.text).join(' | ');
    assert.ok(texts.includes('qwfp') && texts.includes('zzyzx'), `“${q}” lost a word: ${texts}`);
    assert.deepEqual(p.filters, { subject: 'startups', ...filters }, `filters changed for “${q}”`);
  }
});

test('every character of a request is in a chip, an unread span or a known filler word', () => {
  // the only words these requests may lose without a chip: small words, a second noun, and "Texas" (every tracked startup is there)
  const FILLER = /^(a|all|and|based|how|in|is|its|many|me|on|or|round|show|stage|startup|startups|texas|texas's|that|the|total|tracked|were|what|who|with|\+)$/i;
  for (const [q] of CASES) {
    const p = read(q), used = [...p.chips, ...p.unread];
    for (const m of q.matchAll(/[\p{L}\p{N}$%']+|\+/gu)) {
      const inside = used.some(x => m.index >= x.start && m.index + m[0].length <= x.end);
      assert.ok(inside || FILLER.test(m[0]), `“${m[0]}” in “${q}” was neither used, reported nor a filler`);
    }
  }
});

test('one chip per understood part, with its kind, value and plain label', () => {
  const p = read('Houston climate startups that raised over $5M since 2024 with no Texas investor');
  assert.deepEqual(p.chips.map(c => [c.text, c.kind, c.value, c.label]), [
    ['Houston', 'metros', 'houston', 'in Houston metro'],
    ['climate', 'inds', 'energy-climate', 'Energy & climate'],
    ['startups', 'subject', 'startups', 'startups'],
    ['raised over $5M', 'raised', { over: 5e6 }, 'raised over $5M'],
    ['since 2024', 'date', { from: '2024-01-01' }, 'since 2024'],
    ['no Texas investor', 'inv', 'no-tx', 'with no Texas investor'],
  ]);
  assert.equal(read('last two years').chips[0].label, 'since 2024-12-28');           // a relative date shows the day it was read as
  assert.equal(read('rounds led by Cedar Ridge').chips[1].label, 'led by Cedar Ridge Partners');
  assert.equal(read('top 10 startups').chips[0].label, 'most equity raised first');
  assert.equal(label('status', 'active', V), 'no exit found');
});

test('ambiguous words: Austin is the metro and offers the city; "energy" lands in a wider group and says so', () => {
  const austin = read('Austin startups').chips[0];
  assert.deepEqual([austin.kind, austin.value], ['metros', 'austin']);
  assert.deepEqual(austin.alt, [{ kind: 'cities', value: 'Austin', label: 'in the city of Austin' }]);
  assert.equal(read('city of Austin startups').chips[0].alt, undefined);
  assert.equal(read('Austin metro startups').chips[0].alt, undefined);
  assert.equal(read('Plano startups').chips[0].alt, undefined);
  const energy = read('energy startups').chips[0];
  assert.match(energy.note, /one group, “Energy & climate”.*cannot separate “energy”/);
  assert.equal(read('Energy & climate startups').chips[0].note, undefined);
  assert.match(read('no exit found').chips[0].note, /does not show the company is still running/);
});

test('unread spans say why when there is a reason', () => {
  const why = q => read(q).unread.map(u => u.why);
  assert.match(why('backed by Lantern')[0], /more than one tracked investor/);
  assert.match(why('backed by Nobody Capital')[0], /no tracked investor by this name/);
  assert.match(why('Cedar Ridge Partners startups')[0], /write “backed by Cedar Ridge Partners”/);
  assert.match(why('startups not in Austin')[0], /negation/);
  assert.match(why('startups in California')[0], /only describe investors/);
  assert.match(why('verified unconfirmed only startups')[0], /conflicts with “verified”/);
  assert.match(why('VC-backed startups')[0], /describes investors/);
  assert.equal(why('Huston startups')[0], undefined);
});

test('a basis note gives the share of records a condition can see', () => {
  const led = read('rounds led by Cedar Ridge').basis;
  assert.deepEqual(led.map(b => [b.kind, b.seen, b.of]), [['led', 5, 13]]);                // 5 of the 13 made-up rounds name a lead
  assert.equal(led[0].share, 5 / 13);
  assert.match(led[0].text, /^5 of 13 tracked rounds name a lead investor/);
  const inv = read('with no Texas investor').basis;
  assert.deepEqual(inv.map(b => [b.kind, b.seen, b.of]), [['inv', 7, 10], ['inv', 8, 10]]);    // startups with an investor on record; investors with a known headquarters
  assert.match(inv[1].text, /left out.*Ask for “no known Texas investor”/);
  assert.deepEqual(read('seed rounds').basis.map(b => b.kind), ['stages']);
  assert.deepEqual(read('founded since 2020').basis.map(b => [b.seen, b.of]), [[9, 10]]);
  assert.deepEqual(read('Austin VCs').basis.map(b => b.kind), ['vfrom', 'types']);
  assert.deepEqual(read('Austin startups').basis, []);
});

test('money is written so that it reads back to the same number', () => {
  for (const [n, s] of [[5e6, '$5M'], [1.25e6, '$1.25M'], [5e5, '$500K'], [1.2e9, '$1.2B'], [1234567, '$1,234,567'], [750, '$750'], [2e9, '$2B']]) {
    assert.equal(money(n), s);
    assert.deepEqual(read(`raised over ${s}`).filters.raised, { over: n });
  }
});

// ---- round trip -----------------------------------------------------------------------------------
const SETS = [
  { subject: 'startups' },
  { subject: 'startups', metros: ['austin'] },
  { subject: 'startups', metros: ['dfw', 'rest-of-texas'], cities: ['Plano', 'Austin'] },
  { subject: 'startups', cities: ['The Woodlands', 'Round Rock'] },
  { subject: 'startups', inds: ['energy-climate', 'ai-software', 'other'] },
  { subject: 'startups', stages: ['pre-seed', 'series-d-plus', 'growth'] },
  { subject: 'startups', stages: ['other', 'unstated'], kinds: ['debt'] },
  { subject: 'startups', status: ['active'] },
  { subject: 'startups', status: ['acquired', 'public', 'shut_down', 'moved_out', 'exited', 'exit'] },
  { subject: 'startups', conf: 'verified', movedIn: true },
  { subject: 'startups', conf: 'all', noEquity: true, awards: {} },
  { subject: 'startups', conf: 'unconfirmed', noAwards: true },
  { subject: 'startups', awards: { over: 1e6 } },
  { subject: 'startups', awards: { min: 250000, max: 2e6 }, date: { from: '2020-01-01' } },
  { subject: 'startups', raised: {} },
  { subject: 'startups', raised: { over: 5e6 } },
  { subject: 'startups', raised: { min: 1234567 } },
  { subject: 'startups', raised: { under: 1.5e6 } },
  { subject: 'startups', raised: { max: 5e5 } },
  { subject: 'startups', raised: { min: 5e6, max: 5e6 } },
  { subject: 'startups', raised: { over: 1e6, under: 1e9 } },
  { subject: 'startups', raised: { min: 1e6, under: 5e6 }, round: { over: 2e6 } },
  { subject: 'startups', date: { from: '2024-01-01' } },
  { subject: 'startups', date: { from: '2023-01-01', to: '2023-12-31' } },
  { subject: 'startups', date: { to: '2019-12-31' } },
  { subject: 'startups', date: { from: '2020-01-01', to: '2022-12-31' } },
  { subject: 'startups', date: { from: '2024-12-28' } },
  { subject: 'startups', date: { from: '2024-03-15', to: '2025-06-30' } },
  { subject: 'startups', date: { to: '2024-06-30' } },
  { subject: 'startups', founded: { from: 2020 } },
  { subject: 'startups', founded: { from: 2019, to: 2019 } },
  { subject: 'startups', founded: { to: 2017 } },
  { subject: 'startups', founded: { from: 2018, to: 2020 } },
  { subject: 'startups', backed: ['cedar-ridge-partners', 'north-pier-capital'], led: ['harbor-light-ventures'] },
  { subject: 'startups', backed: ['science', 'lantern-ventures', 'maple-grid-fund'] },
  { subject: 'startups', inv: ['no-tx'] },
  { subject: 'rounds', inv: ['no-known-tx', 'outside'] },
  { subject: 'startups', inv: ['tx', 'outside'] },
  { subject: 'startups', inv: ['none'] },
  { subject: 'startups', inv: ['any', 'only-tx'] },
  { subject: 'startups', inv: ['region:Bay Area', 'region:Mid-Atlantic & DC', 'region:Southwest (non-TX)', 'metro:dfw', 'city:Plano', 'city:Austin'] },
  { subject: 'startups', order: 'largest' },
  { subject: 'startups', order: 'largest', limit: 10 },
  { subject: 'startups', order: 'recent' },
  { subject: 'startups', order: 'recent', limit: 25 },
  { subject: 'startups', metros: ['houston'], inds: ['energy-climate'], raised: { over: 5e6 }, date: { from: '2024-01-01' }, inv: ['no-tx'] },
  { subject: 'rounds' },
  { subject: 'rounds', stages: ['seed', 'series-a'], kinds: ['equity'], round: { min: 5e5 } },
  { subject: 'rounds', metros: ['austin'], round: { min: 5e6, max: 5e6 }, led: ['cedar-ridge-partners'], order: 'largest', limit: 5 },
  { subject: 'rounds', inds: ['health-bio'], status: ['acquired'], date: { from: '2021-01-01', to: '2021-12-31' }, inv: ['outside'], order: 'recent' },
  { subject: 'rounds', kinds: ['equity', 'debt'], round: { over: 1e6, max: 2e7 }, backed: ['bluebonnet-angels'], conf: 'all' },
  { subject: 'investors' },
  { subject: 'investors', vfrom: ['tx'] },
  { subject: 'investors', vfrom: ['outside'], metros: ['houston'], inds: ['energy-climate'] },
  { subject: 'investors', vfrom: ['region:Bay Area', 'region:Other California', 'metro:austin', 'city:Plano', 'outside', 'tx'], types: ['vc', 'accelerator'] },
  { subject: 'investors', types: ['cvc', 'angel_group', 'family_office', 'university_fund', 'state_fund', 'growth_pe'], cities: ['Austin'] },
  { subject: 'investors', stages: ['seed'], date: { from: '2023-01-01' }, vfrom: ['tx'], order: 'largest', limit: 5 },
  { subject: 'investors', inds: ['space'], raised: { over: 1e7 }, inv: ['no-tx'], conf: 'verified', order: 'recent' },
];

test('round trip: parse(toText(f)) gives f back, with nothing unread, for at least 30 filter sets', () => {
  assert.ok(SETS.length >= 30);
  for (const f of SETS) {
    const text = toText(f, V), p = read(text);
    assert.deepEqual(p.filters, f, `“${text}”`);
    assert.deepEqual(p.unread, [], `“${text}”`);
  }
});

// Random filter sets, drawn from everything the vocabulary offers. The seed is fixed so a failure can be repeated.
function randomSets(n, seed = +process.env.ASK_SEED || 20261228) {       // ASK_SEED=7 node --test ... tries another draw
  const rnd = () => (seed = (seed * 1664525 + 1013904223) >>> 0) / 2 ** 32, int = k => Math.floor(rnd() * k), pick = a => a[int(a.length)], maybe = (p = 0.25) => rnd() < p;
  const some = (a, max = 3) => { const out = []; for (let k = 1 + int(max); k > 0; k--) { const x = pick(a); if (!out.includes(x)) out.push(x); } return out; };
  const sums = [999, 250000, 5e5, 1e6, 1234567, 1.25e6, 5e6, 2e7, 1.5e8, 1.2e9], days = ['2016-01-01', '2019-12-31', '2020-01-01', '2021-06-15', '2022-12-31', '2023-01-01', '2024-03-01', '2024-12-28', '2025-12-31', '2026-06-30'];
  const range = () => { const [a, b] = [pick(sums), pick(sums)].sort((x, y) => x - y); return pick([{}, { over: a }, { min: a }, { under: a }, { max: a }, { min: a, max: b }, { over: a, under: b }, { over: a, max: b }, { min: a, under: b }]); };
  const where = ['tx', 'outside', ...Object.keys(V.names.regions).map(r => 'region:' + r), ...D.metros.map(m => 'metro:' + m.key), ...Object.keys(V.names.cities).map(c => 'city:' + c)];
  return Array.from({ length: n }, () => {
    const f = { subject: pick(['startups', 'startups', 'rounds', 'investors']) }, s = f.subject;
    if (maybe()) f.metros = some(D.metros.map(m => m.key)); if (maybe()) f.cities = some(Object.keys(V.names.cities));
    if (maybe()) f.inds = some(D.industries.map(i => i.key)); if (maybe()) f.stages = some(D.stages.map(x => x.key));
    if (maybe()) f.status = some(['active', 'acquired', 'public', 'shut_down', 'moved_out', 'exited', 'exit']);
    if (maybe()) f.conf = pick(['verified', 'all', 'unconfirmed']); if (maybe(0.1)) f.movedIn = true; if (maybe(0.1)) f.noEquity = true; if (maybe(0.1)) f.noAwards = true;
    if (maybe()) f.awards = range(); if (maybe() && s !== 'rounds') f.raised = range();
    if (maybe()) { const r = range(); if (Object.keys(r).length) f.round = r; }
    if (maybe()) { const [a, b] = [pick(days), pick(days)].sort(); f.date = pick([{ from: a }, { to: b }, { from: a, to: b }]); }
    if (maybe()) { const [a, b] = [2000 + int(27), 2000 + int(27)].sort(); f.founded = pick([{ from: a }, { to: b }, { from: a, to: b }]); }
    if (maybe()) f.backed = some(D.investors.map(v => v.id)); if (maybe(0.15)) f.led = some(D.investors.map(v => v.id), 2);
    if (maybe()) f.inv = some(['none', 'any', 'tx', 'no-tx', 'no-known-tx', 'only-tx', ...where], 2);
    if (s === 'investors' && maybe(0.5)) f.vfrom = some(where); if (s === 'investors' && maybe(0.4)) f.types = some(['vc', 'cvc', 'angel_group', 'family_office', 'accelerator', 'university_fund', 'state_fund', 'growth_pe']);
    if (maybe()) f.kinds = some(['equity', 'debt'], 2);
    if (maybe(0.4)) { f.order = pick(['largest', 'recent']); if (maybe(0.5)) f.limit = 1 + int(200); }
    return fromParams(toParams(f));          // the usual order of keys
  });
}
test('round trip holds for 2,000 random filter sets, and so does the link', () => {
  for (const f of randomSets(2000)) {
    const text = toText(f, V), p = read(text);
    assert.deepEqual(p.filters, f, `“${text}”`);
    assert.deepEqual(p.unread, [], `“${text}”`);
  }
});

test('round trip also holds for every request above that was fully understood', () => {
  for (const [q] of CASES) { const p = read(q); assert.deepEqual(read(toText(p.filters, V)).filters, p.filters, `“${q}” rewritten as “${toText(p.filters, V)}”`); }
});

test('the rewritten request reads like a request', () => {
  assert.equal(toText(read('Houston climate startups that raised over $5M since 2024 with no Texas investor').filters, V), 'Energy & climate startups in Houston, raised over $5M, with no Texas investor, since 2024');
  assert.equal(toText({ subject: 'investors', vfrom: ['tx'], types: ['vc'], order: 'largest', limit: 5 }, V), 'top 5 venture firms based in Texas');
  assert.equal(toText({ subject: 'rounds', stages: ['seed'], cities: ['Austin'], date: { from: '2023-01-01', to: '2023-12-31' } }, V), 'Seed rounds in city of Austin, in 2023');
});

test('every request has a link: fromParams(toParams(f)) gives f back', () => {
  for (const f of [...SETS, ...CASES.map(([q]) => read(q).filters)]) {
    const p = toParams(f);
    for (const [k, v] of Object.entries(p)) assert.ok(k.startsWith('a.') && typeof v === 'string', `${k}=${v}`);
    assert.deepEqual(fromParams(p), f);
    assert.deepEqual(fromParams(new URLSearchParams(new URLSearchParams(p).toString())), f);       // and through a real query string
  }
  assert.deepEqual(toParams({ subject: 'startups' }), {});
  assert.deepEqual(toParams({ subject: 'startups', metros: ['austin', 'dfw'], raised: { over: 5e6 }, date: { from: '2024-01-01' }, limit: 10, order: 'largest' }),
    { 'a.metro': 'austin|dfw', 'a.raised': 'gt5000000', 'a.date': '2024-01-01..', 'a.order': 'largest', 'a.top': '10' });
});

test('a malformed link is left out, never repaired', () => {
  assert.deepEqual(fromParams({ 'a.subject': 'people', 'a.raised': 'lots', 'a.date': 'yesterday..', 'a.founded': '20x0..', 'a.top': '-3', 'a.order': 'best', 'a.conf': 'sure', 'a.moved': 'yes', m: 'austin' }), { subject: 'startups' });
  assert.deepEqual(fromParams({ 'a.raised': 'gt5000000.ltabc', 'a.date': '2024-01-01..2024-13-99x' }), { subject: 'startups', raised: { over: 5e6 }, date: { from: '2024-01-01' } });
});

// ---- apply, on the made-up world ------------------------------------------------------------------
test('apply: unconfirmed startups stay out unless asked for', () => {
  assert.equal(names('startups').length, 9);
  assert.ok(!names('startups').includes('Echo Chips'));
  assert.ok(names('startups including unconfirmed').includes('Echo Chips'));
  assert.deepEqual(names('unconfirmed only'), ['Echo Chips']);
  assert.deepEqual(names('verified Houston startups'), ['Acme Volt', 'Gulf Orbit']);
  assert.deepEqual(names('semiconductor rounds'), []);                                   // its round is out too
});

test('apply: future-dated deals are ignored', () => {
  assert.deepEqual(names('Dallas fintech rounds'), ['Fable Pay 2026-11-01']);            // not the round dated 2027
  assert.deepEqual(names('fintech startups that raised over $1M'), []);                  // the 2027 round adds nothing
  assert.deepEqual(names('series A rounds in Dallas'), []);
});

test('apply: "raised" is equity only, summed inside the date window when one is given', () => {
  assert.deepEqual(names('startups that raised over $5M'), ['Acme Volt', 'Bayou Carbon', 'Cactus AI', 'Iron Mesa Health']);
  assert.deepEqual(names('startups that raised over $5M since 2024'), ['Acme Volt', 'Bayou Carbon', 'Iron Mesa Health']);
  assert.deepEqual(names('raised at least $5M'), ['Acme Volt', 'Bayou Carbon', 'Cactus AI', 'Dune Bio', 'Iron Mesa Health']);       // "at least" includes exactly $5M, "over" does not
  assert.deepEqual(names('San Antonio startups that raised over $5M'), []);              // $4M equity and $3M debt are never added together
  assert.deepEqual(names('raised under $2M'), []);                                       // Juniper Grid's one round has no date, so it is in no total; a startup with no known amount is not "under" anything
  assert.deepEqual(names('raised under $4.5M'), ['Hill Country Robotics']);
  assert.deepEqual(names('startups with a round over $10M'), ['Bayou Carbon', 'Cactus AI', 'Iron Mesa Health']);
  assert.deepEqual(names('no tracked equity'), ['Gulf Orbit']);
});

test('apply: investor conditions match only what the records show', () => {
  assert.deepEqual(names('with no Texas investor'), ['Acme Volt']);                      // Cactus AI has an investor of unknown headquarters, so it cannot be shown
  assert.deepEqual(names('with no known Texas investor'), ['Acme Volt', 'Cactus AI']);            // the wider reading keeps it, and its label says "known"
  assert.deepEqual(names('with out-of-state investors'), ['Acme Volt', 'Bayou Carbon', 'Cactus AI']);
  assert.deepEqual(names('with no tracked investor'), ['Fable Pay', 'Juniper Grid']);
  assert.deepEqual(names('with only Texas investors'), ['Dune Bio', 'Gulf Orbit', 'Hill Country Robotics', 'Iron Mesa Health']);
  assert.deepEqual(names('backed by Cedar Ridge and Harbor Light Ventures'), ['Bayou Carbon']);
  assert.deepEqual(names('startups led by Cedar Ridge since 2024'), ['Bayou Carbon', 'Iron Mesa Health']);
  assert.deepEqual(names('rounds led by Cedar Ridge'), ['Bayou Carbon 2025-02-01', 'Hill Country Robotics 2018-09-01', 'Iron Mesa Health 2022-03-01', 'Iron Mesa Health 2024-10-01']);
  assert.deepEqual(names('rounds with no Texas investor'), ['Acme Volt 2021-03-01', 'Acme Volt 2024-05-01']);
  assert.deepEqual(names('Houston climate startups that raised over $5M since 2024 with no Texas investor'), ['Acme Volt']);
});

test('apply: awards, status, founding year and dates', () => {
  assert.deepEqual(names('with awards'), ['Dune Bio', 'Gulf Orbit']);
  assert.deepEqual(names('over $1M in awards since 2021'), ['Gulf Orbit']);              // Dune Bio's awards are older
  assert.deepEqual(names('with awards and no tracked equity'), ['Gulf Orbit']);
  assert.deepEqual(names('acquired since 2022'), ['Dune Bio']);
  assert.deepEqual(names('acquired before 2024'), []);                                   // the date binds to the exit
  assert.deepEqual(names('startups that went public since 2020'), []);                   // an exit with no date cannot be placed in a window
  assert.deepEqual(names('exited startups'), ['Dune Bio', 'Hill Country Robotics', 'Juniper Grid']);
  assert.deepEqual(names('founded before 2018'), ['Dune Bio', 'Gulf Orbit', 'Hill Country Robotics']);
  assert.ok(!names('founded since 2000').includes('Juniper Grid'));                      // no founding year on record
  assert.deepEqual(names('moved to Texas'), ['Iron Mesa Health']);
  assert.deepEqual(names('startups in Marfa or the Permian'), ['Juniper Grid']);
});

test('apply: rounds leave out debt and grants unless asked, and undated rounds leave when a date is given', () => {
  assert.equal(names('rounds').length, 10);
  assert.ok(!names('rounds').some(n => n.startsWith('Hill Country Robotics 2016')));
  assert.deepEqual(names('debt rounds'), ['Hill Country Robotics 2016-04-01']);
  assert.ok(names('rounds').includes('Juniper Grid null'));
  assert.ok(!names('rounds since 2000').includes('Juniper Grid null'));
});

test('apply: investors, their base and the startups they are linked to', () => {
  assert.equal(names('investors').length, 10);
  assert.deepEqual(names('Texas investors'), ['Cedar Ridge Partners', 'Bluebonnet Angels', 'Alamo Seed Works']);
  assert.deepEqual(names('out-of-state investors'), ['Harbor Light Ventures', 'North Pier Capital (NPC)', 'Lantern Capital', 'Science', 'Maple Grid Fund']);     // unknown headquarters are in neither list
  assert.deepEqual(names('Austin VCs'), ['Cedar Ridge Partners']);
  assert.deepEqual(names('largest investors in Houston'), ['Harbor Light Ventures', 'Alamo Seed Works', 'Cedar Ridge Partners', 'North Pier Capital (NPC)']);
  assert.deepEqual(names('investors in semiconductor startups'), []);                    // its only startup is unconfirmed
});

test('apply: ordering and "top N"; matched is the count before the cut', () => {
  assert.deepEqual(names('top 3 startups'), ['Cactus AI', 'Iron Mesa Health', 'Bayou Carbon']);
  assert.equal(apply(read('top 3 startups'), D).matched, 9);
  assert.deepEqual(names('2 most recent rounds'), ['Fable Pay 2026-11-01', 'Bayou Carbon 2025-02-01']);
  assert.deepEqual(names('largest rounds in Austin'), ['Cactus AI 2023-07-01', 'Iron Mesa Health 2024-10-01', 'Iron Mesa Health 2022-03-01']);
  assert.deepEqual(apply({ subject: 'startups', cities: ['Plano'] }, D).map(c => c.name), ['Dune Bio']);       // filters alone are enough
});

test('the module is pure: no DOM, no network, and parsing does not change the vocabulary', () => {
  const src = readFileSync(new URL('../../site/js/ask.js', import.meta.url), 'utf8');
  assert.doesNotMatch(src, /\b(document|window|location|localStorage|navigator|globalThis)\s*[.[(]|\bfetch\s*\(|XMLHttpRequest|^import /m);
  const before = [V.phrases.size, V.investors.size, JSON.stringify(V.names)];
  for (const [q] of CASES) read(q);
  assert.deepEqual([V.phrases.size, V.investors.size, JSON.stringify(V.names)], before);
});

// ---- apply, on the real site data -----------------------------------------------------------------
// D is loaded the way the site loads it (core.js with fetch pointed at the file). Each expected count comes from
// `raw`, the same file decoded here with separate code that knows nothing of ask.js or core.js.
const file = new URL('../../site/data/core.json', import.meta.url);
globalThis.fetch = async () => ({ json: async () => JSON.parse(readFileSync(file, 'utf8')) });
const core = await import('../../site/js/core.js');
await core.load();
const R = core.D, RV = vocabulary(R), asOf = R.meta.as_of, count = q => { const p = parse(q, RV, asOf); assert.deepEqual(p.unread, [], q); return apply(p, R).matched; };

const raw = JSON.parse(readFileSync(file, 'utf8')), rows = t => t.rows.map(r => Object.fromEntries(t.cols.map((c, i) => [c, r[i]])));
const cos = rows(raw.companies), invs = rows(raw.investors), rounds = rows(raw.rounds), grants = rows(raw.grants), links = rows(raw.links), exits = rows(raw.exits);
const metro = c => raw.metros[c.metro]?.key, ind = (c, k) => c.inds.some(i => raw.industries[i].key === k), headline = c => c.label < 2, status = c => raw.meta.vocab.statuses[c.status];
const by = (list, key) => { const m = new Map(); list.forEach(x => m.set(x[key], [...(m.get(x[key]) || []), x])); return m; };
const roundsOf = by(rounds, 'c'), grantsOf = by(grants, 'c'), linksOf = by(links, 'c'), exitsOf = by(exits, 'c'), past = d => d == null || d <= asOf;
const tally = test_ => cos.filter((c, i) => test_(c, i)).length;

test('real data: the default list is the site’s tracked startups', () => {
  assert.equal(count('startups'), raw.meta.counts.companies_tracked);
  assert.equal(count('startups'), tally(headline));
});

test('real data: ten requests, each count checked by independent code', () => {
  const sumIn = (i, from) => (roundsOf.get(i) || []).filter(r => r.kind === 'equity' && r.amount && r.date && r.date >= from && r.date <= asOf).reduce((t, r) => t + r.amount, 0);
  const backers = i => [...new Set((linksOf.get(i) || []).map(l => l.i))].map(k => invs[k]);
  const busiest = [...by(links, 'i')].sort((a, b) => b[1].length - a[1].length)[0][0], lead = [...by(rounds.flatMap(r => r.leads.map(v => ({ v }))), 'v')].sort((a, b) => b[1].length - a[1].length)[0][0];
  const raise = r => ['equity', 'undisclosed', 'mixed'].includes(r.kind);
  const checks = [
    ['Houston climate startups that raised over $5M since 2024', tally((c, i) => headline(c) && metro(c) === 'houston' && ind(c, 'energy-climate') && sumIn(i, '2024-01-01') > 5e6)],
    ['verified Austin AI startups', tally(c => c.label === 0 && metro(c) === 'austin' && ind(c, 'ai-software'))],
    ['acquired startups since 2022', tally((c, i) => headline(c) && status(c) === 'acquired' && (exitsOf.get(i) || []).some(x => x.date && x.date >= '2022-01-01' && x.date <= asOf))],
    ['startups with no Texas investor', tally((c, i) => headline(c) && backers(i).length > 0 && backers(i).every(v => !v.tx && v.region !== 'Unknown'))],
    ['startups with over $1M in awards and no tracked equity', tally((c, i) => headline(c) && (grantsOf.get(i) || []).reduce((t, g) => t + (g.amount || 0), 0) > 1e6 && !(roundsOf.get(i) || []).some(r => ['equity', 'mixed', 'listed_sale', 'outside_texas', 'unconfirmed_amount'].includes(r.kind)))],
    ['startups founded since 2020 including unconfirmed', tally(c => c.founded != null && c.founded >= 2020)],
    [`startups backed by ${invs[busiest].name}`, tally((c, i) => headline(c) && (linksOf.get(i) || []).some(l => l.i === busiest))],
    ['seed rounds in Dallas in 2023', rounds.filter(r => r.stage === 'seed' && raise(r) && r.date && r.date >= '2023-01-01' && r.date <= '2023-12-31' && headline(cos[r.c]) && metro(cos[r.c]) === 'dfw').length],
    ['rounds over $100M', rounds.filter(r => r.amount > 1e8 && raise(r) && past(r.date) && headline(cos[r.c])).length],
    [`rounds led by ${invs[lead].name}`, rounds.filter(r => r.leads.includes(lead) && raise(r) && past(r.date) && headline(cos[r.c])).length],
    ['Texas investors', invs.filter(v => v.tx).length],
    ['investors in Houston energy startups', new Set(links.filter(l => (l.year == null || l.year <= +asOf.slice(0, 4)) && headline(cos[l.c]) && metro(cos[l.c]) === 'houston' && ind(cos[l.c], 'energy-climate')).map(l => l.i)).size],
  ];
  assert.ok(checks.length >= 10);
  for (const [q, expected] of checks) { assert.equal(count(q), expected, q); assert.ok(expected > 0, `“${q}” should match something, or the check proves little`); }
});

test('real data: with no date given, the equity Ask sums for a startup is the figure the site shows for it', () => {
  const top = apply(parse('largest startups including unconfirmed', RV, asOf), R);
  assert.equal(top.length, R.companies.length);
  assert.deepEqual(top.slice(0, 20).map(c => c.equity), [...R.companies].map(c => c.equity).sort((a, b) => b - a).slice(0, 20));
  assert.equal(count('startups that raised at least $1'), R.companies.filter(c => c.label < 2 && c.equity > 0).length);
});

test('real data: a place, an industry and years select the same startups as the site’s own filters', () => {
  for (const [q, m, i, y0] of [['Austin fintech startups since 2020', 'austin', 'fintech', 2020], ['Houston space startups since 2023', 'houston', 'space', 2023], ['DFW health startups since 2016', 'dfw', 'health-bio', 2016]]) {
    Object.assign(core.F, { y0, y1: R.maxYear, metros: new Set([m]), inds: new Set([i]), stages: new Set(), investor: null, conf: 'std' }); core.invalidate();
    assert.equal(count(q), core.sel().companies.length, q);
  }
});

test('real data: every tracked investor can be named in a request and comes back as itself', () => {
  const lost = R.investors.filter(v => parse(toText({ subject: 'startups', backed: [v.id] }, RV), RV, asOf).filters.backed?.[0] !== v.id).map(v => v.name);
  assert.deepEqual(lost, ['Kubera Venture Capital']);        // the data also holds "Kubera's Venture Capital"; the two read alike, so neither is guessed at
});

test('an investor whose name is also a word for a place is read by where it stands', { skip: !R.investors.some(v => v.name === 'HTX') }, () => {
  const id = R.investors.find(v => v.name === 'HTX').id;
  assert.deepEqual(parse('startups backed by HTX', RV, asOf).filters, { subject: 'startups', backed: [id] });
  assert.deepEqual(parse('HTX startups', RV, asOf).filters, { subject: 'startups', metros: ['houston'] });
  assert.deepEqual(parse('startups backed by HTX investors', RV, asOf).filters, parse('startups backed by Houston investors', RV, asOf).filters);
});

test('a link with a cut but no order drops the cut: no request can say it', () => {
  assert.deepEqual(fromParams({ 'a.top': '5' }), { subject: 'startups' });
  assert.deepEqual(fromParams({ 'a.top': '5', 'a.order': 'recent' }), { subject: 'startups', order: 'recent', limit: 5 });
});

test('real data: every metro, city, industry, stage, region and investor type in the data can be asked for', () => {
  const back = f => { const p = parse(toText(f, RV), RV, asOf); assert.deepEqual(p.unread, [], toText(f, RV)); assert.deepEqual(p.filters, f, toText(f, RV)); };
  for (const m of R.metros) { back({ subject: 'startups', metros: [m.key] }); back({ subject: 'investors', vfrom: ['metro:' + m.key] }); back({ subject: 'startups', inv: ['metro:' + m.key] }); }
  for (const c of Object.keys(RV.names.cities)) { back({ subject: 'startups', cities: [c] }); back({ subject: 'investors', vfrom: ['city:' + c] }); }
  for (const c of new Set(R.companies.map(c => c.city).filter(Boolean))) assert.ok(c in RV.names.cities, c);
  for (const i of R.industries) back({ subject: 'startups', inds: [i.key] });
  for (const st of R.stages) { back({ subject: 'startups', stages: [st.key] }); back({ subject: 'rounds', stages: [st.key] }); }
  for (const r of new Set(R.investors.map(v => v.region))) if (r !== 'Texas' && r !== 'Unknown') { back({ subject: 'investors', vfrom: ['region:' + r] }); back({ subject: 'startups', inv: ['region:' + r] }); }
  for (const t of new Set(R.investors.map(v => v.typeName))) if (t !== 'unknown') back({ subject: 'investors', types: [t] });
  for (const st of new Set(R.companies.map(c => c.statusName))) back({ subject: 'startups', status: [st] });
});

test('real data: parsing stays fast with the full vocabulary', () => {
  const t = performance.now();
  for (let k = 0; k < 200; k++) parse('Houston climate startups that raised over $5M since 2024 with no Texas investor backed by nobody we know', RV, asOf);
  assert.ok((performance.now() - t) / 200 < 5, 'more than 5 ms per request');
});

test('an industry word reads the same in the singular and the plural', () => {
  for (const [q, ind] of [['robot companies in Dallas', 'robotics-manufacturing'], ['robots in Dallas', 'robotics-manufacturing'], ['robotics startups in Dallas', 'robotics-manufacturing'], ['chip startups', 'semiconductors'], ['semiconductors startups', 'semiconductors']]) {
    const r = read(q); assert.deepEqual(r.filters.inds, [ind], q); assert.deepEqual(r.unread, [], q);
  }
  assert.deepEqual(read('robot companies in Dallas').filters.metros, ['dfw']);
  // a word that already means something else keeps its meaning
  assert.equal(read('seed startups').filters.inds, undefined);
});
