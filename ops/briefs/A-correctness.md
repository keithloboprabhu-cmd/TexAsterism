# Stream A: data correctness ("Truth")

Folder `/home/user/ast-correct`, branch `stream/correctness`. Read ops/briefs/RULES.md first.

Reproduce the build and the tests, then resolve these suspects and search for the same patterns everywhere.

1. **Rounds counted twice.** 31 pairs of a Form D filing and an announced round for the same company fall within
   a year and within 1.25 times each other's size, yet count separately (up to about $385M). Find them all
   (measure it yourself; the count may differ). Decide every pair with a reason: same money or not. Fix the
   matching rule in the pipeline where a rule can decide it, and use a curated override file where only a
   person reading the sources can. Add tests.
2. **Union** shows $50M in May 2025 and $51.3M in September 2025, both from the same newsletter. Read the
   sources and decide.
3. **Stage labels.** Mavria's $130M round is labeled pre-seed and Warhound's $200M round is labeled seed. Read
   the sources. Then find every round whose stated stage looks wrong for its size and check the largest 20.
4. Look for other errors of the same kinds: one company under two records, the same round under two dates,
   an amount that is a fund size or a debt facility recorded as equity, a round credited to the wrong company.

Done when: every pair is listed in `ops/truth/round-pairs.csv` with a decision and a reason; `docs/CORRECTIONS.md`
at the repo root states the change to total tracked equity before and after, with the list of corrections;
the tests pass; and `ops/truth/facts.md` holds this table measured again on the corrected build, with the
SQL or code that produced each line:

equity rounds for tracked startups; rounds that name an investor; rounds that name a lead; rounds with a
stated stage; startups with a founding year; startups with a description; investor links with a year;
investors with no known headquarters; Texas investors with any linked startup; startups with two or more
dated raises; the last Form D date; tracked startups; total tracked equity.

You may read source pages with the fetch tool. You may not add new companies or rounds; that is another stream.
