# Stream K: who was in the 300 largest rounds that name nobody

Only 1,027 of 5,159 tracked rounds name an investor. `ops/research/unnamed_300.csv` lists the 300 largest that do not
($26.5B of the $40.7B raised in unnamed rounds). For each, find a public page that says who invested.
Read RULES.md and docs/COLLECTING.md first.

## How
- Look in this order: the company's own announcement (newsroom, blog, press release wire), the investor's own
  announcement or portfolio page, then local or trade news. Never Crunchbase, PitchBook, LinkedIn, Tracxn, CB Insights
  or anything behind a login or paywall. Read pages with `python3 tools/fetch_page.py URL --text`; a search result's
  title or snippet is never a source.
- Never collect from the four held-out coverage lists named in docs/COLLECTING.md.
- Form D never names investors. A page must tie the investor to THIS round: the same company, an amount that fits
  (rounded, or the filing's amount as part of a larger announced round), and a date within the window the build uses
  to join an announcement to a filing (see `rounds.py`). "Investors include X" with no round named supports a link
  in an investor list, never membership of this round.
- Lead only when the page says led, co-led or lead. Write no check sizes. Existing and new investors both count when
  the page says they took part.
- `amount_kind` is equity only when the page says equity or venture funding or names a priced stage; otherwise
  `undisclosed`. Money for equity and debt together is `mixed`, or two rows if the page gives the split.
- Individuals: name one only if the page names them as an investor in the round and they are a public figure in that
  role; otherwise leave them out and say "individuals not listed" in notes.
- Work down the list from the top. Stop at rank 300 or after about 600 page reads. Do not pad: "no page names an
  investor" is a finding, and the log must say so with what you searched.

## Look for trouble too
Several of the largest rows may not belong in a total of startup equity: a company already public when it filed
(a PIPE), a reorganisation or share exchange, a fund or property vehicle, a merger price, a company no longer in Texas
at that date, or one raise recorded twice. Do not change them. List each in `ops/research/names_doubts.csv`: company_id,
date, amount, what looks wrong, the page that shows it, what you would do.

## Write
- `data/curated/rounds/names_2026.csv`, same columns as the other rounds files, one row for each round found.
- `ops/research/names_log.csv`: rank, company, pages read, result (named / not named / doubt), note.
- Run `python3 tools/validate_curated.py`, the pipeline tests and `PYTHONPATH=pipeline python3 -m wildcatter build-db`.
  Check that your rows joined the filing they describe and did not create a second round; report how many joined.
  Restore `site/data` and `docs/COVERAGE.md` afterwards with git checkout.
- Commit small steps to `stream/names`. A separate checker will read a random sample; more than 5% wrong and the
  batch is rejected.
Final message under 250 words: rounds named, share of the 300 and of the $26.5B, investors new to the database, how
many joined, doubts found, what refused us, and what you trust least.
