# Stream C: the insight engine

Folder `/home/user/ast-insights`, branch `stream/insights`. Read ops/briefs/RULES.md first.

Today a browser script (`site/js/insights.js`) writes statements with loose thresholds. Replace it with an engine
in the pipeline: computed by code, tested, shipped as data. AI may never supply a number or a reason.

## What to build
`pipeline/wildcatter/insights.py`, run as a pipeline step after export, writing `site/data/insights.json` and
`ops/insights/rejected.csv`. Each insight is a structured record:

id, audience (vc, founder, reporter), question, finding (a sentence from a template filled with computed
values), numbers, comparison, effect (ratio or percentage points), sample sizes, time window, sources used,
share of relevant records it could see, method version, the ids of every record behind it (companies, rounds,
investors), tests (the result of each gate below), and alternatives (what else could explain it, from a fixed
list chosen by rule, never free text written by a model).

## An insight ships only if it passes all of these
1. Big enough: at least 1.5 times, or 10 percentage points, different from its comparison.
2. Enough evidence: at least 20 records on each side, or a plainly labeled single-fact item.
3. Unlikely to be noise: its interval excludes no difference, corrected for how many comparisons were run
   (bootstrap or exact intervals; Benjamini-Hochberg or stricter across everything tried in the run).
4. Not caused by our own collecting: it holds when recomputed on Form D alone, or on another source collected
   evenly over time. If it cannot be tested that way, it says so or does not ship.
5. Not one company: it holds without the largest round. If the finding is about concentration, say that.
6. Fair in time: a recent period is compared with earlier periods as they looked at the same point, allowing for
   late filings. Measure the filing lag from the data (Form D date of first sale against filing date, if the
   extract has both; otherwise say what you used).
Log every rejected candidate with the gate that stopped it. Publish tried, shipped and rejected counts in the
JSON. If three pass, ship three.

## Questions to try (each is a family of candidates across metros, sectors and windows)
What changed against the same window before. Startups with $1M or more in public awards and no tracked equity.
Companies whose last raise is longer ago than is typical for their peers, stated as a fact about timing.
Out-of-state firms with their first tracked Texas deal this year, and in what. Who invests alongside whom,
who leads, which pairs are new (say what share of rounds name anyone: it is under a fifth). Sectors and
metros with startups but few tracked investors. Texas funds that filed to raise recently. For founders: what
tracked rounds like mine look like (median, range, sample size). For reporters: records and firsts.

## Prove it
- Tests on small made-up tables with known answers, in test files only: each gate passes and fails when it should.
- A shuffle test: permute the period or group labels and run the engine; report how many findings get through.
  Aim for almost none; put the number in `ops/insights/shuffle.md`.
- `ops/insights/SCHEMA.md` documenting the JSON so the interface stream can build on it.

Do not change the interface beyond leaving `site/js/insights.js` working. Another stream is correcting round
double counts on its own branch; do not fix those yourself, but do not ship an insight that would flip if up
to $400M of equity moved.
