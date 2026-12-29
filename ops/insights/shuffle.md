# Shuffle test

Run on the build of 2026-12-29 (Form D through 2026-09-30), method version 2.1, 20 shuffled runs of each kind.
To repeat: `PYTHONPATH=pipeline python3 -m wildcatter insights-shuffle`.

The engine is run from start to finish on data in which one kind of label has been made meaningless, and the comparisons that still ship are counted.
A sound engine ships almost none. Single facts list records and test nothing, so they are not part of this count.

| Labels shuffled | Comparisons tried per run | Shipped on the real data | Shipped across all shuffled runs | Shuffled runs with any |
|---|---|---|---|---|
| Period (each filing gets a random date in the 48 months the windows cover) | 240 | 0 | 0 | 0 of 20 |
| Group (sector dealt out again among startups; metro among startups and funds together; program among cohort places; headquarters and type among investors) | 164 | 2 | 0 | 0 of 20 |

- period: shipped per shuffled run: [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
- group: shipped per shuffled run: [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]

What each shuffle can and cannot show: the period shuffle tests comparisons between periods and leaves comparisons between groups as they are; the group shuffle does the reverse. A change that is true statewide would still appear inside a randomly drawn group, so only the matching kind is counted for each shuffle.

## How to read the number

Gate 3 holds the share of false findings among comparisons that pass it to about 5%, so a shuffled run with one finding now and then is expected; many, or the same one again and again, would mean a fault. Twenty runs give a rough rate, not a precise one.

## What the first run of this test found (December 28, 2026)

The first design shipped 26 period findings in 20 shuffled runs (13 runs had at least one) and 7 group findings (6 runs). Both were faults in the test, and both were worth finding:

- A startup's first raise and a fund manager's first filing were worked out again from the shuffled dates. The earliest of several random dates always lands early, so every shuffle showed first-time raisers and new managers falling. 'First' is now marked once, from the real dates, and travels with the record. The real data never had this fault, since real firsts are in their real order, but the shuffle could not have vouched for those two measures until it was fixed.
- Metros were dealt out again among startups and among funds separately, which leaves the difference between where funds sit and where startups sit untouched, so the one comparison of funds against startups kept shipping. Metros are now dealt across startups and funds together.

Neither fix changed a gate or a threshold, and the findings on the real data were the same before and after.

## Run again after the independent check (method version 1.1)

An independent check changed how fund managers are told apart (by the officers and directors their filings share, not by the first word of a fund's name) and what several single facts count. The mark for a manager's first filing is still made once, from the real dates, on the new key. The table above is from the engine as it stands after those changes.

## Run again for the second set of questions (method version 2.0)

Eight families were added and 88 more comparisons are tried in each run, all between groups. The group shuffle now also deals out which program a cohort place belongs to and where each investor is based and of what type, so that the new comparisons between programs and between Texas-based and other investors are made meaningless too. One thing it does not shuffle: a comparison of one named investor against its peers keeps that investor's own rounds. Those comparisons rest on news and are stopped by gate 4 whatever they show, so none can ship on real or shuffled data. A duplicated program place (one startup dealt the same program twice) can occur in shuffled data and not in real data; it counts the startup once.

The first run with these families shipped 1 group finding in 20 shuffled runs (3,300 comparisons): the median gap between Form D raises in one sector. One in 20 runs is within what gate 3 allows, but the cause was a fault worth fixing. The comparison counted every gap as a separate record, and a startup with several raises has several gaps that are alike, so a sector that happened to be dealt one such startup looked different. On the real data the same fault had put 29 gaps from 4 startups on one side of a comparison that the widened interval then stopped. The comparison now counts each startup once, at the median of its own gaps. That is stricter, no gate changed, and no gap comparison shipped on the real data before or after. The table above is from the run after the fix.

## Run again after the independent recount (December 29, 2026)

An independent recount (ops/truth/recount.md) changed wording and several definitions (DECISIONS.md 121 to 129): only programs recorded as based in Texas, a round of mixed or unstated kind counted as unknown in the awards comparisons, a round dated as exactly as the source that gives its date, and others. No gate or threshold was loosened. A new check, the reading test, withholds a finding whose headline moves by more than a quarter when a tenth of the rounds that name an investor are hidden. It is applied to the real data only: it can withhold a finding and never add one, so leaving it out of the shuffled runs can only overstate what they ship. The column for the real data counts findings after the reading test. The table above is from the engine as it stands after these changes.
