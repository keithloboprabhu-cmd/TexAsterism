# Status

Updated December 25, 2026. A new session can resume from this file.

## Where things stand

- Pipeline, ten views, coverage and about pages, tests and CI all work. The last browser run had 0 problems on desktop and phone.
- 2,833 headline startups (about 600 verified), 2,313 unconfirmed, 1,323 investors, 7,330 rounds, 3,114 awards, 3,644 investor links.
- Matching: precision 97.7%, recall 96.6% on 505 pairs. Main industry tag reasonable for 84 of 100.
- Held-out lists: 5 of 49 and 17 of 38 tracked.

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
