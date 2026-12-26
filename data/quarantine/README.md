# Rejected batches

Files here failed independent verification (more than 5% of sampled rows wrong) and are not loaded.
See `data/labels/verification_batch1.csv`. To restore one, fix its parser, re-run it and have a fresh sample checked.

| File | Problem |
|---|---|
| capital-southwest.csv | about 1 in 5 names taken from link slugs and wrong |
| multicoin-capital.csv | names read from logo alt text, about 3-5% garbled plus old names |
| health-wildcatters.csv | at least 30 of 109 names are run-together domain strings |
| houston-angel-network.csv | names built from file names, about 1 in 8 wrong; one link now serves a gambling site |
| rounds-news1.csv, exits-news1.csv | 6.7% and 10.3% wrong on a second sample (totals-to-date as round size, article date as deal date, maximum price as price); audited row by row and passed a fresh sample; audited copies are now in data/curated/ |

| Held, not rejected | Why |
|---|---|
| state-awards-gov-texas.csv | gov.texas.gov's robots.txt names ClaudeBot and other AI crawlers as blocked. Our fetcher's own agent string is allowed, but an AI did the collecting, so the owner decides whether to use these. |
