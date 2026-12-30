# Brief: write the best possible prompt to take Asterism further

Paste this into Claude chat and ask it to write a prompt for Claude Code. The goal of that prompt is to raise
Asterism from "good working dashboard" to something a Texas VC, founder or reporter would keep open.

## What Asterism is

A public, free, static web dashboard of the Texas startup economy, built only from public sources. It maps
startups, investors and the money between them from 2015 to now. Every number opens the records and source
links behind it. It says "tracked", never "all".

## Where it stood (28 Dec 2026; the figures of today are in the README)

- **Data:** 2,966 tracked startups (740 verified by two independent kinds of source), 2,666 more held back as
  unconfirmed, 1,870 investors (175 based in Texas), $62.1B equity across 7,571 rounds, 3,146 federal and
  state awards, 154 sourced exits. Built with Python and DuckDB from SEC Form D and ADV, SBIR, NIH, NSF,
  USAspending, Texas state records, investor portfolio pages, accelerator lists and free news.
- **Known gaps:** checked against two outside lists it never collected from, it had 5 of 49 and 17 of 38. Only
  51 of the 175 Texas investors have had their portfolio pages read (a research pass on the other 124 is
  running now). Street addresses exist for 269 startups and 107 firms; a spot check found 35 of 40 current.
  Some companies appear twice. Some descriptions are raw award titles.
- **Product:** static site, vanilla JavaScript, MapLibre and d3, no outside requests, loads in under a second.
  Views: Night sky (home), Map, Startups, Investors, Capital flow, Co-investors, Industries, Metro face-off,
  Momentum, The Pulse, Stories, Coverage, About. Shared filters in the URL, search, command bar, CSV export,
  embeds, dark and light themes, phone layout.
- **Brand:** the night sky. Every startup is a star above a Texas horizon: across is metro west to east, up is
  equity raised, brightness is recency. An investor's portfolio is drawn as a constellation. Gold means
  startup, blue means investor or action. The logo is a star chart of Texas. Design follows a minimal,
  shadcn-style system: neutral zinc, Inter, bordered cards.
- **Tests:** 74 pipeline tests and a browser suite covering every view on desktop, phone and light theme.

## Rules that must not be broken

- Public sources only. Respect robots.txt, rate limits and site terms. No Crunchbase, PitchBook, LinkedIn, or
  anything behind a login, paywall or bot check. No paid APIs.
- Never invent, estimate silently or use placeholder data. Unknown stays unknown.
- Form D gives raises, not investors. Never double count a round that appears in two sources. Never split a
  round between investors or credit each with the full amount.
- Keep equity, debt, grants, contracts, fund raises and acquisition prices separate.
- No personal contact details or home addresses. No logos without permission.
- No causal claims from correlations and no investment advice.
- A separate checker samples every batch of new data; a batch with more than 5% wrong rows is rejected.

## What is still weak (honest list)

1. **Coverage.** Probably well under half of Texas startups, and thinnest for the youngest ones.
2. **No intelligence layer.** It shows data but does not tell you what matters: what changed, what is unusual,
   who to know, what is overlooked. Insights must stay descriptive and sourced, not predictions.
3. **Depth of the inner pages.** Stories are short. Profiles list facts but do not compare or rank.
4. **Entity quality.** Duplicates, closed companies not yet marked, thin descriptions.
5. **The night sky is one view.** It could do more: compare years, industries as colour, saved views.
6. **Not launched.** No public URL, no update cadence shown, no way for founders to claim or correct a record.

## What the prompt should do

Ask Claude chat to write a prompt that:

- States one clear outcome per workstream with a measurable finish line (for example "read every Texas
  investor's portfolio page and report how many Texas companies each one added").
- Puts data accuracy ahead of volume, and requires the sampled check and an honest count at the end.
- Defines the intelligence layer concretely: which questions it answers, for whom, and what makes an insight
  worth showing (size of effect, sample size, recency), with every insight linked to its records.
- Protects what works: the night-sky concept, the constellation brand, the minimal system, the speed, the
  rules above.
- Requires looking at the real site in a browser at desktop and phone sizes, and an outside critique, before
  calling anything done.
- Says what to do when a goal cannot be met honestly: report the real number and why.

## Questions for the owner to answer first

- Who is the first audience: VCs, founders or reporters? It changes what "insight" means.
- Is the goal a public launch, a private tool, or a portfolio piece?
- Is "Texas startup" defined by headquarters only, or should significant Texas operations count?
- How much should the night sky lead versus the map and the tables?
