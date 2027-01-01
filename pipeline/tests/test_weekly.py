"""What the Monday job relies on: reading single SEC notices, the news queue, and the gate before a release. No network."""
import importlib.util
import json
from datetime import date

import pandas as pd
import pytest

from wildcatter import config, news_queue as N
from wildcatter.sources import formd, formd_recent as R

NOTICE = """<SEC-HEADER>0001:
ACCESSION NUMBER:		0001000000-26-000009
CONFORMED SUBMISSION TYPE:	{form}
FILED AS OF DATE:		20261106
		SEC FILE NUMBER:	021-600001
</SEC-HEADER>
<XML>
<?xml version="1.0"?>
<edgarSubmission><submissionType>{form}</submissionType><testOrLive>{live}</testOrLive>
<primaryIssuer><cik>000{cik}</cik><entityName>Star &amp; Co, Inc.</entityName>
<issuerAddress><street1>1 Hidden Way</street1><city>AUSTIN</city><stateOrCountry>{state}</stateOrCountry><zipCode>78701-1234</zipCode></issuerAddress>
<issuerPhoneNumber>5125550100</issuerPhoneNumber><jurisdictionOfInc>DELAWARE</jurisdictionOfInc>
<issuerPreviousNameList><value>None</value></issuerPreviousNameList><edgarPreviousNameList><previousName>Old Star Inc</previousName></edgarPreviousNameList>
<entityType>Corporation</entityType><yearOfInc><withinFiveYears>true</withinFiveYears><value>2024</value></yearOfInc></primaryIssuer>
<relatedPersonsList><relatedPersonInfo><relatedPersonName><firstName>N/A</firstName><lastName>Star GP</lastName></relatedPersonName></relatedPersonInfo></relatedPersonsList>
<offeringData><industryGroup><industryGroupType>Other Technology</industryGroupType></industryGroup><issuerSize><revenueRange>No Revenues</revenueRange></issuerSize>
<typeOfFiling><dateOfFirstSale><value>2026-10-22</value></dateOfFirstSale></typeOfFiling>
<typesOfSecuritiesOffered><isEquityType>true</isEquityType></typesOfSecuritiesOffered>
<businessCombinationTransaction><isBusinessCombinationTransaction>false</isBusinessCombinationTransaction></businessCombinationTransaction>
<offeringSalesAmounts><totalOfferingAmount>Indefinite</totalOfferingAmount><totalAmountSold>2500000</totalAmountSold></offeringSalesAmounts>
<investors><totalNumberAlreadyInvested>4</totalNumberAlreadyInvested></investors></offeringData></edgarSubmission>
</XML>"""


def notice(**k):
    return NOTICE.format(**{"form": "D", "live": "LIVE", "cik": "7", "state": "TX", **k})


def test_a_notice_becomes_a_row_of_the_quarterly_file_without_street_or_phone():
    r = R.parse(notice())
    assert (r["accession"], r["cik"], r["name"], r["state"], r["zip"], r["quarter"]) == ("0001000000-26-000009", "7", "Star & Co, Inc.", "TX", "78701", "2026q4")
    assert (r["filing_date"], r["sale_date"], r["total_sold"]) == (date(2026, 11, 6), date(2026, 10, 22), 2500000) and pd.isna(r["total_offering"])
    assert r["is_equity"] and not r["is_debt"] and r["previous_names"] == "Old Star Inc" and r["people"] == "Star GP" and r["year_inc_choice"] == "withinFiveYears"
    assert "Hidden" not in str(r) and "5550100" not in str(r)
    assert R.parse(notice(live="TEST")) is None
    assert set(r) | {"retrieved_at"} == set(pd.read_parquet(formd.EXTRACT, columns=None).columns)


def test_which_notices_are_kept():
    keep = lambda known=(), **k: R.wanted(R.parse(notice(**k)), set(known))  # noqa: E731
    assert keep() and keep(["7"], state="CA") and keep(["7"], form="D/A")
    assert not keep(state="CA") and not keep(form="D/A")          # an amendment whose first notice we never saw


def test_the_nightly_index_lists_each_notice_once():
    idx = """Form Type   Company Name       CIK         Date Filed  File Name
D                Star & Co 2020-A, LLC            7     20261106    edgar/data/7/0001000000-26-000009.txt
D                Star Two, Inc.                   8     2026-11-06  edgar/data/8/0001000000-26-000009.txt
D/A              Moon LLC                         9     20261106    edgar/data/9/0001000000-26-000010.txt
DEF 14A          Sun Inc                          5     20261106    edgar/data/5/0001000000-26-000011.txt"""
    assert list(R.listed(idx)) == ["0001000000-26-000009", "0001000000-26-000010"]


class FakeSEC:
    """Two index days with one notice each; `broken` notices do not open."""
    def __init__(self, broken=()):
        self.broken, self.asked = set(broken), []

    def get(self, path):
        self.asked.append(path)
        class A:  # noqa: E306
            text = ""
        a = A()
        if path.endswith("index.json"):
            a.json = lambda: {"directory": {"item": [{"name": f"form.202610{d}.idx"} for d in ("05", "06")]}}
        elif path.endswith(".idx"):
            d = path[-6:-4]
            a.text = f"D        Star            {int(d)}     202610{d}    edgar/data/{int(d)}/0001000000-26-0000{d}.txt"
        else:
            if path in self.broken:
                return None
            d = path[-6:-4]
            a.text = notice(cik=str(int(d))).replace("26-000009", f"26-0000{d}").replace("20261106", f"202610{d}")
        return a


def test_a_stopped_run_goes_on_and_a_notice_that_did_not_open_is_tried_again(tmp_path, monkeypatch):
    cols = list(R.parse(notice())) + ["retrieved_at"]
    pd.DataFrame([{**R.parse(notice()), "filing_date": date(2026, 9, 30), "accession": "old", "retrieved_at": "x"}], columns=cols).to_parquet(tmp_path / "base.parquet")
    monkeypatch.setattr(formd, "EXTRACT", tmp_path / "base.parquet")
    monkeypatch.setattr(R, "EXTRACT", tmp_path / "recent.parquet")
    monkeypatch.setattr(R, "STATE", tmp_path / "recent.json")
    late = "edgar/data/6/0001000000-26-000006.txt"
    assert list(R.refresh("2026-10-07", reader=FakeSEC([late])).accession) == ["0001000000-26-000005"]
    assert json.loads((tmp_path / "recent.json").read_text()) == {"through": "2026-10-06", "missed": {"0001000000-26-000006": late}}
    again = FakeSEC()
    assert len(R.refresh("2026-10-08", reader=again)) == 2 and "edgar/data/5/0001000000-26-000005.txt" not in again.asked
    assert json.loads((tmp_path / "recent.json").read_text())["missed"] == {}


def test_only_deal_headlines_with_a_tie_to_texas_are_queued():
    rss = """<rss><channel>%s</channel></rss>""" % "".join(
        f"<item><title>{t}</title><link>https://x.test/{n}?utm=1</link><pubDate>Wed, 30 Dec 2026 14:05:00 +0000</pubDate><description>{d}</description></item>"
        for n, (t, d) in enumerate([("Star raises $5M", "A Houston company"), ("Moon raises $5M", "A Boston company"), ("Ten things to do in Houston", "")]))
    rows = N.items(rss)
    import re
    names = [("star", re.compile(r"\bStar\b"))]
    assert [(r["url"], r["published"], r["startups"]) for r in N.pick(rows, False, names)] == [("https://x.test/0", "2026-12-30", "star")]
    assert len(N.pick(rows, True, names)) == 2


def test_a_lead_is_offered_once():
    row = lambda u, s="new", d="2026-12-01": {"found_on": d, "published": d, "outlet": "o", "title": "t", "url": u, "startups": "", "status": s}  # noqa: E731
    found = [{k: v for k, v in row(u).items() if k not in ("found_on", "status")} for u in ("https://a/1", "https://a/2", "https://a/3", "https://a/4")]
    held = [row("https://a/1", "passed"), row("https://a/2"), row("https://a/9", "new", "2026-01-01")]
    out = N.merge(held, found, {"https://a/3"}, "2026-12-30")
    assert [(r["url"], r["status"]) for r in out] == [("https://a/1", "passed"), ("https://a/2", "new"), ("https://a/4", "new")]


def test_the_gate_stops_a_jump_and_a_loss():
    spec = importlib.util.spec_from_file_location("gate", config.ROOT / "tools/refresh_gate.py")
    G = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(G)
    old = dict.fromkeys(G.LIMITS, 1000)
    bad = lambda **k: [r[0] for r in G.judge(old, {**old, **k}) if not r[-1]]  # noqa: E731
    assert bad() == [] and bad(startups=1030) == [] and bad(awards=870) == ["awards"] and bad(startups=1100) == ["startups"]


def test_weeks_the_job_missed_are_filled_in():
    from test_issues import MON, rnd, world
    from wildcatter import issues as I
    kept = {}
    I.set_issues(world([rnd("a", "2026-03-03")]), kept)
    later = world([rnd("a", "2026-03-03"), rnd("b", "2026-03-10")], as_of="2026-03-24")
    assert I.set_issues(later, kept) == ["2026-03-16", "2026-03-23"] and [kept[k]["back"] for k in sorted(kept)] == [False, True, False]
    assert sorted(kept)[0] == MON.isoformat()


@pytest.mark.skipif(not formd.RECENT.exists(), reason="no recent notices read")
def test_recent_notices_are_texan_new_and_dated_after_the_quarterly_file():
    a, b = pd.read_parquet(formd.EXTRACT, columns=["accession", "cik", "filing_date"]), pd.read_parquet(formd.RECENT)
    assert not set(b.accession) & set(a.accession) and b.accession.is_unique
    assert pd.to_datetime(b.filing_date).min() > pd.to_datetime(a.filing_date).max()
    home = set(a.cik) | set(b[b.state == "TX"].cik)
    assert set(b.cik) <= home and b.name.notna().all()


def _row(name, how="scraper", day="2026-12-25", **kw):
    return {"company_name": name, "extraction": how, "retrieved_at": day, **kw}


def test_a_page_read_again_keeps_hand_read_rows_and_companies_it_dropped():
    from wildcatter.sources.sites import joined
    before = [_row("A"), _row("B", cohort="Greentown Houston \u2013 current member"), _row("C"), _row("D"), _row("Saronic", "ai_extracted"), _row("a", "ai_extracted")]
    now = [_row(n, day="2027-01-04") for n in ("A", "C", "D", "E")]
    got = joined(now, before)
    assert [r["company_name"] for r in got] == ["A", "C", "D", "E", "B", "Saronic", "a"]
    assert got[4]["retrieved_at"] == "2026-12-25" and got[4]["cohort"].endswith("member, last listed 2026-12-25")
    # the week after, the rows that left the page do not count towards a whole reading
    assert len(joined([_row(n, day="2027-01-11") for n in ("A", "C", "D")], got)) == 7


def test_a_page_that_says_nothing_of_a_place_does_not_erase_it():
    from wildcatter.sources.sites import joined
    got = joined([_row("A", day="2027-01-04", hq_city="", status="exited")], [_row("A", hq_city="Austin", status="active")])
    assert got[0]["hq_city"] == "Austin" and got[0]["status"] == "exited" and got[0]["retrieved_at"] == "2027-01-04"


def test_a_page_read_in_part_is_refused():
    import pytest
    from wildcatter.sources import CutShort
    from wildcatter.sources.sites import joined
    with pytest.raises(CutShort):
        joined([_row("A", day="2027-01-04")], [_row(n) for n in "ABCD"])


def test_the_gate_names_startups_that_dropped_out():
    spec = importlib.util.spec_from_file_location("gate2", config.ROOT / "tools/refresh_gate.py")
    gate = importlib.util.module_from_spec(spec); spec.loader.exec_module(gate)
    core = lambda *rows: {"companies": {"cols": ["id", "name", "label"], "rows": [list(r) for r in rows]}}  # noqa: E731
    old = core(("a", "A", 0), ("b", "B", 1), ("c", "C", 1), ("d", "D", 2))
    assert gate.dropped(old, core(("a", "A", 0), ("b", "B", 2), ("c2", "C", 1)), {"c": "c2"}) == ["B"]


def test_a_tie_between_cities_is_settled_by_evidence_and_not_by_reading_day():
    from collections import Counter
    from datetime import date
    from wildcatter import geo
    from wildcatter.build import _by_support
    ob = lambda city, st, eff, dated=False: {"city": city, "state": st, "eff": eff, "dated": dated}  # noqa: E731
    k = geo.city_key
    a, b = date(2026, 12, 25), date(2027, 1, 4)
    for x, y in ((a, b), (b, a)):               # whichever page was read last
        obs = [ob("Lantana", "TX", x), ob("Dallas", "TX", y), ob("Dallas", None, y)]
        votes = Counter({("TX", k("Lantana")): 1, ("TX", k("Dallas")): 1})
        assert _by_support(votes, obs)[0] == ("TX", k("Dallas"))
    obs = [ob("Dallas", "TX", date(2024, 7, 31), True), ob("Minneapolis", "MN", date(2025, 1, 31), True)]
    assert _by_support(Counter({("TX", k("Dallas")): 1, ("MN", k("Minneapolis")): 1}), obs)[0][0] == "MN"


def test_contact_details_in_public_files_are_not_kept():
    from wildcatter.sources import CONTACT, no_contacts
    assert no_contacts("Call (512) 555-0199 or 512-555-0142, or write to jo@acme.test.") == "Call [removed] or [removed], or write to [removed]."
    for ok in ("DFARS 252.204-7012", "https://www.youtube.com/@acme.vc", "award 404-107-2010", "$2,500,000 in 2024-2026"):
        assert not CONTACT.search(ok)
