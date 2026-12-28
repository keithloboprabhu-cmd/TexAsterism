# Status

Last updated 28 Dec 2026. Written so a new session can pick this up cold.

## Where things are

- **Integration branch:** `claude/asterism-instrument`, folder `/home/user/asterism`, cut from `claude/caprock`.
  `main` still has an older design. Nothing is public.
- **The programme** is the owner's brief "from a dashboard to the instrument Texas venture runs on". Its phases:
  Truth, one perfect slice, engine and data in parallel, the other features, launch kit, critic rounds, report.
- **Rules** for every stream are in `ops/briefs/RULES.md`. Each stream has its own brief there, its own folder
  and its own branch. The one who collects never checks; the one who builds never judges.

## Phase 1, Truth (in progress)

| Stream | Brief | Folder, branch | State |
|---|---|---|---|
| A data correctness | `ops/briefs/A-correctness.md` | `/home/user/ast-correct`, `stream/correctness` | running |
| B interface baseline | `ops/briefs/B-baseline.md` | `/home/user/asterism` (writes `ops/truth/ui-baseline.md`) | running |
| C insight engine | `ops/briefs/C-insights.md` | `/home/user/ast-insights`, `stream/insights` | running |

When A finishes: merge `stream/correctness` here, rebuild, publish `CORRECTIONS.md`. When C finishes: merge
`stream/insights`, rerun on corrected data. B is the "before" for every later comparison.

## Research already under way (started before this programme)

Collectors write into `/home/user/wildcatter-main` (branch `claude/caprock`, files not yet committed).
Their brief and logs are in the session scratchpad under `research/`.

- Five agents read the portfolio pages of the 124 Texas investors never read before. Batches 3, 4 and 5 are
  back (13, 13 and 14 firms kept; about 1,750 companies). Batches 1 and 2 are still running.
- Three agents collect accelerator and university program lists by region; one collects 2025 and 2026 funding news.
- Each batch gets an independent checker that re-fetches a sample of at least 50 rows. Over 5% wrong and the
  batch is rejected. Checkers for batches 3, 4 and 5 are running.
- Three lists were deleted because they were read after the site refused the fetcher (robots.txt): Hewlett
  Packard Enterprise, The Softeq Venture Studio, First Bight Ventures. The collectors' brief now forbids that.

Nothing from this research is in the site until its batch passes. Then: commit on `claude/caprock`, merge into
the integration branch, rebuild, and record per investor: date, link, Texas companies found, how many were new.

## Next, in order

1. Finish Truth: merge A, B, C; re-measure the facts table; take the corrected baseline.
2. One perfect slice: three subagents each build a different working Tonight and Explore on real insights;
   three critics judge; rebuild from the best. Screenshots to the owner.
3. Engine questions and section 7 data work in parallel.
4. Features in the brief's order. 5. Launch kit. 6. Two critic rounds. 7. Final report.

## Decisions only the owner can make

- A proper trademark and domain check of the name Asterism.
- When to make the repository or the site public.
