# Wildcatter

A public-source dashboard of the Texas startup ecosystem: who is building what, where, and who funds it.
Built with [Claude Code](https://claude.com/claude-code). Early and incomplete.

![Live map](docs/map-desktop.png)

| Capital flow | Momentum backtest |
|---|---|
| ![Capital flow](docs/flow.png) | ![Momentum](docs/momentum.png) |

Views: live map, capital flow, investors, startups, network, industries, metro face-off, momentum, the pulse,
stories, coverage.

## What the data shows so far
Each of these is a count of what is tracked, not of what exists.
- Austin has the most tracked startups, far ahead per resident; Dallas–Fort Worth and Houston follow.
- Health and biotech is the largest classified industry. About half of companies are unclassified, mostly those
  known only from filings.
- Most investors named in announcements have no headquarters in any source read, so the out-of-state share of
  Texas venture money cannot yet be stated.
- The momentum score's top 100 raised again more often than "most recent" or "most raised" rankings at three past
  dates; across the whole list it is no better than sorting by last raise.

## Run it
```bash
cd site && python3 -m http.server 8000
```
Then open http://localhost:8000.

## Rebuild the data
```bash
pip install -r requirements.txt
cd pipeline && python -m wildcatter build-db
```
Downloading fresh SEC files (`python -m wildcatter fetch`) needs `SEC_CONTACT_EMAIL` set to a real address,
as SEC fair-access rules require. It is never written to the repository.

## Layout
- `pipeline/` sources → clean layer → entity resolution → analytics → `site/data`
- `data/extracts/` Texas slices of bulk government data; `data/curated/` collected facts, each with its source
- `site/` static dashboard; `SPEC.md` definitions; `DECISIONS.md` choices; `STATUS.md` current state

## Limits
Counts are what is *tracked*. Form D does not name investors and many raises are never filed. A company known
only from a filing is labelled LIKELY, not VERIFIED. Collected batches were sample-checked by AI agents, not
people. Name matching measured 93.9% precision and 70.9% recall on 597 AI-labelled pairs. Patents, federal contracts and several state and city sources are not loaded. See `METHODOLOGY.md`.

## Docs
`SPEC.md` definitions · `METHODOLOGY.md` · `WALKTHROUGH.md` · `DECISIONS.md` · `BACKLOG.md` · `STATUS.md`
