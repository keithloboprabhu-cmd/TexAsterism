# Recount of the findings and of 30 random site numbers

Run on the data of December 29, 2026 with `python3 ops/truth/recount.py` (13 seconds, no import from the pipeline; `--json` for every check). It reads `data/wildcatter.duckdb`, `site/data/insights.json` and `site/data/core.json`.

"Mine" is what the finding's own words and METHODOLOGY.md give. Where that differed, DECISIONS.md was read and the site's records were compared with mine until the cause was found. Every printed count and every record list was reproduced once the cause was added, except one sector name (newcomers).

## Findings: 5 of 15 match as worded

| Finding | What was checked | Printed | Mine | Verdict |
|---|---|---|---|---|
| quietmoney | startups; raises; sold; left out | 229; 295; $1.4B; 77 and 32 | same | match |
| syndicates.leads | rounds led; startups; rounds with a lead; unplaced | 6; 5; 178; 19 | same | match |
| syndicates.pairs | pairs; startups each | 2; 5 | same | match |
| awardraise | raised; startups; left out | 22; 517; 69 and 12 | same | match |
| funds.filed | funds; at $0; sold | 253; 97; $1.7B | same | match |
| awards, health | no equity, sector and others | 111 of 213 (52%); 167 of 240 (70%) | 116 (54%); 170 (71%) | wording loose (1) |
| awards, defense | no equity, sector and others | 52 of 66 (79%); 226 of 387 (58%) | 54 (82%); 232 (60%) | wording loose (1) |
| awards.list | startups; left out | 262; 16 | 267; 19 | wording loose (1) |
| again | raised again; median wait | 209 of 622; 13 months | 214 of 622; 12 months | wording loose (2) |
| gaps | gaps; startups; between the marks | 1,700; 695; 218 | 1,779; 699; 223 | wording loose (2, 3) |
| quiet | startups | 244 | 246 | wording loose (3) |
| programs | raised; startups; programs | 58 of 498 (12%); 51 | 53 of 413 (13%); 43 | site wrong (4) |
| followon | followed; first cheques; investors; startups; other lead | 164 of 360; 109; 264; 76 | 168 of 368; 110; 269; 79 | site wrong (5) |
| beside | rounds | 17 of 55 | 17 of 54 | site wrong (6) |
| newcomers | investors; pairings; startups; top sector | 65; 69; 55; Energy & climate | 64; 68; 54; AI & software | site wrong (6, 7) |

1. Eight startups with a round of mixed or unstated kind are taken off "no tracked equity round". Neither the sentence nor METHODOLOGY says so. The sector is the main tag only, also unsaid: 115 startups carry the defense tag, 66 have it first.
2. Raises 30 days apart or less are joined (`again`) or skipped (`gaps`). Unsaid.
3. "Raised $1M or more on Form D" means one filing of $1M or more, not the total. Unsaid.
4. Eight of the "51 Texas programs" are not recorded as Texas programs. Y Combinator, 43North (Buffalo) and MassChallenge U.S. (Boston) are recorded elsewhere; five have no recorded base.
5. If any source for a round gives only a year, the site treats the round as undated to the day, even when another source gives the day. Eight first cheques are lost. The share stays 46%.
6. Janta Power's round is dated October 2025 on the site, and the October 2025 newsletter already names Collab Capital. It counts as a 2026 first because an April 2026 item repeated it.
7. By the site's own rows AI & software and Energy & climate tie at 11 pairings and only one is named. Without Janta Power, AI & software leads 11 to 10.

## Thirty random records (seed 20261229): 29 match on every value, 1 does not

| Drawn | Values checked | Match |
|---|---|---|
| 10 startups | equity total, rounds, latest round date | 29 of 30 |
| 10 investors | tracked Texas startups, rounds named in, rounds led | 30 of 30 |
| 10 metro, industry or year totals | one each | 10 of 10 |

The miss is Pinktada: $975,000 printed, $0 mine. Its only round has no date, and METHODOLOGY says such rounds are "left out of totals". Checked for all 7,066 startups: 48 profile totals include undated rounds, $1.28B together.

Limits. `core.json` stores no metro, industry or year totals, so "printed" there is the sum of its rows; what a page finally displays was not checked. Startups were drawn from confirmed ones with a round, investors from those named in one. Of 3,419 equity rounds known from one Form D offering, 3,409 show the latest amount in the raw filings; the other 10 have later amendments with a different amount, and I did not find out why.

## Read as a sceptical reporter

| Finding | Problem, even with the arithmetic right | Better headline |
|---|---|---|
| beside | Withdraw. 29 of the 37 rounds without a Texas investor name one whose headquarters is unknown, so the share is anywhere from 31% to 85%. `notexas` was withdrawn for this. | none; or "17 of 54 rounds with an out-of-state newcomer name a Texas investor; 29 more are unclear" |
| quietmoney | Withdraw the dollars. The figure was $2.7B from 241 startups until investors were read for 179 more rounds, then $1.4B from 229. It measures our reading. The named largest raise, $147,017,491 of $343,766,315 offered, comes from a company whose earlier offerings were $8M or less; with a decimal point restored it is $1.47M of $3.44M. SEC's robots.txt refuses our reader, so a person should open the filing. | "229 Texas startups filed Form D raises that we found no announcement for" |
| awards, both sectors | "Elsewhere" and "the rest of Texas" read as places. They mean other sectors. | "Texas startups with $1M+ in awards: no equity round seen for 52% in health, 70% in others" (defense: 79%, 58%) |
| gaps | "9 in 10 within 34 months" holds only because gaps over five years are cut off. Allowing ten years it is 44 months. The headline leaves the cap out. | "Among Texas startups that raised again within 5 years, 9 in 10 did so within 34 months" |
| quiet | Same cap, and it sounds like a list of failing companies. It omits Form D and Texas. | "244 Texas startups have gone unusually long without a new Form D raise; reasons unknown" |
| programs | Not all Texas programs. | "53 of 413 startups in Texas-based program cohorts filed a Form D raise in the next 2 years" |
| newcomers | 184 more first-timers have no known headquarters, and 41% of 2026 equity rounds name an investor against 30% in 2025, so "first" partly counts reading. | "At least 64 out-of-state investors are new to our records of Texas rounds in 2026" |
| followon | Not cheques but mentions in news, and one later round counts once per earlier investor. By startup it is 118 of 269 (44%). | "After a Texas investor was first named in a round, 46% saw another round in 24 months" |
| leads | Only 178 of 683 tracked rounds in the window name a lead. | "LiveOak Ventures leads 6 of the 178 recent Texas rounds where we found a named lead" |
| funds.filed | 7 of the 253 had already filed a Form D without ticking venture capital. 97 had sold nothing. | "253 Texas funds and deal vehicles first filed as venture funds in 12 months; 97 sold $0" |

Fit to print as they stand: `again`, `awards.list`, `awardraise`, `syndicates.pairs`. Two cautions: 7 of the 262 in `awards.list` are on an investor's portfolio page or named with one in a round, so they probably have equity; and the pairs come from the 23% of rounds that name anyone.
