<div align="center">

<a href="https://texasterism.vercel.app"><img src="docs/img/hero.gif" width="900" alt="Stars gather into the outline of Texas, the TexAsterism logo appears, and the sky of tracked startups opens. Filtering to space startups joins them into a constellation."></a>

# TexAsterism

**The Texas startup economy as a night sky, built only from public records.**

Every star is a startup. Its height is the equity it has raised. Every number opens the filing, award or article behind it.

### [Explore it live →](https://texasterism.vercel.app)

[![Tests](https://github.com/keithloboprabhu-cmd/TexAsterism/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/keithloboprabhu-cmd/TexAsterism/actions/workflows/ci.yml)
[![Weekly update](https://github.com/keithloboprabhu-cmd/TexAsterism/actions/workflows/collect.yml/badge.svg?branch=main)](https://github.com/keithloboprabhu-cmd/TexAsterism/actions/workflows/collect.yml)

| 3,463 | 2,521 | $56.3B | 49,747 |
|:---:|:---:|:---:|:---:|
| startups tracked | investors tracked | equity raised since 2015 | records examined |

<sub>As of December 30, 2026. The site updates itself every Monday.</sub></div>

## Why it exists

Nobody publishes an open list of Texas startups. The facts exist, but in pieces: SEC filings that never name the investors, news stories that name investors but not the check sizes, award databases, and more than a hundred portfolio pages. TexAsterism joins those pieces, shows its sources, and says plainly what it doesn't know.

## What it does

<table>
<tr>
<td width="50%"><img src="docs/img/space.jpg" alt="Space startups joined into a constellation"><br><b>Filters draw constellations.</b> Any set under 200 startups becomes its own asterism.</td>
<td width="50%"><img src="docs/img/investor.jpg" alt="LiveOak Ventures' page"><br><b>Every investor has a sky.</b> Its startups, the rounds it joined and the ones it led.</td>
</tr>
<tr>
<td><img src="docs/img/insights.jpg" alt="The Insights page"><br><b>Insights read the market.</b> Where rounds are moving, by industry and metro.</td>
<td><img src="docs/img/compare.jpg" alt="Two investors compared"><br><b>Compare investors.</b> Side by side, with the startups they share.</td>
</tr>
<tr>
<td><img src="docs/img/map.jpg" alt="Energy and climate startups on a map of Texas"><br><b>The same records as a map,</b> a table or round sizes.</td>
<td><img src="docs/img/flow.jpg" alt="Capital flowing into Texas from other regions"><br><b>Capital flow.</b> Where the investors behind Texas startups are based.</td>
</tr>
</table>

<img src="docs/img/phones.jpg" alt="The sky, a startup and the weekly news on a phone">

**Try this:** press <kbd>/</kbd> and type *austin startups founded since 2024 with no investor*.

## The hard parts

**The same money shows up twice.** A round is often both announced in the press and filed with the SEC, with different dates and amounts. Date windows, amount ratios and filing amendments decide when two records are one raise, so it's counted once. Removing double counts, misfiled debt and money raised outside Texas took the equity total *down* from $62.1B to $56.3B, and [every correction is written down](docs/CORRECTIONS.md).

**Names don't match across sources.** Records are compared on name, domain, location and government IDs. On 505 labeled pairs, matching scored 97.7% precision and 96.6% recall. On a second, harder set scored before any tuning, it was 96.2% and 81.7%.

**Filings don't name investors.** So a round shows its total and who took part. It's never split evenly, and no investor is credited with the full amount.

**Most patterns are noise.** Of 426 questions put to the data, 414 were rejected for thin samples, weak evidence or gaps that could be chance.

**An opening sky shouldn't wait for a database.** The first screen needs about 240 KB and appears before the full set of records arrives. There's no framework, no build step, and no request to any outside server.

## How it works

```mermaid
flowchart LR
  A["SEC, federal and state awards"] --> E[Extracts]
  B["Investor and accelerator pages"] --> E
  C["News, read and checked"] --> F[Curated facts]
  E --> D[("DuckDB")]
  F --> D
  D -->|"match · reconcile · label"| J["Static JSON"]
  J --> S["Site: canvas, D3, MapLibre"]
  S -->|"tests pass"| V["Vercel"]
```

Every Monday, GitHub Actions collects new filings, awards and portfolio pages, rebuilds the data and runs the tests. If they pass, the site deploys itself. If a check fails or a total jumps, the live site stays as it was and the attempt is set aside for review.

| | |
|---|---|
| **Data** | Python, DuckDB, Parquet |
| **Site** | plain JavaScript modules, Canvas, D3, MapLibre GL |
| **Tests** | pytest (349), Node (90), and Playwright runs on desktop, tablet and phone sizes in both themes |
| **Automation** | GitHub Actions, Vercel |

Collection follows robots.txt, rate limits and the SEC's access rules. Crunchbase, PitchBook, LinkedIn and anything behind a login or paywall are blocked in code.

## Run it

The built data is in the repo, so there's nothing to install:

```bash
git clone https://github.com/keithloboprabhu-cmd/TexAsterism && cd TexAsterism
python3 -m http.server 8000 --directory site
```

Then open http://localhost:8000. To rebuild the data offline (about 80 seconds) and test it:

```bash
pip install -r requirements.txt
PYTHONPATH=pipeline python -m wildcatter build-db
PYTHONPATH=pipeline python -m pytest -q pipeline/tests
```

| Folder | Contents |
|---|---|
| [`site/`](site) | the website |
| [`pipeline/`](pipeline/wildcatter) | collecting, matching, reconciling and exporting |
| [`data/`](data) | extracts, curated facts and the labeled test sets |
| [`docs/`](docs) | [methodology](docs/METHODOLOGY.md), [decisions](docs/DECISIONS.md), [corrections](docs/CORRECTIONS.md), [design](docs/DESIGN.md) |
| [`tests/`](tests), [`ops/`](ops) | browser tests, the weekly job and audit records |

`wildcatter` was the project's first name. The Python package still uses it.

## What it can't tell you

- **It isn't complete.** Against four outside lists it never collects from, it had 7 of 49, 17 of 38, 24 of 29 and 8 of 42 names. Very young companies are the weak spot.
- **AI did the reading.** AI agents read the news, labeled the test pairs and checked samples of each other's work. No person has reviewed those labels, which is why records link to their sources.
- **New press rounds wait for a check.** Filings, awards and portfolio pages refresh by themselves. A round in the news is added only after its article is read and verified.
- **It isn't investment advice.**

## Credits

Designed and directed by [Keith LoboPrabhu](https://github.com/keithloboprabhu-cmd), and built with [Claude Code](https://claude.com/claude-code).

Map data: U.S. Census Bureau. Fonts: Inter and Gloock (SIL OFL). Icons: Lucide (ISC).
