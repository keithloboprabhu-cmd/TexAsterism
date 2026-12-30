# Status

Last updated 29 Dec 2026. Written so a new session can pick this up cold.

## Where things are

- **Integration branch:** `claude/asterism-instrument`, folder `/home/user/asterism`, cut from `claude/caprock`.
  `main` still has an older design. Nothing is public.
- **The programme** is the owner's brief "from a dashboard to the instrument Texas venture runs on". Its phases:
  Truth, one perfect slice, engine and data in parallel, the other features, launch kit, critic rounds, report.
- **Rules** for every stream are in `ops/briefs/RULES.md`. Each stream has its own brief there, its own folder
  and its own branch. The one who collects never checks; the one who builds never judges.

## Done

- **Truth.** Correctness, headquarters and the doubtful large rounds are settled and checked. 3,398 tracked startups, 2,410 investors, $53.6B equity since 2015, $3.3B of a kind no source states. History in `CORRECTIONS.md`; error rate of every batch in `ops/research/LEDGER.md`.
- **The slice.** The Almanac design won and is the site.
- **Insight engine.** 426 questions tried, 11 findings ship, each recounted with separate code (`ops/truth/recount.py`). Notes in `ops/truth/recount.md`.
- **Features.** Explore with filter buttons, Ask (in search), findings, investor and startup dossiers, Compare, round sizes, investor match, paths, watchlist, funds, program outcomes, weekly issue, years control.
- **Coverage on four lists we never collect from** is measured at every build and written to `COVERAGE.md`. Strong on funded firms, weak on young ones.

## Running

| Stream | Brief | Folder, branch |
|---|---|---|
| O investors outside Texas | `ops/briefs/O-outside.md` | `/home/user/ast-outside`, `stream/outside`: checked (1.8% wrong), fixed and merged |
| Q young startups | `ops/briefs/Q-young.md` | `/home/user/ast-young2`, `stream/young2`: first check failed (8.3% wrong places), every place being reread |
| R where investors are based | `ops/briefs/R-investor-hq.md` | `/home/user/ast-invhq`, `stream/invhq` |

## Next, in order

1. Check and merge Q and R; rebuild; rerun the recount.
2. Reset the back issues once, on the final data (`python -m wildcatter issue --reset --back 2025-01-06`). Never after launch. 3. Launch kit (prepared, not launched). 4. Two critic rounds with four critics. 5. Final report.

## Known and open

- 18 startups whose newest filing gives an address outside Texas are Unconfirmed until a page of their own settles it (`ops/research/left_texas.csv`).
- Eight doubtful rounds are not settled, and about 280 smaller rounds have a filing address outside Texas and were not checked one by one.
- Vascular Perfusion Solutions' $147M rests on its filing alone.
- 98 pairs of Form D filings with the same amount (about $60M) are kept as separate raises.
- Only about one equity round in five states a stage, so many round-size comparisons are too small to show.

## Decisions only the owner can make

- A proper trademark and domain check of the name Asterism.
- When to make the repository or the site public.
