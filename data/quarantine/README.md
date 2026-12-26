# Rejected batches

Files here failed independent verification (more than 5% of sampled rows wrong) and are not loaded.
See `data/labels/verification_batch1.csv`. To restore one, fix its parser, re-run it and have a fresh sample checked.

| File | Problem |
|---|---|
| capital-southwest.csv | about 1 in 5 names taken from link slugs and wrong |
| multicoin-capital.csv | names read from logo alt text, about 3-5% garbled plus old names |
| health-wildcatters.csv | at least 30 of 109 names are run-together domain strings |
