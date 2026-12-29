# Status

Last updated 29 Dec 2026. Written so a new session can pick this up cold.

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
| A data correctness | `ops/briefs/A-correctness.md` | `/home/user/ast-correct`, `stream/correctness` | done, checked blind at 2.0% wrong, merged |
| B interface baseline | `ops/briefs/B-baseline.md` | `ops/truth/ui-baseline.md` | done: 136 states, 43 defects |
| C insight engine | `ops/briefs/C-insights.md` | `/home/user/ast-insights`, `stream/insights` | done and corrected after a separate recomputation: 330 tried, 9 kept; to be recomputed on the corrected data before the site shows them |
| F Ask parser | `ops/briefs/F-ask.md` | `/home/user/ast-ask`, `stream/ask` | done, merged |
| G headquarters from company sites | `ops/briefs/G-hq.md` (on its branch) | `/home/user/ast-hq`, `stream/hq` | done, checked at 2.0% wrong, merged |

When A finishes: merge `stream/correctness` here, rebuild, publish `CORRECTIONS.md`. When C finishes: merge
`stream/insights`, rerun on corrected data. B is the "before" for every later comparison.

## Research, all batches checked

Committed on `claude/caprock` and merged here; results per batch in `ops/research/LEDGER.md`. A trial rebuild gives
3,114 tracked startups against 2,966 on the site now. **Rebuilt on 29 Dec with every correction: 3,452 tracked, $58.9B equity, $3.1B kind not stated.**

- Funding news 2025-26 failed its first check (14.5%), was re-read in full, and passed the second at 5.0%.
- Coverage on four lists we never collect from, before and after the research: MassChallenge Austin 2019 5 to 7 of
  49; Deloitte Fast 500 17 of 38, no change; Tech Tribune Houston 25 of 29, no change; Opportunity Austin A-LIST
  2025 5 of 42, no change. Strong on funded firms, weak on young ones. Stream G is aimed at that gap.
- Stream H (young startups) is done, checked at 3.1% wrong, merged: 123 more tracked startups.
- All three critics chose Almanac (48, 49 and 51 of 60). It is being rebuilt as the real site in `/home/user/ast-tonight` (`stream/tonight`, brief I).
- Running: insight engine second pass (`stream/insights`, brief J), investor names on the 300 largest unnamed rounds (`stream/names`, brief K), rows whose source refuses readers (`stream/resource`, brief L).

## Next, in order

1. Finish Truth: merge A, B, C; re-measure the facts table; take the corrected baseline.
2. One perfect slice: three subagents each build a different working Tonight and Explore on real insights;
   three critics judge; rebuild from the best. Screenshots to the owner.
3. Engine questions and section 7 data work in parallel.
4. Features in the brief's order. 5. Launch kit. 6. Two critic rounds. 7. Final report.

## Decisions only the owner can make

- A proper trademark and domain check of the name Asterism.
- When to make the repository or the site public.
