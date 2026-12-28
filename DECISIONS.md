# Decisions

Choices made while building, newest last. Each says what was chosen, why, and what it costs.

1. **Rebuilt from the prompt.** The first session's files were lost before a commit, so only its brief and a small page shell survived. Everything here was written again. Lesson applied: commit after each step.
2. **Plain JavaScript modules, no framework or build step.** Any static host can serve `site/` as it is. Cost: more hand-written DOM code.
3. **MapLibre, no deck.gl.** deck.gl would add about 1 MB for effects MapLibre's heatmap and circle layers already give. Capital Flow arcs are SVG over an Albers map, which also works without WebGL.
4. **Precomputed JSON, not DuckDB in the browser.** `core.json` holds what every view needs (about 3 MB, far less compressed). Profiles load from 96 small shards when opened. DuckDB-WASM would add several megabytes before the first number.
5. **Collection runs in GitHub Actions.** The machine this was built on cannot reach sbir.gov, sec.gov or census.gov, and Actions is where the weekly refresh has to run anyway.
6. **The SEC contact address lives in a repository secret.** SEC asks automated clients to identify themselves. The address is never in the code, logs or data.
7. **Form D shows raises, never investors.** The form does not name them. Officers listed on it are used only to spot chains of sister entities and are never shown.
8. **Announced round and Form D within 120 days and 1.25 times the amount are one raise.** The announced amount is shown and both sources stay on the record. Looser windows merged separate rounds; tighter ones double counted.
9. **No split of rounds.** An investor's page shows how many rounds it joined and their full size, labelled as the size of the rounds. We never estimate a check.
10. **Three labels.** Verified needs two independent kinds of source for the Texas headquarters. Unconfirmed companies stay out of every headline number.
11. **Position is the ZIP or city center with a small fixed offset.** Street addresses are dropped on the way in, so a home address cannot leak.
12. **Clinics, homebuilders, breweries and numbered series need more than a Form D.** A review of the headline list found dozens of dialysis clinics from one chain. They were removed by rule, not by hand, and the rule has tests.
13. **Filler DUNS numbers are ignored.** The matching test showed that `000000000` had joined about 1,000 unrelated award winners into one record. IDs are now used only when they are nine real digits shared by at most three names.
14. **Short exact names merge but stay unconfirmed.** "Boxes" and "Boxes" are probably the same company. Probably is not enough for a headline.
15. **Standby equity lines do not count as money raised.** Filings of $100M or more sold in full to one or two buyers, and one announced $450M commitment, are listed without an amount. This took about $1.8B out of the total.
16. **The Texas investor batch was rejected, then checked in full.** Three of 45 sampled rows were wrong, over the 5% limit, so all 104 were checked. Five were fixed and one was removed.
17. **Some industry tags are set by hand.** 138 well-known companies had no text to classify. They are tagged in `industry_overrides.csv` and marked as such.
18. **The momentum score is published although it is weak.** It does no better than sorting by the most recent raise. The page says so first.
19. **divinc.org stayed in.** One tool refused the page on robots grounds. The pipeline's own robots.txt check, which follows the standard, allowed it.
20. **The repository is private and the site is not published.** Both are for the owner to decide.
21. **Screenshots come from CI.** No browser runs on the build machine. Each push opens every view in Chromium on desktop and phone and saves the pictures to the `ci-shots` branch.
22. **One small patch to the vendored MapLibre.** Inside a sandboxed frame, which is how previews and many embeds work, the map and its worker saw different origins and ignored each other, so the map stayed blank. The patched check accepts a `null` origin. The worker is created by the page itself, so nothing outside can reach it. A browser test covers it. Redo the patch when upgrading from 4.7.1.
23. **A second collection was merged, under stricter rules than the first.** Two samples of the merged result failed (27% then 7.5% of newly counted companies were wrong), so: private-equity lists were left out; added records need the full name when either side has no location; and a company that depends on added records counts only after its own review. All 196 such companies were reviewed by AI agents: 136 passed, 49 failed, 11 unsure. Investor links sampled 1.7% wrong. Cost: added lists only refresh into the headline after review.
24. **Renamed to Caprock, chosen by the owner.** Night-sky and horizon identity. The repository and Python package keep the old name. Other firms use the name (The CAPROCK Group, a wealth manager, and CapRock Partners, a real estate investor); clear it before a public launch.
25. **Real addresses on the map, asked for by the owner.** This replaces the ZIP-only rule. Current pins come from an organisation's website, Form ADV or a cited page; Form D and SBIR addresses are a separate layer, off by default, because spot checks found 7 of 29 wrong for today. Three independent samples scored 62%, 85% and 88% as the rules tightened. Even the last is short of the 5% error limit, so the site and METHODOLOGY state the accuracy instead of implying it.
26. **Usability pass.** Phones show four views and a More button instead of a 12-item sideways scroll. The map headline hides past zoom 8.5 so it does not cover streets. Stories open with their first paragraph in view. The investor list ignores batch years later than the data when giving the latest deal.
