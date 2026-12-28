# Stream F: Ask, the plain-request parser

Folder `/home/user/ast-ask`, branch `stream/ask`. Read ops/briefs/RULES.md first.

One bar that understands plain requests such as "Houston climate startups that raised over $5M since 2024
with no Texas investor". A local parser: no AI, no network, no dependency. It must always show how the request
was read, as editable filters, and say plainly which part it could not understand.

## Build
`site/js/ask.js`, a pure module with no DOM access:

- `vocabulary(D)` builds the word lists from the loaded data (study `site/js/core.js` for the shape of `D`, the
  existing filters `F`, and `sel()`): metros and their common names (DFW, Dallas, Fort Worth, the Valley),
  cities, industries with everyday synonyms (climate, AI, biotech, fintech, space, chips), stages, investor
  names, statuses.
- `parse(text, vocab, today)` returns `{ subject, filters, chips, unread }`.
  - `subject`: startups, investors or rounds.
  - `filters`: a plain object another module can apply, covering place (metro, city), industry, amount raised
    (over, under, between, at least), dates (since 2024, in 2023, before 2020, last two years, this year),
    stage, investor conditions (backed by X, led by X, with no Texas investor, with out-of-state investors,
    with no tracked investor), public awards (with awards, over $1M in awards, no tracked equity), status
    (acquired, closed, no exit found), confidence, founded year, and ordering (largest, most recent, top 10).
  - `chips`: one per understood part, each with the characters it came from, its kind, its value and a plain
    label, in the order they appeared, so the interface can show and edit them.
  - `unread`: every span it could not use, verbatim. Never guess: an unknown word is reported, not dropped.
- `apply(parsed, D)` returns the matching startups, investors or rounds using the same rules as the rest of the
  site (unconfirmed records stay out unless asked for; future-dated deals are ignored).
- `toText(filters, vocab)` writes a request back from filters, so editing a chip rewrites the sentence.
- `toParams(filters)` and `fromParams(params)` so every request has a link.

Where a request needs something the data cannot support well (for example "led by": only about 600 rounds name
a lead), the parsed result carries a `basis` note with the share of records the condition can see.

## Prove it
- `tests/ask/ask.test.mjs`, run with `node --test`: at least 80 requests with the exact expected filters,
  including misspellings it should not guess at, requests with nothing understood, numbers in every common
  form ($5M, 5 million, 5m, $500k, 1.2B), and ambiguous words (Austin the city and the metro; "energy").
- A round trip test: `parse(toText(f))` gives `f` back for at least 30 filter sets.
- An application test on the real `site/data/core.json` loaded in Node: for ten requests, the count from
  `apply` equals the count from independent code you write in the test.
- `ops/ask/GRAMMAR.md`: what it understands, with examples, and what it deliberately does not.

Do not build any interface; another stream will. Keep the module small and readable.
