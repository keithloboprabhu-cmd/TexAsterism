# Brief R: where investors are based

Read RULES.md first. 1,492 of 2,410 investors have no known headquarters. Four findings are withheld or weakened because of it, and "Texas investors" is a guess until it falls.

Order: investors named in a round or on a portfolio page of the most tracked startups first; then those named in rounds of the last 24 months; then the rest. Sources: SEC Form ADV and Form D already in the database (match by legal name, and check it is the same firm); then the firm's own site. A page must say where the firm is based. An office list with no head office is "several offices", not a guess. A lawyer's or registered-agent address does not count. Individuals named as angels: leave their place empty, never look a person up.

Write `data/curated/investors/hq.csv` in the shape the build reads (look at how investor places are loaded; if a new file is needed, add it with a test and a validator rule). Say how each was found. Log what could not be placed and why in `ops/research/invhq_log.csv`. Also report names that are the same firm twice; join only with proof.

Commit after every hundred. Report how many of the first 300 were placed, how many turned out Texan, and which you trust least.
