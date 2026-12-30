# Asterism, judged by a seed partner in Austin with ten minutes

Looked at 1440x900 dark, 390x844 touch, then light. Screenshots are in this folder. LiveOak Ventures stood in for my firm, Silverton Partners for the rival.

## 1. What I tried
1. **What was raised lately.** Home, then "raised in the last 90 days": 21 startups, $1.7B, one click. $1.7B opens a list of rounds with sources. Good. In Table the money column is lifetime equity, so CesiumAstro reads $1.1B when its new round is $630M. Six of the 21 say "Oct 1, 2026".
2. **By week.** The latest week says "No rounds" and "SEC filings read through September 30, 2026". Honest, but nothing for Monday. "Latest rounds" next door opens with Base Power $500M, which the week page says is not a round.
3. **My sector, Defense.** Latest rounds, Defense: Warhound, a $200M Dallas defense seed, is missing.
4. **My firm and a rival.** Search "liveoak", then "side by side". The best part of the site: rounds, lead share, shared companies, each number opens.
5. **Co-investors.** Clear table: Capital Factory 13, Silverton 6, Breyer 5. "Path to" Sequoia gave a two-round chain with sources.
6. **Young companies with no backer.** I typed "austin startups founded since 2024 with no investor": 28 startups, $137M, CSV works. The most useful list here. A note says only 1,613 of 3,469 startups have an investor on record, so "none" often means "not found".
7. **Benchmark.** "seed benchmark" gave a $4.8M median, but for AI & software only, which I had not asked for.
8. **Founder meeting, Bedrock Energy.** No description, website or founding year, and an earlier round is missing. I would have walked in wrong.
9. **Match a raise.** The menus work until you press Find, which wipes them.

## 2. What I learned beyond a spreadsheet
- 28 young Austin companies with money and no investor found, mostly from Form D.
- LiveOak is named lead in 32 of the 50 rounds that name one, Silverton in 21 of 40; they share only 6 tracked companies.
- 235 Texas startups filed Form D raises in 24 months with no announcement found.

## 3. Faults, worst first
1. **WRONG: month-only rounds are given an exact day.** Explore > Rounds since Jan 1, 2026 > Table > CSV: 83 of 277 rounds fall on the 1st of a month; 59 of those 83 cite one monthly newsletter (Dallas Venture Deals). Warhound, Firehawk, Zippy and UpSmith all say "Oct 1, 2026"; the October issue I read gives no day for them. They then land in a false week. Expected "Oct 2026". `04-last90-table.png`, `rounds2026.csv`
2. **WRONG: Bedrock Energy's record is incomplete but ranked as if whole.** Search it > Full record: "$24M in 1 round", first seen 2026, "raised more than 77%", ranks 38. The company's site (bedrockenergy.com) lists a $12M Series A as well. The $24M is dated Nov 20, the day of a roundup which says TechCrunch had it on Monday (Nov 16). `24-bedrock-full.png`
3. **WRONG: sectors miss obvious companies.** Warhound ($200M) is "Not classified" with "No public description found yet", though its own cited source calls it "a defense technology company". Ask "defense seed rounds 2026": 4 rounds, no Warhound. Bawi is under Robotics & manufacturing; drinkbawi.com sells agua fresca, made in Austin. `36-defseed.png`, `31b-pulse-def.png`, `43-click-star.png`
4. **WRONG: Walmart's $500M project finance tops "Latest raises".** Issues > Latest rounds: "Base Power $500M, Announced, Walmart". The company page says it is not equity raised, and the week page says "No rounds". `08-latest.png`, `06-issues.png`
5. **BROKEN: Find erases your choices.** Investors > Match a raise > Seed, Energy & climate: 54 investors appear. Press Find with the text box empty: every menu resets and the results vanish. Same on each try. `37c-match.png`, `37d-match.png`
6. **CONFUSING: the seed benchmark silently picks AI & software.** Search "seed benchmark": the filter bar shows 279 rounds and no industry; the median below uses 25 AI rounds. Any industry gives $5M from 86. `25b-bench.png`, `27-bench-any.png`
7. **CONFUSING: "Other California" is 102 on the map and 220 in the table below.** Capital flow. A note says unmapped cities are left off, but not which region loses more than half. Y Combinator and GV have only "CA" as their place; I infer, but did not confirm, that they sit in this row and so understate the Bay Area. `14-flow.png`
8. **CONFUSING: 90-day table shows lifetime money beside a 90-day total.** The column adds to about $3.1B under a heading of $1.7B. `04-last90-table.png`
9. **CONFUSING, phone: the filters in force are off screen** after tapping "raised in the last 90 days", and the table there has no date. `p2-last90.png`, `p3-table.png`
10. **UGLY, phone:** "Co-investors" is cut to "Co-investor" by the Filters button, and a comma starts a line after "62 rounds". `p6-co.png`, `p4-liveoak.png`

## 4. What would bring me back next Monday
1. A Monday list of new rounds in my sectors, with this round's amount and lead, and an honest date ("Oct 2026" when only the month is known).
2. Fill the company page from the source already cited: one line on what it does, website, earlier rounds. Do not rank a company on one known round without saying so.
3. Put the "young, funded, no investor found" list one click from the front, by sector, with new names marked.

## 5. Scores
- Useful in 30 seconds: 6. One click to 21 recent raises with sources; the weekly page was empty.
- Trust: 5. Numbers open to sources, but 83 of 277 dates in 2026 are the 1st of a month.
- Ease: 6. Search and side by side are quick; Find wipes the form.
- Looks: 8. The sky is striking and the light version reads as a printed atlas.
- Phone: 7. No sideways scroll on the 14 screens I took; active filters are hidden.

## Limits
TechCrunch search and FinSMEs were closed to me by robots.txt; I did not go around them. SEC pages not opened. Watchlist: starring worked; I could not test whether it reports news.
