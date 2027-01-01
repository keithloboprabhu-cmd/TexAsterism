# Walkthrough

How TexAsterism works, for someone who does not write code for a living. Read it once and you can explain the project. The last part has 25 questions an interviewer might ask, with answers.

## The idea in one minute

Nobody publishes a full list of Texas startups. But startups leave traces. They file a form with the SEC when they raise money. They win federal research awards. Their investors list them. Reporters write about them. TexAsterism collects those traces, works out which ones belong to the same company, decides which companies count as startups, and draws the result.

It is an assembly line with five stations.

### 1. Collect

A program downloads public files on a schedule. The biggest is SEC Form D, the notice a company files when it sells shares privately: 57,809 filings that mention Texas issuers. Others come from SBIR (federal research awards), state funds and 47 investor and accelerator pages. An AI read news stories and wrote down only facts: who raised, how much, when, from whom, and the link.

The collecting runs on GitHub's computers through a service called **GitHub Actions**, which runs a list of commands when you push code or on a timer.

*Where:* `pipeline/wildcatter/sources/`

### 2. Clean

Each source spells things its own way. "The Acme Co., Inc." and "ACME" need to look alike before they can be compared, so names are lowercased and stripped of endings like Inc. and LLC. Street addresses are thrown away here, before anything is stored.

*Where:* `names.py`, `geo.py`

### 3. Match

This is the hard part. Is "FluxWorks" in a Houston article the same as "FLUXWORKS, INC." on a NASA award? Comparing every record with every other would take about 700 million comparisons. So the program compares only records that share something, such as a name or a website. That shortcut is called **blocking**. Each pair gets a score from 0 to 1, and pairs at 0.80 or more are merged.

To know whether it works, 505 pairs were labelled "same" or "different", and the program was graded on them. **Precision** asks how many of its merges were right (97.7%). **Recall** asks how many true matches it found (96.6%). On a second, harder set the recall was 81.7%.

*Where:* `resolve.py`

### 4. Decide

Two decisions happen here.

**Is it a startup?** Most Form D filers are real estate deals, oil wells and funds. Four rules sort them out: Texas headquarters, young enough, a real operating company, and at least one sign of growth or venture backing. Of 46,241 organizations examined, 2,967 make the headline.

**Is it the same money?** A company files a Form D for $9M in March and announces "$10M" in April. That is one raise. If the dates are within 120 days and the amounts fit, the two become one round with two sources.

*Where:* `startup.py`, `rounds.py`

### 5. Show

The results are saved as **JSON** files, which are plain text a browser can read. The website is **static**: there is no server program and no database behind it, just files. That makes it free to host and hard to break. When you change a filter, your own browser recounts everything.

*Where:* `site/`

## Three stories worth telling

**The company that ate a thousand others.** Federal award files include an ID number for each company. The matching test turned up odd pairs all involving "Morningbird Media". The cause: about 1,000 firms had typed `000000000` as their ID, and the program believed them. The fix ignores fake IDs and is covered by a test. Without the test set, the site would have quietly lost real companies.

**The dialysis clinics.** Reading the headline list by eye showed dozens of entries like "USRC Garland". One clinic chain files a Form D for each location. They passed every rule and were plainly not startups. New rules now remove chains, clinics and numbered series when a Form D is the only evidence.

**The score that did not work.** The momentum score looked clever. Tested on past years, it did no better than sorting by who raised most recently. The page says so at the top. Publishing a weak result is better than hiding it.

## Words to know

| Word | Meaning |
|---|---|
| Form D | SEC notice of a private share sale. It does not name the investors. |
| Entity resolution | Working out which records describe the same thing |
| DuckDB | A database that is just one file on your computer |
| Backtest | Testing a rule on the past, using only what was known then |
| Held-out list | A list kept aside to test yourself, never used to build |
| Capture–recapture | Estimating a population from how much two samples overlap, first used to count fish |
| CI | Tests that run by themselves on every change |

## 25 interview questions

The answers are a starting point. Put the reasons in your own words before you use them.

1. **What does it do?** It maps Texas startups, their investors and their raises from public sources, and shows the source behind each number.
2. **Why build it?** The good data costs thousands of dollars a year and hides its methods. I wanted a free one that shows its work.
3. **What was the hardest part?** Deciding when two records are the same company. Names repeat, change and get misspelled, and a wrong merge corrupts everything after it.
4. **How do you know the matching works?** 505 labelled pairs, 97.7% precision and 96.6% recall. A second set of 113 harder pairs gave 96.2% and 81.7%. An AI made the labels, which I say on the site.
5. **Precision or recall: which matters more here?** Precision. A missed match shows a company twice. A wrong merge invents a company that does not exist.
6. **What is Form D and what is wrong with it?** A notice of a private share sale. It can be late, missing or sloppy, most filers are funds or property deals, and it never names investors.
7. **How do you avoid counting money twice?** A filing and an announcement within 120 days with compatible amounts become one round. Amendments update a filing and add nothing.
8. **Why not show how much each investor put in?** It is almost never public. Splitting a round evenly would be making numbers up, so I show the size of rounds joined and label it that way.
9. **How complete is it?** Not very. It had 5 of 49 names from an accelerator list and 17 of 38 from a growth ranking, neither used for collection. Very young startups are the main gap.
10. **What is the capture–recapture estimate?** Two routes, filings and news, overlap by a known amount. If they were independent, that implies how many raisers exist. They are not independent, so I call it a ceiling.
11. **Why three confidence labels?** A Texas address in one filing is weaker than the same address in two unrelated sources. Users can filter by it, and weak cases stay out of headline numbers.
12. **Why a static site?** It is free, fast and has nothing to hack or keep running. The cost is that data updates in batches.
13. **How is it fast?** The browser loads one compact file for all views and fetches a profile only when you open it. In the browser test on a local server the first view took under a second.
14. **Why DuckDB?** It handles analytical queries on one machine with no server, and its whole database is one file.
15. **What did you do about privacy?** The map uses a street address only when it reads as a business address. Home, mailbox and care-of addresses are dropped before storage, so those organisations sit at a ZIP or city centre. No personal contact details are published. A test fails the build if an email or phone number appears.
16. **Is the scraping legal and polite?** It obeys robots.txt, goes slowly, identifies itself to the SEC and stores facts and links, not article text. Crunchbase, PitchBook and LinkedIn are blocked in code.
17. **What did AI do, and what did you do?** Claude Code wrote the code, read the news and labelled the test data, following a detailed brief I wrote. The brief set the questions, the definitions to settle, the rules against made-up numbers and the tests it had to pass.
18. **How do you know the AI did not make things up?** Every fact carries a link. A separate AI agent checked random rows against their sources, and batches over 5% wrong were rejected. One batch failed and was checked in full.
19. **Tell me about a bug.** A filler ID joined about 1,000 firms into one. The labelled test exposed it, and there is now a test so it cannot return.
20. **Does the momentum score predict anything?** The top 100 raised again within two years about 37% of the time, against 14% overall. Sorting by the latest raise did as well, so the score adds little.
21. **What is point-in-time testing?** For a test dated end of 2021, the score sees only facts dated before then. Using later facts would make it look better than it is.
22. **What does the data say about outside money?** Among rounds with an investor we can place, 64% of those under $5M had someone from outside Texas, against 97% at $50M or more. That is a pattern. It does not say why.
23. **What bias worries you most?** I read Texas investors' portfolio pages in full and few others, so out-of-state investors are undercounted. The page says this before the chart.
24. **What would you do with more time?** Read more out-of-state portfolios, add accelerator lists for very young startups, and have people check the labels.
25. **Who would use it?** A founder looking for investors in their field, a reporter checking a claim about Texas, or a student who wants to know which firms back what.
