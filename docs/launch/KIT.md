# Launch kit

Prepared, not launched. Nothing here has been sent or posted. The figures are from the build of December 30, 2026; run
`python3 ops/truth/facts.py` on the day and replace any that moved.

## Before it goes public: your decisions

1. **The name.** Have someone check "TexAsterism" for trademarks and buy the domain. Neither has been done.
2. **The old name.** The repository is still called `wildcatter`. Rename it before anyone links to it.
3. **Where it lives.** It is a folder of plain files (`site/`), so any static host works. No server, no database, no keys.
4. **Who answers corrections.** The site links to GitHub issues, which only work once the repository is public. Until then a reader has nowhere to write.
5. **A footer line.** Decide whether to say that it is not investment advice and that software helped collect the records. I would say both.
6. **The weekly issue.** From launch on, past issues are never rewritten. Corrections are added beside them.

## In one sentence

TexAsterism is a night sky of the Texas startup economy: every star is a company we track, and every number opens the public record it came from.

## To an investor you know

> Subject: a map of Texas startups you can check
>
> I built a free site that tracks 3,463 Texas startups and 2,521 investors from public records only: SEC filings, federal awards, investors' own pages and the press.
>
> Type your firm's name. You get your portfolio as a constellation, who you invest beside most, and which of your companies raised lately. Every number opens its records.
>
> Tell me one thing about your firm that is wrong. That is the most useful thing you could send me.

## To a reporter

> Subject: 223 Texas startups raised money nobody announced
>
> In the two years to December 28, 223 Texas startups told the SEC about 277 share sales for which we found no funding announcement in any source we read. The list is open, with a link to each filing.
>
> It comes from TexAsterism, a free site that tracks the Texas startup economy from public records. The method, the limits and a public list of what we got wrong are on the site and in the repository.
>
> One caution: "we found none" is not "there was none". We read a set list of outlets, so check any company you name.

## A post

> Texas startups, as a night sky.
>
> Each star is a company. Height is money raised. Pick an investor and lines join the companies it backed.
>
> Filter to your industry and the stars draw themselves into a shape. Click one and see who backed it, when, and the record that says so.
>
> 3,463 startups, 2,521 investors, public sources only. Free, no login.

## Questions you will get

**Is this every startup in Texas?** No. It is every one we found in public sources and could place in Texas. Young companies that never filed, won or announced anything are the ones most likely to be missing. `COVERAGE.md` shows how many of four outside lists we had, without ever copying from them.

**How can a number be wrong?** A Form D gives the amount sold, never the investors. News rounds give investors and often leave out who put in what. We match the two and count the money once. Where we were wrong, `CORRECTIONS.md` says so and by how much.

**Why is my company missing, or in the wrong city?** Most often because the only public record is a filing from a lawyer's office. Send a page that states it and it will be fixed.

**Do you rank investors?** No. A round's total is shown beside each investor that joined it. It is never split, and never called their money.

**Was AI used?** Yes. AI agents read the pages and wrote the records, and other agents that could not see their notes checked a sample of every batch. A batch with more than 5% wrong was thrown out and redone; three were. The totals are added up by ordinary code. No person has read every record, which is why each one links to its source. The log is in `ops/research/LEDGER.md`.

## On the day

1. `PYTHONPATH=pipeline python3 -m wildcatter build-db`, then the tests listed in the README.
2. `python3 tools/old_links.py EARLIER_CORE_JSON`, so saved links keep working.
3. Copy `site/` to the host. Open it on a real phone.
4. Write to ten investors you know first. Post after their corrections are in.
