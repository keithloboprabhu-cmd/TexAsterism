# Asterism

A dashboard of the Texas startup ecosystem, built only from public sources: who is building what and where, who funds it, and how the metros compare.

![The night sky: tracked Texas startups as stars](docs/img/sky.jpg)

![Map of tracked Texas startups](docs/img/map.jpg)

Asterism (formerly Caprock and Wildcatter; the repository and Python package keep the old name). The front door is a night sky: every tracked startup is a star above the Texas horizon, placed west to east by metro and raised by the equity it has taken in, with each investor's portfolio drawn as a constellation and a year control that replays the sky filling in. Beside it is a street-level map with a list of the startups and investors in view. A Briefing page states what the records show (what changed, where, who, and what to read with care), each statement with its counts and its records. A command bar opens on Ctrl or Cmd K. The interface follows [DESIGN.md](DESIGN.md).

As of December 29, 2026 it tracks **3,427 startups**, **2,410 investors** (177 based in Texas) and **$54.1B** in equity raised since 2015. Another $3.3B was announced without any source saying it was equity, so it is counted apart. [CORRECTIONS.md](CORRECTIONS.md) says what was wrong before. "Tracked" means found in public sources. It misses a lot, and the [Coverage page](COVERAGE.md) says how much.

## See it run

```bash
git clone https://github.com/keithloboprabhu-cmd/wildcatter && cd wildcatter
python3 -m http.server 8000 --directory site
```

Open http://localhost:8000. Nothing needs installing, because the built data is in the repo.

**A three-minute demo**

1. On the map, press **Play** and watch the state fill in from 2015.
2. Click the number of startups in the headline. The records behind it open on the right, each with its sources.
3. Set **Metro** to Houston and **Industry** to Energy & climate, then copy the address. The link holds the filters.
4. Open **Capital flow**, then any arc, to see the investor and startup pairs in it.
5. Open **Metro face-off** and switch to per 100,000 people.
6. Open **Momentum** and read the box at the top, which says the score barely beats sorting by the last raise.
7. Open **Coverage** to see what the site misses.

| Capital flow | Metro face-off |
|---|---|
| ![Capital flow](docs/img/flow.jpg) | ![Metro face-off](docs/img/metros.jpg) |
| **Startup profile** | **On a phone** |
| ![Startup profile](docs/img/profile.jpg) | ![Phone](docs/img/phone.jpg) |

## What the data shows

These describe the tracked records. They are not causes, and they are not advice.

- **Most of the money has no named investor.** Rounds worth 59% of tracked equity name nobody, mostly because Form D does not ask.
- **Bigger rounds bring outside money.** Among rounds with an investor we can place, 61% of those under $5M had someone from outside Texas, against 95% of those of $50M or more.
- **Austin leads per person by a wide margin:** 45 tracked startups per 100,000 people, against 11 in Dallas–Fort Worth and 8 in Houston. College Station is second at 12.
- **Money has come back since 2024.** Tracked equity peaked at $11.0B in 2021, fell to $4.7B in 2024, and reached $10.1B so far in 2026, much of it in a few very large rounds.
- **Nine in ten tracked startups are in three metros.** Outside them, research awards are often the only public record.

## How it works

```mermaid
flowchart LR
  A[Public sources] -->|GitHub Actions, weekly| B[data/extracts]
  N[News facts read by AI] --> C[data/curated]
  B --> D[(DuckDB: raw, clean, analytics)]
  C --> D
  D -->|match, reconcile, label| E[site/data JSON]
  E --> F[Static site: MapLibre, D3]
  L[Labelled pairs and held-out lists] -->|test| D
```

| Folder | What is in it |
|---|---|
| `pipeline/wildcatter` | collection, matching, definitions, export |
| `data` | committed extracts, curated facts, labels used for testing |
| `site` | the whole website |
| `pipeline/tests`, `tests/e2e` | rule tests, data checks, browser test |

Rebuild everything offline in about 40 seconds:

```bash
pip install -r requirements.txt
PYTHONPATH=pipeline python -m wildcatter build-db
PYTHONPATH=pipeline python -m wildcatter issue      # each Monday, after a build: set the week's issue in data/issues (never rewritten)
PYTHONPATH=pipeline python -m pytest -q pipeline/tests
```

To refresh the sources, put a command such as `fetch formd` in `ops/request.txt` and push. The job needs a repository secret named `SEC_CONTACT_EMAIL`, because SEC asks automated clients to say who they are.

## Limits

- An AI read the news, labelled the test pairs and checked the samples. No person has reviewed them. Every fact links to its source.
- On two published lists it never collects from, it had 5 of 49 and 17 of 38 names.
- Out-of-state investors are undercounted, because Texas portfolio pages are the ones read in full.
- News rounds do not refresh by themselves. Federal filings and portfolio pages do.
- Industry tags come from keyword rules and are approximate.

Read more: [METHODOLOGY](METHODOLOGY.md), [DECISIONS](DECISIONS.md), [WALKTHROUGH](WALKTHROUGH.md), [SPEC](SPEC.md), [STATUS](STATUS.md), [BACKLOG](BACKLOG.md).

Built with [Claude Code](https://claude.com/claude-code). Map boundaries and roads: U.S. Census Bureau (public domain). Font: Inter (SIL OFL). Icons: Lucide (ISC). The interface follows the minimal-design-system skill (MIT), kept with the UI/UX Pro Max skill (MIT) in `.claude/skills`.
