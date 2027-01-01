# Brief N: five features on the new site

Read ops/briefs/RULES.md, docs/DESIGN.md and ops/briefs/I-tonight.md first. Work only in your worktree and branch. Do not push.
The site has four destinations (Tonight, Explore, Investors, Issues) over one sky. The owner removed Coverage, About and
the explanation box on Momentum: do not bring them back in any form. Add nothing to the main menu. Each feature must be
reachable from the place where a reader would want it, and through the search box. Simpler on screen, not busier.

Build in this order. Finish, test and commit each before the next.
1. **Round benchmarks.** On a startup's page and on any Explore answer: where a round sits among tracked rounds of the
   same stated stage, industry and period. Median, the middle half, the count, every number opening its records. Under
   20 rounds: say too few to compare and show the rounds. Never mix equity with debt or money of unstated kind.
2. **Investor match.** A founder states metro, industry, stage and size in plain words. Answer: investors with tracked
   rounds like that, ordered by a rule printed beside the list, each with the exact startups that put it there and the
   date of its latest one. No score, no percentage, no "best". Say that rounds with unnamed investors are missing.
3. **Paths.** From one investor or startup to another through shared rounds: the shortest chain, drawn as a line on the
   sky, each step naming the round and its source. If none exists, say so. Being in one round is not proof that people
   know each other; say that once.
4. **Watchlist.** Kept in this browser only. Star a startup or investor; a list shows what changed since the last visit,
   by comparing data dates. It works when storage is refused, and can be carried as a link.
5. **Fund radar and program outcomes**, folded into Investors: Texas funds that filed to raise, by date, with size and
   whether first or later fund; for each program, how many of its cohort later show a tracked raise, with the count and
   the time allowed, and no claim that the program caused it.

Rules that hold everywhere: gold is startups, blue is investors and actions; names and numbers are never cut off; dark
first, light as a printed atlas; keyboard, screen reader, reduced motion and no-WebGL all work; phone at 390 wide has no
sideways scroll; nothing loads from another site; first view under a second. No card walls, stat tiles, gradient text,
chips for everything or unexplained motion. Use the existing modules (`records.js`, `cite.js`, `request.js`, `stage.js`,
`ask.js`) before writing new ones. Write for a first-time reader in plain words.

Each feature gets checks in `tests/e2e/browse.py` (suite `use`, plus desk, phone and light) and unit tests for its
counting, recomputed in the test from core.json by separate code. Run the suites side by side, each under three minutes.
Look at your own screenshots at 1440 and 390 in both themes and fix what looks wrong before you call it done.
Save them in /tmp/claude-0/s/164913626115/scratchpad/features/. Leave site/data out of commits.
Report under 250 words: what is done, what each number rests on, what is weak.
