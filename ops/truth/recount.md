# Recount of the findings and of 30 random site numbers

Run on the data of December 29, 2026 with `python3 ops/truth/recount.py` (25 seconds, 12 with `--no-browser`; `--json` for every check). It reads `data/wildcatter.duckdb`, `site/data/insights.json` and `site/data/core.json`, opens the built site in Chromium, and imports nothing from the pipeline.

"Mine" follows the finding's own words, then METHODOLOGY.md, then `ops/insights/SCHEMA.md` and DECISIONS.md 121 onward.

## Findings: 9 of 12 match on every number, 3 differ

Every number in the 12 headlines matches. In headlines and sentences together 120 of 124 checks match, and 40 of 41 record lists. No digit is left unchecked.

| Finding | Main numbers, printed | Mine | Verdict |
|---|---|---|---|
| awards, health | 111 of 206 (54%); 167 of 236 (71%); 9 left out | same | match |
| awards, defense | 52 of 64 (81%); 226 of 378 (60%); 9 left out | same | match |
| again | 200 of 611 (33%); 13 months | same | match |
| awardraise | 22 of 517 (4%); 68 and 12 left out | same | match |
| gaps | 1,634 gaps; 684 startups; 14 and 34 months; 214; 23 left out | same | match |
| programs | 53 of 412 (13%); 43 programs; 3 and 5 left out | same | match |
| quietmoney | 224; 283 raises; 39; 70 and 18 left out | same | match |
| funds | 253; 97 at $0; $1.7B; 23 | same | match |
| quiet | 239; 34 months; 31 left out | same | match |
| followon | 116 of 269 (43%); **380** not counted; **24%** name an investor | 378; 23% | differs (1, 2) |
| newcomers | 58; 62; 49; Energy & climate (9); 19; 157; **24%** | 23% | differs (2) |
| awards.list | 255; $32M; left out **6**, 7, 16 | 9, 7, 16 | differs (3) |

1. Rocket Dollar and Selery Fulfillment are counted as having no round that names a Texas-based investor. Each has one, without a date. Either print 378 or say "no dated round".
2. "Only 24% of tracked rounds name an investor" is measured over equity, mixed and unstated rounds. Over all tracked rounds it is 23%; over equity rounds, 22%.
3. HTX Labs, K Sciences and Hypergiant have only rounds of mixed or unstated kind and have also moved, been sold or closed. The sentence counts them under neither reason, so its three left-out numbers miss three startups.

Two of my readings changed after a first pass disagreed with the site, because the written words supported the site's: "had filed a Form D before without ticking venture capital" means an earlier filing without the tick (an earlier filing with it made my count 24), and a startup's place in a program is dated by its earliest year there (one listed place; no printed number moved).

## Thirty random records as pages show them (seed 20261230): 30 match

Read from the rendered pages and compared with the database; money is compared at the precision shown.

| Drawn | Read from the page | Match |
|---|---|---|
| 10 startup pages | equity total, equity with no date, dated equity rounds, rounds in the timeline, latest round | 47 of 47 |
| 10 investor pages | tracked Texas startups, rounds named in, rounds led of those naming a lead | 30 of 30 |
| 10 Explore answers (3 years, 2 metros, 5 industries) | startups, equity, and rounds for years | 23 of 23 |

- On the first pass 7 of the 30 differed, all because I compared unlike things: the timeline also shows loans, grants and listed sales; an investor page says in words that no lead is named; and Explore's "335 rounds" for 2023 are equity, mixed and unstated rounds only. That last one is not said beside the number, and the table has 376 rounds of every kind for that year.
- Three other seeds (901 to 903) also gave 30 of 30.
- Beyond the thirty: the equity total of all 7,048 startups in `core.json` agrees with the database.

## Headlines I would not print

| Headline | Why |
|---|---|
| quietmoney: "224 Texas startups filed Form D raises that we found no announcement for." | The 24 months are missing. As worded, the site's own records give 1,000 startups. |
| quiet: "239 Texas startups have gone unusually long without a new Form D raise; reasons unknown." | It drops the 60-month ceiling. 382 more startups have waited longer than that and are not in the 239. |
| programs: "53 of 412 startups in Texas-based program cohorts filed a Form D raise within 2 years." | The count is of the two calendar years after the cohort year. 16 more raised in the cohort year itself; with them it is 69 of 412. |

Wording that would pass: "In 24 months, 224 Texas startups filed Form D raises that we found no announcement for." / "53 of 412 startups in Texas-based program cohorts raised on Form D in the 2 calendar years after." For quiet, put the 60 months in the headline.

The other nine I would print. Three need care in the text around them:

- newcomers: 42% of 2026 equity rounds name an investor, against 31% in 2025, so some "new" investors are new only because more rounds now name one.
- gaps: 34 months depends on the five-year limit, which the headline states. With ten years allowed it is 42 months.
- awards.list: 14 of the 255 are in a program run by an investor on record (13 Capital Factory, 1 Sputnik ATX). Membership alone does not show an investment, but a reader may object to "no investor".
