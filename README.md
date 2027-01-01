# TexAsterism

A dashboard of the Texas startup ecosystem, built only from public sources: who is building what and where, who funds it, and how the metros compare. Live at **https://texas-asterism.vercel.app**, updated every Monday.

![The night sky: tracked Texas startups as stars](docs/img/sky.jpg)

![Map of tracked Texas startups](docs/img/map.jpg)

TexAsterism (formerly Asterism, Caprock and Wildcatter; the repository and Python package keep the old name). The front page is a night sky: every tracked startup is a star above the Texas horizon, placed west to east by metro and raised by the equity it has taken in, with filters for metro, industry, equity raised, date and investor above it. The same results show as a map, a table or round sizes. Tested findings sit under Issues, each with its counts, doubts and records. A command bar opens on Ctrl or Cmd K. The interface follows [DESIGN.md](DESIGN.md).

As of December 30, 2026 it tracks **3,463 startups**, **2,521 investors** (261 based in Texas) and **$56.3B** in equity raised since 2015. Another $4.3B was announced without any source saying it was equity, so it is counted apart. [CORRECTIONS.md](CORRECTIONS.md) says what was wrong before. "Tracked" means found in public sources. It misses a lot, and the [Coverage page](COVERAGE.md) says how much.

## See it run

```bash
git clone https://github.com/keithloboprabhu-cmd/wildcatter && cd wildcatter
python3 -m http.server 8000 --directory site
```

Open http://localhost:8000. Nothing needs installing, because the built data is in the repo.

**A three-minute demo**

1. On the sky, press **Play years** and watch the state fill in from 2015. Click any star.
2. Set **Metro** to Houston and **Industry** to Energy & climate, then copy the address. The link holds the filters. Click any number to open its records.
3. Press `/` and ask in plain words: "austin startups founded since 2024 with no investor".
4. Search for an investor, then **Co-investors** and **Path to…**.
5. Open **Investors**, then **For your raise**, and type what you are raising.
6. Open **Insights** and pick a metro or an industry: where rounds are moving, who is investing and which startups stand out. **Latest news** has each week's records.

| Capital flow | Metro face-off |
|---|---|
| ![Capital flow](docs/img/flow.jpg) | ![Metro face-off](docs/img/metros.jpg) |
| **Startup profile** | **On a phone** |
| ![Startup profile](docs/img/profile.jpg) | ![Phone](docs/img/phone.jpg) |

## What the data shows

These describe the tracked records. They are not causes, and they are not advice.

- **Most of the money names an investor, most of the rounds do not.** Rounds worth 23% of tracked equity name nobody, but three in four rounds do not, mostly because Form D does not ask.
- **Bigger rounds bring outside money.** Among rounds with an investor we can place, 67% of those under $5M had someone from outside Texas, against 98% of those of $50M or more.
- **Austin leads per person by a wide margin:** 53 tracked startups per 100,000 people, against 12 in Dallas–Fort Worth and 10 in Houston. College Station is second at 13.
- **Money has come back since 2024.** Tracked equity was $7.9B in 2021, fell to $4.2B in 2024, and reached $11.9B in 2026, much of it in a few very large rounds.
- **Nine in ten tracked startups are in three metros.** Outside them, research awards are often the only public record.

## How it works

```mermaid
flowchart LR
  A[Public sources] -->|GitHub Actions, every Monday| B[data/extracts]
  Q[Outlets' open feeds] -->|every Monday| R[data/queue: headlines to read]
  R --> N[Articles read by AI, then checked] --> C[data/curated]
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

Rebuild everything offline in about 80 seconds:

```bash
pip install -r requirements.txt
PYTHONPATH=pipeline python -m wildcatter build-db
PYTHONPATH=pipeline python -m pytest -q pipeline/tests
```

### Every Monday

`.github/workflows/collect.yml` reads what is new: each Form D filed since SEC's last quarterly file, federal awards, and investors' and programs' own pages. It lists new deal headlines in `data/queue/news.csv` for reading. Then `ops/refresh.sh` rebuilds the site data, sets the week's issue (never rewritten afterwards) and runs every check, and a gate compares the totals with last week's.

If a check fails or a total jumps, `main` stays as it is, the attempt goes to the branch `refresh-held`, and GitHub mails the owner. Run it by hand under Actions, collect, Run workflow. The job needs a repository secret named `SEC_CONTACT_EMAIL`, because SEC asks automated clients to say who they are.

## Limits

- An AI read the news, labelled the test pairs and checked the samples. No person has reviewed them. Every fact links to its source.
- On four published lists it never collects from, it had 7 of 49, 17 of 38, 24 of 29 and 8 of 42 names. Young companies are the weak spot.
- Out-of-state investors are undercounted, because Texas portfolio pages are the ones read in full.
- Headlines are found every Monday, but a round enters only after its article was read and checked. Filings, awards and portfolio pages refresh by themselves.
- Industries were read from text for seven startups in ten; a second reader agreed on 115 of 120. The rest come from the box a filing ticks, or are not classified.

Read more: [METHODOLOGY](METHODOLOGY.md), [DECISIONS](DECISIONS.md), [WALKTHROUGH](WALKTHROUGH.md), [SPEC](SPEC.md), [STATUS](STATUS.md), [BACKLOG](BACKLOG.md).

Built with [Claude Code](https://claude.com/claude-code). Map boundaries and roads: U.S. Census Bureau (public domain). Fonts: Inter and Gloock (both SIL OFL). Icons: Lucide (ISC). The interface follows the minimal-design-system skill (MIT), kept with the UI/UX Pro Max skill (MIT) in `.claude/skills`.
