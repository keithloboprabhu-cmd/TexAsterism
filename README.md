# Wildcatter

A public-source dashboard of the Texas startup ecosystem: who is building what, where, and who funds it.
Built with [Claude Code](https://claude.com/claude-code). Early and incomplete.

![Live map](docs/map-desktop.png)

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
Counts are what is *tracked*, not everything that exists. Form D does not name investors and many raises are never
filed. A company known only from a filing is labelled LIKELY, not VERIFIED. Collected batches have not yet been
independently verified, and matching accuracy has not yet been measured.
