# Status

Updated December 25, 2026. A new session can resume from this file.

## Where things stand

- Pipeline, ten views, coverage and about pages, tests and CI all work. The last browser run had 0 problems on desktop and phone.
- 2,967 headline startups, 2,666 unconfirmed, 1,870 investors, 7,572 rounds, 3,146 awards, 4,888 investor links.
- Records from a second collection were merged on December 26 (see DECISIONS.md). A company that rests on them counts only if `data/labels/added_review*.csv` marks it correct.
- Matching: precision 97.7%, recall 96.6% on 505 pairs. Main industry tag reasonable for 84 of 100.
- Held-out lists: see COVERAGE.md.

## How to work on it

1. `PYTHONPATH=pipeline python -m wildcatter build-db` rebuilds everything offline in about 40 seconds.
2. `PYTHONPATH=pipeline python -m pytest -q pipeline/tests` runs the rule tests in two seconds.
3. Push. CI opens every view in a browser and puts screenshots on the `ci-shots` branch.
4. To collect, edit `ops/request.txt` and push. Results are committed back, so pull before you push again.
5. Re-run `tools/er_eval.py` and `tools/classifier_eval.py` after changing a rule.

## Blockers

None for development. These need the owner:

- Whether to make the repository or the site public. GitHub Pages would serve `site/` as it is.
- A person to check a sample of the AI-made labels.

## Next

See `BACKLOG.md`. The first three: read more accelerator lists for very young startups, read more out-of-state portfolios, and source the remaining investor headquarters.
