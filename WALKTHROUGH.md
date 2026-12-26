# Walkthrough: how Wildcatter works

Written for someone who did not study computer science.

## The idea in one paragraph
Information about Texas startups is scattered: government filings, research grants, investors' websites,
accelerator lists, news. Wildcatter collects those pieces, works out which pieces are about the same company,
applies a written definition of "startup", and draws the result as a website. Nothing runs on a server: the
website is a folder of files.

## The assembly line
1. **Collect (raw).** Programs download government files. Other small programs ("parsers") read one investor
   or accelerator web page each. News facts were collected by AI agents and saved as spreadsheets (CSV).
2. **Clean.** Everything is rewritten into the same shape. A **mention** is one organisation as one source
   sees it: "APPTRONIK INC" in a grant file and "Apptronik" on an investor's page are two mentions.
3. **Match (entity resolution).** Decide which mentions are the same organisation. Same government ID, or
   same website and similar name, or same name in the same ZIP code: merge them.
4. **Judge (analytics).** Apply the four startup rules: Texas headquarters, young enough, an independent
   company, and at least one sign of venture or growth activity. Give a confidence label. Combine a filing and
   a press release that describe the same money into one round.
5. **Export.** Write compact data files that the website reads.
6. **Show.** Your browser loads the files and does all the filtering and adding up itself.

## Words you will hear
| Word | Meaning |
|---|---|
| Pipeline | The chain of steps above |
| DuckDB | A small database that lives in one file |
| Parquet | A compact file format for tables |
| JSON | A text format for data that web pages read easily |
| Parser / scraper | A program that reads facts off a web page |
| robots.txt | A file where a website says which automated visitors may read what |
| Static site | A website that is only files; cheap to host |
| Form D | A short notice a company files with the SEC after raising money privately |
| SBIR / STTR | Federal research grants to small businesses |
| CBSA | The Census Bureau's definition of a metro area |
| Git commit | A saved, labelled snapshot of the project |

## Where things live
`pipeline/wildcatter/` code · `data/extracts/` Texas slices of government files · `data/curated/` collected
facts with sources · `data/quarantine/` batches that failed checking · `data/labels/` check results ·
`site/` the website.

## 25 likely interview questions

**1. What problem does this solve?** There is no free, sourced, single view of who is building what in Texas
and who funds them.

**2. Why not use a commercial database?** Their terms forbid republishing, and the point is that anyone can
check every number.

**3. How do you define a startup?** Four rules in `SPEC.md`: Texas HQ, age, independent operating company,
and a venture or growth signal. Each is a test in code.

**4. How do you know two records are the same company?** A score from shared IDs, web domain, name
similarity and location. 0.80 or higher merges. Every decision is stored with its reason.

**5. Tell me about a bug.** Federal award data used `000000000` as a placeholder ID for hundreds of firms.
The matcher treated them as one company, which produced a profile with 2,391 grants. I added a validity check
and a test.

**6. How accurate is the data?** Collected batches were sampled against their sources by separate AI agents;
over 5% wrong meant rejection. Several batches failed first time and were fixed. Matching measured 93.9% precision and 70.9%
recall on 597 AI-labelled pairs.

**7. What did the failed batches teach you?** Collectors guessed: a headquarters from a list of offices, the
article's date as the deal date, a company's lifetime total as one round.

**8. Why can't you say how much each investor put in?** Announcements give the round total, not each cheque.
Splitting it evenly would be invented data.

**9. Why are some investors missing from filings?** Form D does not ask for them.

**10. How do you avoid counting money twice?** A filing and an announcement within 120 days with compatible
amounts are one round.

**11. Why keep grants and equity apart?** A grant is not an investment; adding them would overstate funding.

**12. What does VERIFIED mean?** Two independent kinds of source place the company in Texas.

**13. How do you know what you are missing?** Compare two independent routes. If filings find many companies
that lists do not, both are missing more. The estimate is rough and says so.

**14. What is in the map's dots?** The centre of a ZIP code or city, never a street address.

**15. How do you protect privacy?** Street addresses, phone numbers, emails and people's names are dropped on
arrival, and a test fails if an email appears in the data.

**16. Why a static site?** It is free to host, fast and hard to break.

**17. What is robots.txt and did you follow it?** The site owner's instructions to automated readers. The
fetcher checks it before every page. One state site blocks AI crawlers by name; those rows are held out.

**18. How does the momentum score work?** Six recent-activity measures, each scaled and weighted. You can
change the weights.

**19. Does it predict anything?** Its top 100 went on to raise more often than two simple rankings in past
periods. Across the whole list it is no better than "who raised most recently". And the test uses companies
tracked today, which flatters every method.

**20. What is survivorship bias here?** Companies that failed early are less likely to be on today's lists,
so the past looks more successful than it was.

**21. Why are so many industries "unclassified"?** A filing does not say what a company does.

**22. How would you scale it?** The slow part is collecting from websites. Government files are already
automated; matching would need better blocking at ten times the size.

**23. What would you do next?** Patents and federal contracts, a held-out list to measure completeness, and
human review of the AI-labelled pairs.

**24. What did AI do and what did you do?** AI agents (Claude Code) wrote the code, collected and checked
data. A person set the goal, the rules and the decisions such as which sources to use.

**25. What should a reader not conclude?** That a count is complete, that a trend is a cause, or that any of
this is investment advice.
