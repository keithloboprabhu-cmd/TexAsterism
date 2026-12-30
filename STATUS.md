# Status

Last updated 30 Dec 2026. Written so a new session can pick this up cold.

## Where things are

- **Integration branch:** `claude/asterism-instrument`, folder `/home/user/asterism`, cut from `claude/caprock`.
  `main` still has an older design. Nothing is public.
- **The programme** is the owner's brief "from a dashboard to the instrument Texas venture runs on". Its phases:
  Truth, one perfect slice, engine and data in parallel, the other features, launch kit, critic rounds, report.
- **Rules** for every stream are in `ops/briefs/RULES.md`. Each stream has its own brief there, its own folder
  and its own branch. The one who collects never checks; the one who builds never judges.

## Done

- **Truth.** Correctness, headquarters and the doubtful large rounds are settled and checked. 3,446 tracked startups, 2,498 investors (261 in Texas), $55.7B equity since 2015, $4.3B of a kind no source states. History in `CORRECTIONS.md`; error rate of every batch in `ops/research/LEDGER.md`.
- **The slice.** The Almanac design won and is the site.
- **Insight engine.** 426 questions tried, 13 findings ship, each recounted with separate code (`ops/truth/recount.py`). Notes in `ops/truth/recount.md`.
- **Features.** Explore with filter buttons, Ask (in search), findings, investor and startup dossiers, Compare, round sizes, investor match, paths, watchlist, funds, program outcomes, weekly issue, years control.
- **Coverage on four lists we never collect from** is measured at every build and written to `COVERAGE.md`. Strong on funded firms, weak on young ones.

- **Critic round 2.** Done and fixed; scores and what was done in `ops/critics/round2.md`.
- **Descriptions and industries.** 451 startups described by hand, 2,418 with industries read by hand, both checked.

## Running

- Description batches 5 and 6 (130 advertising or cut-off descriptions rewritten, 120 startups with none), then a blind check.

## Next, in order

1. Finish batches 5 and 6. 2. Reset the back issues once, on the final data (`python -m wildcatter issue --reset --back 2025-01-06`). Never after launch. 3. Refresh the figures in `docs/launch/KIT.md`. 4. Final report.

## Known and open

- 18 startups whose newest filing gives an address outside Texas are Unconfirmed until a page of their own settles it (`ops/research/left_texas.csv`).
- Eight doubtful rounds are not settled. 45 rounds of companies on record in Texas ($326M) were filed from an address elsewhere and still count.
- Vascular Perfusion Solutions' $147M rests on its filing alone.
- 98 pairs of Form D filings with the same amount (about $60M) are kept as separate raises.
- Only about one equity round in five states a stage, so many round-size comparisons are too small to show.

## Decisions only the owner can make

- A proper trademark and domain check of the name Asterism.
- When to make the repository or the site public.
