# Facts, measured on the corrected build

Measured on 2026-12-29 with `PYTHONPATH=pipeline python3 ops/truth/facts.py --compare` after `PYTHONPATH=pipeline python3 -m wildcatter build-db` on branch stream/correctness. "Before" is the same script on the build before any correction (commit a5f1b4b, `ops/truth/facts-before.json`).

"Tracked startups" are the ones the site counts in a headline: tracked, placed in Texas, labelled Verified or Likely. In the code column `C`, `R`, `L`, `I` are the companies, rounds, links and investors tables of `site/data/core.json`; `head` is the set of tracked startups; `HR` their rounds; `EQ` their rounds of kind equity, mixed or undisclosed (the site's "rounds"); `Y0` is 2015; `con` is the DuckDB database `data/wildcatter.duckdb`.

The second line counts rounds of all three kinds, as it did before. A round is now called equity only on evidence, so the line under it (rounds with an amount counted as equity) is the one to quote for equity. Counts of rounds fell because records of the same raise were joined, not because rounds were removed.

| Fact | Before | After | How it was measured |
|---|---|---|---|
| tracked startups | 2,966 | 2,964 | `len(head)` |
| equity rounds for tracked startups (equity, mixed, or equity with no public amount) | 5,193 | 5,037 | `len(EQ)` |
| of these, with a public amount counted as equity | 4,776 | 4,531 | `sum(r['kind'] == 'equity' and bool(r['amount']) for r in EQ)` |
| rounds that name an investor | 939 | 923 | `sum(bool(r['investors']) for r in EQ)` |
| rounds that name a lead | 630 | 622 | `sum(bool(r['leads']) for r in EQ)` |
| rounds with a stated stage | 858 | 837 | `sum(r['stage'] != 'unstated' for r in EQ)` |
| startups with a founding year | 1,570 | 1,570 | `sum(C[i]['founded'] is not None for i in head)` |
| startups with a description | 1,476 | 1,475 | `sum(bool(C[i]['desc']) for i in head)` |
| investor links (to tracked startups) | 3,918 | 3,897 | `sum(l['c'] in head for l in L)` |
| investor links with a year | 2,816 | 2,797 | `sum(l['c'] in head and l['year'] is not None for l in L)` |
| investors shown | 1,870 | 1,870 | `len(I)` |
| investors with no known headquarters | 1,066 | 1,066 | `sum(i['region'] == 'Unknown' for i in I)` |
| Texas investors | 175 | 175 | `sum(i['tx'] for i in I)` |
| Texas investors with any linked startup | 134 | 134 | `len({l['i'] for l in L if l['c'] in head and I[l['i']]['tx']})` |
| startups with two or more dated raises | 1,139 | 1,115 | `sum(n >= 2 for n in Counter(r['c'] for r in EQ if dated(r)).values())` |
| the last Form D date (date of first sale) | 2026-09-30 | 2026-09-30 | `SELECT max(event_date) FROM clean.event WHERE type = 'formd'` |
| the last Form D filing date | 2026-09-30 | 2026-09-30 | `SELECT max(filing_date) FROM raw.formd` |
| total tracked equity, dated 2015 or later (the site's headline) | $62,120,798,902 | $56,929,907,978 | `sum(r['amount'] for r in HR if r['kind'] == 'equity' and r['amount'] and dated(r) and int(r['date'][:4]) >= Y0)` |
| total tracked equity, every dated round | $65,375,366,585 | $60,180,255,276 | `sum(r['amount'] for r in HR if r['kind'] == 'equity' and r['amount'] and dated(r))` |
| announced money whose kind no source states, dated 2015 or later (kept apart from equity) | not measured | $2,697,360,000 | `sum(r['amount'] for r in HR if r['kind'] == 'undisclosed' and r['announced'] and r['amount'] and dated(r) and int(r['date'][:4]) >= Y0)` |
| rounds in that figure | not measured | 99 | `sum(1 for r in HR if r['kind'] == 'undisclosed' and r['announced'] and r['amount'] and dated(r) and int(r['date'][:4]) >= Y0)` |
| announced as equity and debt together with no split, dated 2015 or later (kept apart from equity) | not measured | $2,430,900,000 | `sum(r['amount'] for r in HR if r['kind'] == 'mixed' and r['amount'] and dated(r) and int(r['date'][:4]) >= Y0)` |
| total tracked equity in the database, dated or not | $66,936,954,685 | $61,132,380,376 | `SELECT sum(r.amount) FROM analytics.round r JOIN analytics.company c USING (company_id) WHERE c.tracked AND c.lat IS NOT NULL AND c.label <> 'UNCONFIRMED' AND r.amount_kind = 'equity'` |

Lines marked "not measured" did not exist before: the old build called every announced amount equity.
