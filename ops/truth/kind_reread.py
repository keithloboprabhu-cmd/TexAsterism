#!/usr/bin/env python3
"""What each re-read source page says about the kind of money, joined to how the round is recorded now.

    PYTHONPATH=pipeline python3 ops/truth/kind_reread.py      # rewrites kind_reread.csv and kind_sample.csv

The readings (READ below) were made by hand through tools/fetch_page.py on 2026-12-28 and 2026-12-29. They cover
the largest announced rounds whose curated rows did not say equity, debt or mixed and that no equity Form D backs.
`says` is what the page states, never what the size or the investor's name suggests.
kind_sample.csv is 50 of these rows drawn with random.Random(11) for an independent checker.
"""
import csv
import json
import random
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[2]
B = "https://www.builtinaustin.com/"
READ = [  # company, date as first recorded, amount as first recorded, page read, says, evidence
    ("Base Power", "2025-10-08", 1000e6, B + "articles/austins-base-power-raises-1-billion-series-c-funding-20251008", "equity", "title: 'Austin's Base Power Raises $1B Series C'"),
    ("CesiumAstro", "2026-11-06", 730e6, "https://payloadspace.com/cesiumastro-raises-730m-reaches-valuation-above-4-5b/", "mixed", "'The round included a $100M debt facility ... in addition to $630M in equity financing'; Via Satellite reports $730M Series D plus $100M debt. Row now holds the $630M of equity both support."),
    ("Invicti Security", "2021-10-20", 625e6, B + "2021/10/20/invicti-security-raises-625m-summit-partners-hiring", "not stated", "'raised $625 million in an investment round led by global growth equity investor Summit Partners. The deal means Summit will hold a majority stake': a purchase of control; new money to the company not stated"),
    ("Arrive Logistics", "2021-04-28", 300e6, B + "2021/04/28/arrive-logistics-300m-investment-austin-hiring", "not stated", "'The $300 million investment comes ... through primary and secondary equity': equity, but the share that was new money is not stated (flagged secondary_usd=unknown)"),
    ("Elevate Brands", "2021-07-12", 250e6, B + "2021/11/09/elevate-brands-raises-55m-series-b-amazon-aggregator-austin-office", "mixed", "'the Series B round that raised $250 million in debt and equity funding in July 2021'"),
    ("Fervo Energy", "2025-06-01", 205.6e6, "https://techcrunch.com/2025/06/11/fervo-energy-lands-206m-in-financing-to-build-massive-geothermal-power-plant", "mixed", "'$100 million in project-level preferred equity ... another $60 million to that [loan] facility ... $45.6 million in bridge debt financing'"),
    ("Base Power", "2025-04-01", 200e6, "https://www.citybiz.co/article/680818/base-power-raises-200m-in-series-b/", "equity", "title: 'Base Power Raises $200M in Series B' (the recorded FinSMEs page refuses our fetcher)"),
    ("Otto", "2026-02-01", 200e6, "https://thepaypers.com/fintech/news/yendo-raises-usd-200-million-credit-facility", "debt", "Yendo (recorded under its earlier name Otto): 'a USD 200 million warehouse facility from i80 Group, earmarked for new credit card originations'"),
    ("Everly Health", "2020-12-03", 175e6, B + "2021/01/04/biggest-austin-tech-fundings-2020", "equity", "'the capital from its Series D round'"),
    ("Axiom Space", "2026-06-01", 175e6, "https://axiomspace.com/release/axiom-space-secures-350m-financing-to-accelerate-space-station-spacesuit-development", "mixed", "the $175M is an addition to the February round, of which the company says 'The financing includes both equity and debt components'; split not stated"),
    ("Agora Data", "2023-08-01", 160e6, "https://dallasventuredeals.beehiiv.com/p/dallas-venture-deals-august-2023", "debt", "'secured $160M private term financing'"),
    ("Anaconda", "2025-08-01", 150e6, B + "articles/anaconda-raises-150m-funding-to-scale-platform-20250801", "equity", "'has raised more than $150 million in a Series C funding round led by Insight Partners'"),
    ("The Zebra", "2021-04-12", 150e6, B + "articles/biggest-austin-tech-fundings-2021", "equity", "'The $150 million Series D round raised the company's valuation to more than $1 billion'"),
    ("Restore Hyper Wellness", "2021-12-14", 140e6, B + "2021/12/14/restore-hyper-wellness-raises-140m-cryotherapy-iv-drips", "not stated", "'a $140 million funding round led by growth equity firm General Atlantic': the firm is described, the money is not"),
    ("Hedera Hashgraph", None, 124e6, "https://dallasinnovates.com/startup-funding-who-got-the-money-in-2018/", "not stated", "'Hedera has raised $124 million in funding' (a running total since launch, no instrument named)"),
    ("Island", "2022-02-01", 100e6, "https://builtin.com/articles/dallas-top-funding-rounds-february-2022", "not stated", "'#2. $100 million, February 1 ... plans to use this funding to grow its team'"),
    ("SparkCognition", "2019-10-08", 100e6, B + "articles/biggest-austin-tech-funding-2019", "equity", "'It's now valued at $725M, thanks to the Series C round'"),
    ("BorrowersFirst", "2017-01-17", 100e6, B + "2017/12/29/top-fundings-austin-tech-2017", "not stated", "'secured $100 million in capital from Waterfall Asset Management'"),
    ("Vapor IO", "2020-01-22", 90e6, B + "2021/01/04/biggest-austin-tech-fundings-2020", "equity", "'After the close of its extended Series C'"),
    ("Disco", "2019-01-24", 83e6, B + "2019/01/24/disco-raises-83m", "not stated", "'Georgian Partners, a growth equity firm based in Toronto, led the round': the firm is described, the money is not"),
    ("Everly Health", "2021-01-15", 75e6, B + "articles/austin-top-funding-rounds-january-2021", "not a raise", "'plans to put the funds toward providing its current investors with liquidity': a sale of existing shares. The row's amount was removed; the row now sits as a second source in the December 2020 Series D round, which is why the round shown beside it is $175M of equity"),
    ("Firefly Aerospace", "2022-03-22", 75e6, B + "articles/austin-top-funding-rounds-march-2022", "equity", "'raised $75 million in a Series B round led by AE Industrial'"),
    ("Mythic", "2021-05-12", 70e6, B + "articles/austin-top-funding-rounds-may-2021", "equity", "'With the cash from its Series C funding round'"),
    ("Atmospheretv", "2023-02-07", 65e6, "https://www.axios.com/pro/media-deals/2023/02/07/atmosphere-65-million-funding-series-d", "not readable", "the page answers our fetcher with HTTP 403; its address says 'atmosphere-65-million-funding-series-d', which is the stage recorded"),
    ("Ojo Labs", "2020-06-24", 62.5e6, B + "2021/01/04/biggest-austin-tech-fundings-2020", "equity", "'With its Series D funding led by Wafra'"),
    ("Hypergiant", "2023-07-24", 61e6, B + "articles/austin-tech-news-072423", "not a raise", "'The U.S. Airforce awarded Hypergiant a three-year contract with a potential value of $61 million': a customer contract"),
    ("Disco", "2020-10-15", 60e6, B + "2020/10/15/disco-raises-60m-hiring", "not stated", "'it raised $60 million, bringing the valuation of the company to $785 million ... Georgian Partners led the financing'"),
    ("Billd", "2019-01-28", 60e6, B + "articles/biggest-austin-tech-funding-2019", "equity", "'The Series A round, led by LL Funds'"),
    ("Volusion", "2015-01-01", 55e6, B + "articles/2015-annual-report", "not stated", "'raised $55 million in January 2015'"),
    ("Enseo", "2021-06-22", 55e6, "https://builtin.com/dallas-fort-worth/largest-dallas-startup-funding-rounds-2021", "debt", "'secured a $55 million investment for Prospect Capital Corporation ... the investment comes in the form of a floating rate' instrument"),
    ("Quali", "2021-01-19", 54e6, B + "articles/austin-top-funding-rounds-january-2021", "not stated", "'Greenfield Partners and JVP co-led the company's $54 million raise'"),
    ("Wander", "2025-05-01", 50e6, "https://www.finsmes.com/2025/05/wander-raises-50m-in-series-b-funding.html", "not readable", "robots.txt refuses our fetcher; the address says 'wander-raises-50m-in-series-b-funding', which is the stage recorded"),
    ("Everly Health", "2019-04-16", 50e6, B + "articles/biggest-austin-tech-funding-2019", "equity", "'The Series A round lets EverlyWell continue to expand its scope'"),
    ("Restream", "2020-08-27", 50e6, B + "articles/austin-top-funding-rounds-august-2020", "equity", "'Sapphire Ventures and Insight Partners led the Series A' (Built In's 2020 year list calls the same round a Series B)"),
    ("UpEquity", "2021-10-20", 50e6, "https://builtinaustin.com/2021/11/01/austin-top-funding-rounds-october-2021", "equity", "'The company landed $50 million in Series A funding'"),
    ("ActivTrak", "2020-11-17", 50e6, B + "2021/01/04/biggest-austin-tech-fundings-2020", "equity", "'Its Series B round was led by Sapphire Ventures'"),
    ("Outdoorsy", "2019-01-16", 50e6, B + "articles/biggest-austin-tech-funding-2019", "equity", "'Greenspring Associates led the Series C round'"),
    ("Turnkey Vacation Rentals", "2019-07-23", 48e6, B + "2019/07/23/turnkey-raises-48m-funding", "not stated", "'This is our largest funding round ever' ... 'Altos Ventures, led the round'"),
    ("Aceable", "2018-12-04", 47e6, B + "2019/01/03/december-2018-funding-roundup", "equity", "'said the Series B will be used to enter new markets'"),
    ("The Wildcard Alliance", "2022-06-14", 46e6, "https://builtin.com/articles/dfw-top-funding-rounds-june-2022", "not stated", "'The new subsidiary raised $46 million to launch a new Web3 gaming franchise'"),
    ("Ojo Labs", "2019-03-19", 45e6, "https://builtinaustin.com/2019/04/01/austin-tech-funding-roundup-march-2019", "equity", "'OJO Labs' Series C'"),
    ("Gradalis", None, 43.9e6, "https://dallasinnovates.com/startup-funding-who-got-the-money-in-2018/", "not stated", "'has raised $43.9 million as it develops treatments'"),
    ("Literati", "2021-01-27", 40e6, B + "articles/austin-top-funding-rounds-january-2021", "equity", "'The startup's $40 million Series B led by Felicis'"),
    ("The Zebra", "2017-09-19", 40e6, B + "2017/12/29/top-fundings-austin-tech-2017", "equity", "'raised a $40 million Series B and announced a new CEO in September'"),
    ("Eagle Eye Networks", "2020-10-26", 40e6, B + "2020/11/02/austin-top-funding-rounds-october-2020", "equity", "'The Series E round brings total investment in Eagle Eye to $95 million'"),
    ("Dosh Holdings", "2019-01-22", 40e6, "https://builtinaustin.com/2019/02/01/austin-tech-funding-january-2019", "not stated", "'January's funding comes less than a year after the company raised a $44 million Series A. The company will use the latest round to continue to grow its team'"),
    ("M-Files", None, 36e6, "https://www.dmagazine.com/frontburner/2016/04/software-companies-boost-dfws-venture-capital-investments/", "equity", "an article on the PwC MoneyTree count of venture capital investments: 'landed $36 million, ranking as the second largest raise in the state'"),
    ("Orchard", "2020-01-07", 36e6, B + "articles/austin-top-funding-rounds-january", "not stated", "'It plans to use the funding to double its team'"),
    ("Olea Edge Analytics", "2021-10-06", 35e6, "https://builtinaustin.com/2021/11/01/austin-top-funding-rounds-october-2021", "equity", "'Olea Edge's Series C round was led by Insight Partners'"),
    ("Shipwell", "2019-10-24", 35e6, "https://builtinaustin.com/2019/11/01/austin-top-fundings-october", "equity", "'With its fresh $35 million in Series B funding'"),
    ("ICON Technology", "2020-08-19", 35e6, B + "articles/austin-top-funding-rounds-august-2020", "equity", "'#2, $35 million, August 19 ... Moderne Ventures led the Series A'"),
    ("Cosential", "2018-07-11", 34e6, B + "2018/08/02/austin-funding-roundup-july-2018", "not stated", "'Cosential, $34M, July 11. Investor: JMI Equity ... the nearly 20-year-old company's first significant round of funding'"),
    ("SpareFoot", "2015-03-01", 33e6, B + "articles/2015-annual-report", "not stated", "'its $33 million funding in March led by Monkfish Equity, Insight Venture Partners and Revolution LLC'"),
    ("A Cloud Guru", "2019-04-29", 33e6, "https://builtinaustin.com/2019/05/01/austin-tech-funding-april-2019", "not stated", "'The company's most recent funding, a $33 million round announced on April 29'"),
    ("SparkCognition", "2017-06-26", 32.5e6, B + "2017/12/29/top-fundings-austin-tech-2017", "equity", "'led the company's $32.5 million Series B last summer'"),
    ("Ospri", "2025-08-01", 30e6, "https://dallasventuredeals.beehiiv.com/p/dallas-venture-deals-august-2025", "not stated", "'raised $30M from Catalio Capital Management'"),
    ("SpyCloud", "2020-08-18", 30e6, B + "articles/austin-top-funding-rounds-august-2020", "equity", "'#3. $30 million, August 18 ... Centana Growth Partners led the Series C round'"),
    ("Zilliant", "2017-04-05", 30e6, B + "2017/12/29/top-fundings-austin-tech-2017", "not stated", "'Goldman Sach's made its first investment in Austin-based Zilliant to the tune of $30 million'"),
    ("Bold", "2021-01-19", 27e6, B + "articles/austin-top-funding-rounds-january-2021", "equity", "'#4. $27 million, January 19 ... The Series B round was led by OMERS Ventures ... To date, Bold's equity funding totals $44 million'"),
    ("Phunware", "2018-02-07", 26.7e6, B + "articles/february-funding-roundup", "not stated", "'Phunware, $26.7M, Feb. 7. Investors: 117 undisclosed investors ... the third tranche of investments': the page names no instrument; the round is equity now because an equity Form D reports the same offering"),
    ("Overhaul", "2021-06-08", 35e6, B + "articles/austin-top-funding-rounds-june-2021", "equity", "'After its latest investment, a Series B led by Macquarie Capital'"),
]
COLS = ["company", "date_first_recorded", "amount_first_recorded", "page_read", "page_says", "evidence",
        "recorded_now_kind", "recorded_now_amount", "recorded_now_date", "counted_as_equity_now"]


def main():
    con = duckdb.connect(str(ROOT / "data/wildcatter.duckdb"), read_only=True)
    rounds = con.execute("""SELECT c.name, r.date, r.amount, r.amount_kind, r.sources FROM analytics.round r
                            JOIN analytics.company c USING (company_id) WHERE c.tracked AND r.has_announcement""").fetchall()
    out = []
    for name, day, amt, page, says, why in READ:
        def near(r):
            reported = [s.get("amount") for s in json.loads(r[4]) if s.get("type") == "round"] + [r[2]]
            dates = [str(s.get("date")) for s in json.loads(r[4])] + [str(r[1])]
            return (day in dates or day is None) and (any(a and abs(a - amt) < 1 for a in reported) or says in ("not a raise", "mixed"))
        hit = [r for r in rounds if r[0] == name and near(r)]
        assert len(hit) == 1, (name, day, amt, len(hit))
        r = hit[0]
        out.append([name, day or "", int(amt), page, says, why, r[3], int(r[2]) if r[2] else "", str(r[1]) if r[1] else "", "yes" if r[3] == "equity" and r[2] else "no"])
    with (ROOT / "ops/truth/kind_reread.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(COLS); w.writerows(out)
    pick = random.Random(11).sample(out, min(50, len(out)))
    with (ROOT / "ops/truth/kind_sample.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(COLS); w.writerows(pick)
    tot = sum(r[2] for r in out)
    by = {}
    for r in out:
        by[r[4]] = by.get(r[4], 0) + r[2]
    print(len(out), "rows re-read,", f"${tot / 1e6:,.1f}M;", {k: round(v / 1e6, 1) for k, v in sorted(by.items())}, "| sample", len(pick))


if __name__ == "__main__":
    main()
