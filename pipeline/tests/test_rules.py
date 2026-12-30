"""One test per definition in SPEC.md, so a change of rule is a visible change of test."""
from datetime import date

import re
import pytest

from wildcatter import geo
from wildcatter.build import profile_totals
from wildcatter.classify import classify
from wildcatter.coverage import chapman
from wildcatter.export import _shard, stage_bucket
from wildcatter.fetch import Fetcher
from wildcatter.names import normalize_domain, normalize_name
from wildcatter.resolve import ACCEPT, prepare, score_investor_pair, score_pair
from wildcatter.rounds import event_ref, load_decisions, priced_stage, reconcile, round_date
from wildcatter.sources.adv import match_key
from wildcatter.sources.curated import investor_names
from wildcatter.sources.formd import amount_kind, collapse_offerings
from wildcatter.startup import evaluate, program_signal


def ev(**kw):
    base = dict(name="Acme Robotics", families=["news"], tx_families=["news"], tx_historical=True, has_any_location=True, implied_tx=False,
                founded_year=2018, first_seen_year=2019, first_signal_year=2019, signal_types=["announced_round"])
    return evaluate(**{**base, **kw})


# ---- what counts as a tracked startup -------------------------------------------------------------
def test_all_four_rules_pass():
    v = ev()
    assert v["tracked"] and v["label"] == "LIKELY"


def test_two_independent_families_verify():
    assert ev(families=["news", "sec"], tx_families=["news", "sec"])["label"] == "VERIFIED"


@pytest.mark.parametrize("kw", [
    dict(tx_families=[], tx_historical=False), dict(founded_year=1995), dict(founded_year=2001, first_signal_year=2020),
    dict(signal_types=[]), dict(name="Reid D, Sherri"), dict(name="University of Somewhere"), dict(name="Hill Country Foundation"),
    dict(families=["sec"], tx_families=["sec"], formd_groups=["Pooled Investment Fund"], signal_types=["formd_equity"]),
    dict(families=["sec"], tx_families=["sec"], name="Elm Street Apartments LP", signal_types=["formd_equity"]),
    dict(families=["sec"], tx_families=["sec"], formd_groups=["Oil and Gas"], signal_types=["formd_equity"]),
])
def test_exclusions(kw):
    assert not ev(**kw)["tracked"]


@pytest.mark.parametrize("kw", [dict(formd_groups=["Other"]), dict(formd_groups=["Other Technology"], founded_year=None, formd_age_over_five=True),
                                dict(formd_groups=["Other Technology"], formd_revenue=["Over $100,000,000"])])
def test_thin_form_d_evidence_stays_unconfirmed(kw):
    v = ev(families=["sec"], tx_families=["sec"], signal_types=["formd_equity"], **kw)
    assert v["tracked"] and v["label"] == "UNCONFIRMED"


def test_implied_texas_is_unconfirmed():
    assert ev(families=["program_page"], tx_families=[], tx_historical=False, has_any_location=False, implied_tx=True, signal_types=["program"])["label"] == "UNCONFIRMED"


def test_research_contractor_is_not_a_startup():
    v = ev(families=["federal_awards"], tx_families=["federal_awards"], signal_types=["sbir"], n_sbir=40, sbir_span=14)
    assert not v["tracked"] and v["category"] == "research_contractor"


# ---- money ------------------------------------------------------------------------------------------
def money(t, d, amt, kind="equity", stage=None, n=0):
    return dict(type=t, event_id=f"{t}{d}{n}", event_date=d, amount=amt, amount_kind=kind, subtype=stage, source=t, source_url="u", retrieved_at=None, confidence=.9)


def test_form_d_and_announcement_count_once():
    r = reconcile("x", [money("formd", date(2021, 3, 1), 9e6), money("round", date(2021, 4, 10), 1e7, stage="series-a")])
    assert len(r) == 1 and r[0]["amount"] == 1e7 and r[0]["n_sources"] == 2 and r[0]["stage"] == "series-a"


def offering(first, amt, *later, offered=None, n=0):
    """A Form D offering: first sale, then (filing date, running total) for the notice and each amendment."""
    hist = [[str(d), a] for d, a in later] or [[str(first), amt]]
    return {**money("formd", first, hist[-1][1], n=n), "event_id": f"formd:acc-{first}-{n}",
            "detail": {"filed": hist[0][0], "history": hist, "total_offering": offered}}


def amounts(rounds):
    return sorted(r["amount"] for r in rounds)


def test_news_inside_an_offerings_selling_period_is_part_of_it():
    # The news reports an early state; the filing's later total is the round. (Was: "far larger is other money".)
    r = reconcile("x", [offering(date(2021, 3, 1), 3e7), money("round", date(2021, 3, 10), 1e7, stage="series-b")])
    assert len(r) == 1 and r[0]["amount"] == 3e7 and r[0]["amount_basis"] == "form_d_total_sold" and r[0]["stage"] == "series-b"
    # the first sale was months ago but an amendment was filed the day before the news
    f = offering(date(2019, 8, 29), None, (date(2019, 9, 16), 6e6), (date(2020, 1, 31), 16.34e6), offered=16.5e6)
    r = reconcile("x", [f, money("round", date(2020, 2, 1), 16.3e6)])
    assert len(r) == 1 and r[0]["amount"] == 16.3e6 and r[0]["amount_basis"] == "announced"


def test_a_far_larger_form_d_outside_its_selling_period_is_other_money():
    assert amounts(reconcile("x", [offering(date(2021, 3, 1), 3e7), money("round", date(2021, 7, 1), 1e7)])) == [1e7, 3e7]
    # news seven months before the first sale is an earlier raise, even for the same amount
    assert len(reconcile("x", [offering(date(2015, 9, 17), 7.75e5, offered=1.5e6), money("round", date(2015, 2, 6), 7.5e5)])) == 2
    # nine months after the last filing a similar amount is a new round
    assert len(reconcile("x", [offering(date(2018, 4, 20), 45e6, (date(2018, 5, 3), 45e6)), money("round", date(2019, 1, 22), 40e6)])) == 2


def test_news_soon_after_the_last_filing_is_the_same_round_when_amounts_agree():
    f = offering(date(2020, 4, 7), None, (date(2020, 4, 23), 5e6), (date(2020, 12, 4), 11.8e6), offered=15e6)
    r = reconcile("x", [f, money("round", date(2021, 2, 3), 12.5e6, stage="series-a")])          # 61 days after, within 1.25x
    assert len(r) == 1 and r[0]["amount"] == 12.5e6
    # just after the period, but more than the filing ever offered: other money
    f = offering(date(2018, 5, 22), None, (date(2018, 6, 5), 5e5), (date(2019, 10, 24), 5.15e6), offered=7.62e6)
    assert amounts(reconcile("x", [f, money("round", date(2019, 11, 1), 1e7)])) == [5.15e6, 1e7]


def test_every_announcement_inside_one_offering_is_one_round():
    f = offering(date(2015, 12, 18), None, (date(2015, 12, 29), 19.34e6), (date(2018, 2, 7), 46.09e6))
    r = reconcile("x", [f, money("round", date(2015, 12, 30), 19.3e6), money("round", date(2018, 2, 7), 26.7e6)])      # two tranches
    assert len(r) == 1 and r[0]["amount"] == 46.09e6 and r[0]["n_sources"] == 3 and r[0]["date"] == date(2015, 12, 30)
    f = offering(date(2015, 5, 28), None, (date(2015, 6, 16), 4.5e6), (date(2015, 8, 18), 1e7), offered=1e7)
    r = reconcile("x", [f, money("round", date(2015, 6, 1), 4.5e6), money("round", date(2015, 8, 1), 1e7)])            # running totals
    assert len(r) == 1 and r[0]["amount"] == 1e7 and r[0]["amount_basis"] == "announced"


def test_news_inside_two_offerings_goes_to_the_nearer_one():
    long_one = offering(date(2017, 6, 1), None, (date(2017, 6, 16), 23.5e6), (date(2020, 1, 23), 34e6), n=1)
    short_one = offering(date(2018, 5, 29), None, (date(2018, 6, 13), 11.4e6), (date(2018, 10, 30), 29e6), n=2)
    r = reconcile("x", [long_one, short_one, money("round", date(2018, 6, 14), 11.4e6)])
    assert amounts(r) == [29e6, 34e6] and [x["n_sources"] for x in sorted(r, key=lambda x: x["amount"])] == [2, 1]


def test_news_of_the_whole_amount_offered_completes_an_earlier_filing():
    f = offering(date(2020, 1, 23), 25.96e6, (date(2020, 2, 6), 25.96e6), offered=35e6)
    r = reconcile("x", [f, money("round", date(2020, 8, 19), 35e6, stage="series-a")])           # 195 days after the filing
    assert len(r) == 1 and r[0]["amount"] == 35e6
    assert len(reconcile("x", [f, money("round", date(2020, 8, 19), 30e6)])) == 2                # not the offered amount: undecided, stays apart


def test_stage_wording_does_not_split_one_round():
    two = [money("round", date(2015, 9, 1), 16e6, stage="series-b-1", n=1), money("round", date(2015, 9, 3), 16e6, stage="series-b1", n=2)]
    assert len(reconcile("x", two)) == 1
    same_money = [money("round", date(2020, 6, 9), 13e6, stage="series-a", n=1), money("round", date(2020, 6, 10), 13e6, stage="growth", n=2)]
    assert len(reconcile("x", same_money)) == 1
    other_money = [money("round", date(2020, 6, 9), 13e6, stage="series-a", n=1), money("round", date(2020, 7, 10), 14e6, stage="series-b", n=2)]
    assert len(reconcile("x", other_money)) == 2


def test_a_mixed_announcement_does_not_hide_equity_a_filing_reports():
    f = offering(date(2019, 6, 13), None, (date(2019, 6, 20), 2.5e5), (date(2021, 3, 30), 3.245e6))
    r = reconcile("x", [f, money("round", date(2019, 11, 1), 9.45e5, "mixed")])
    assert len(r) == 1 and r[0]["amount"] == 3.245e6 and r[0]["amount_kind"] == "equity"
    # an equity Form D says how much of an equity-and-debt announcement was equity
    r = reconcile("x", [offering(date(2024, 12, 13), 135e6), money("round", date(2024, 12, 20), 255e6, "mixed")])
    assert len(r) == 1 and r[0]["amount"] == 135e6 and r[0]["amount_kind"] == "equity" and r[0]["amount_basis"] == "form_d_total_sold"
    # with no equity filing, the announced total stays out of equity (a filing for a merger is not reconciled at all)
    other = {**offering(date(2023, 6, 2), 26e6), "amount_kind": "undisclosed"}
    r = reconcile("x", [other, money("round", date(2023, 6, 20), 5e7, "mixed")])
    assert sorted((x["amount"], x["amount_kind"]) for x in r) == [(26e6, "undisclosed"), (5e7, "mixed")]


def decide(a, b, verdict):
    return {"company": "x", "a": a, "b": b, "verdict": verdict, "reason": "test"}


def test_curated_decisions_join_and_separate_rounds():
    may, sep = money("round", date(2025, 5, 1), 5e7, stage="seed", n=1), money("round", date(2025, 9, 1), 5.13e7, stage="seed", n=2)
    assert event_ref(may) == "news:2025-05-01:50000000" and event_ref({**may, "event_date": None, "amount": None}) == "news:nd:"
    assert amounts(reconcile("x", [may, sep])) == [5e7, 5.13e7]
    r = reconcile("x", [may, sep], [decide(event_ref(may), event_ref(sep), "part_of")])          # the seed round was expanded: one round, the later total
    assert len(r) == 1 and r[0]["amount"] == 5.13e7 and r[0]["date"] == date(2025, 5, 1) and r[0]["n_sources"] == 2
    # one investor's cheque inside a filed round: the filing's total is the round
    f, cheque = offering(date(2023, 6, 2), 2.2e6, (date(2023, 6, 16), 2.2e6), offered=3.75e6), money("round", date(2023, 10, 5), 1.8e6)
    assert reconcile("x", [f, cheque])[0]["amount"] == 1.8e6
    assert reconcile("x", [f, cheque], [decide(event_ref(cheque), event_ref(f), "part_of")])[0]["amount"] == 2.2e6
    # a filing matched by hand to news that came too late for the rules
    f, late = offering(date(2025, 7, 11), 4.54e6, (date(2025, 7, 24), 4.54e6), offered=5.93e6), money("round", date(2026, 1, 29), 5e6, stage="seed")
    assert len(reconcile("x", [f, late])) == 2 and len(reconcile("x", [f, late], [decide(event_ref(f), event_ref(late), "same")])) == 1
    # two raises the rules would join, kept apart because the source calls the second "another" round
    f = offering(date(2022, 5, 24), 4.38e6, (date(2022, 7, 29), 4.38e6), offered=2e7)
    a, b = money("round", date(2022, 5, 1), 7.5e6, n=1), money("round", date(2022, 7, 1), 4.4e6, n=2)
    assert amounts(reconcile("x", [f, a, b])) == [7.5e6]
    apart = [decide(event_ref(a), event_ref(b), "different"), decide(event_ref(f), event_ref(a), "different")]
    assert amounts(reconcile("x", [f, a, b], apart)) == [4.4e6, 7.5e6]
    # two filings of one offering count once
    f1, f2 = offering(date(2026, 7, 14), 27.9e6, n=1), offering(date(2026, 7, 16), 27.9e6, n=2)
    assert len(reconcile("x", [f1, f2])) == 2 and amounts(reconcile("x", [f1, f2], [decide(event_ref(f1), event_ref(f2), "same")])) == [27.9e6]
    # a filing that ticks no security type, matched by hand: a source of the round, and its amount is not used
    loose, news = {**offering(date(2022, 7, 29), 33.7e6), "amount_kind": "undisclosed"}, money("round", date(2022, 12, 7), 40.85e6, stage="series-a-2")
    assert amounts(reconcile("x", [loose, news])) == [33.7e6, 40.85e6]
    r = reconcile("x", [loose, news], [decide(event_ref(loose), event_ref(news), "same")])
    assert amounts(r) == [40.85e6] and r[0]["amount_kind"] == "equity" and r[0]["n_sources"] == 2


def test_a_filing_with_no_security_type_joins_the_news_of_the_same_raise():
    untyped = {**offering(date(2019, 9, 24), 3.2e6, (date(2019, 10, 8), 3.2e6)), "amount_kind": "undisclosed"}
    r = reconcile("x", [untyped, money("round", date(2019, 9, 25), 3e6, stage="seed")])
    assert len(r) == 1 and r[0]["amount"] == 3e6 and r[0]["amount_kind"] == "equity" and r[0]["has_formd"] and r[0]["n_sources"] == 2
    r = reconcile("x", [untyped])                                                   # alone it is still not equity
    assert len(r) == 1 and r[0]["amount_kind"] == "undisclosed"
    r = reconcile("x", [untyped, money("round", date(2019, 9, 25), 2e7)])           # a different size: not the same raise
    assert len(r) == 2


def test_a_round_is_equity_only_on_evidence():
    kind = lambda *evs: [(r["amount_kind"], r["amount"]) for r in reconcile("x", list(evs))]  # noqa: E731
    ann = lambda **kw: money("round", date(2021, 4, 28), 3e8, **{"kind": "undisclosed", **kw})  # noqa: E731
    assert kind(ann()) == [("undisclosed", 3e8)]                                    # an amount alone says nothing; the amount is kept
    assert kind(ann(kind="equity")) == [("equity", 3e8)]                            # the source says equity or venture
    assert kind(ann(stage="series-c")) == [("equity", 3e8)]                         # a priced stage
    assert kind(ann(stage="Seed")) == [("equity", 3e8)]
    assert kind(ann(), offering(date(2021, 4, 20), 2.9e8)) == [("equity", 3e8)]     # an equity Form D matched to it
    assert kind(ann(n=1), {**ann(n=2), "amount_kind": "equity", "event_date": date(2021, 5, 3)}) == [("equity", 3e8)]   # one of two reports says equity
    for vague in ("growth", "strategic", "bridge", "venture debt", "private placement", "follow-on"):
        assert kind(ann(stage=vague)) == [("undisclosed", 3e8)], vague             # not a priced stage
    untyped = {**offering(date(2021, 4, 20), 2.9e8), "amount_kind": "undisclosed"}
    assert kind(ann(), untyped) == [("undisclosed", 3e8)]                           # a filing with no security type is no evidence
    assert kind(ann(kind="mixed")) == [("mixed", 3e8)]
    assert [priced_stage(x) for x in ("pre-seed", "seed plus", "Series B extension", "series-c-1", "pre-series-a", "series a1", None, "seedling fund debt", "angel", "growth")] == [True, True, True, True, True, True, False, False, False, False]


def test_one_notice_filed_twice_counts_once():
    a = offering(date(2024, 10, 9), 3999998, (date(2024, 10, 22), 3999998), offered=3999998, n=1)
    b = offering(date(2024, 10, 9), 3999998, (date(2024, 10, 22), 3999998), offered=3999998, n=2)
    for f in (a, b):
        f["detail"]["n_investors"] = 5
    r = reconcile("x", [a, b])
    assert len(r) == 1 and r[0]["amount"] == 3999998 and r[0]["n_sources"] == 2
    b["detail"]["n_investors"] = 9                                                  # more investors: a later close, not a copy
    assert len(reconcile("x", [a, b])) == 2
    later = offering(date(2025, 1, 15), 3999998, (date(2025, 1, 22), 3999998), offered=3999998, n=3)
    later["detail"]["n_investors"] = 5
    assert len(reconcile("x", [a, later])) == 2                                     # same size, another day: another raise


def test_a_decision_that_finds_no_record_is_reported():
    missed = []
    reconcile("x", [money("round", date(2025, 5, 1), 5e7)], [decide("news:2025-05-01:50000000", "news:2025-09-01:1", "same")], missed)
    assert missed and missed[0]["missing"] == "news:2025-09-01:1"


def test_the_decisions_file_is_well_formed():
    rows = [d for ds in load_decisions().values() for d in ds]
    assert all(d["verdict"] in ("same", "part_of", "different") and d["reason"] and d["a"] != d["b"] for d in rows)
    assert all(d["source_url"].startswith("http") or d["source_url"] == "" for d in rows)
    assert all(x.startswith(("news:", "formd:")) for d in rows for x in (d["a"], d["b"]))


def test_rounds_months_apart_stay_apart():
    assert len(reconcile("x", [money("round", date(2020, 1, 1), 5e6), money("round", date(2021, 1, 1), 5e6)])) == 2


def test_two_reports_of_one_round_merge():
    r = reconcile("x", [money("round", date(2022, 5, 1), 2e7, n=1), money("round", date(2022, 5, 20), 2.05e7, n=2)])
    assert len(r) == 1


def test_debt_never_joins_equity():
    r = reconcile("x", [money("round", date(2022, 5, 1), 2e7, "debt"), money("formd", date(2022, 5, 2), 2e7)])
    assert sorted(x["amount_kind"] for x in r) == ["debt", "equity"]


def filing(**kw):
    return {**dict(accession="a", file_num="021-1", filing_date=date(2022, 1, 10), sale_date=date(2022, 1, 2), total_sold=1e6, is_pooled=False, industry_group="Other Technology",
                   is_merger=False, is_tic=False, is_mineral=False, is_equity=True, is_option=False, is_debt=False), **kw}


def test_amendments_update_one_offering():
    o = collapse_offerings([filing(), filing(accession="b", filing_date=date(2022, 6, 1), total_sold=4e6), filing(accession="c", file_num="021-2")])
    assert len(o) == 2 and o[0]["amount"] == 4e6 and o[0]["date"] == date(2022, 1, 2) and len(o[0]["history"]) == 2


def test_form_d_money_types():
    assert amount_kind(filing()) == "equity" and amount_kind(filing(is_pooled=True)) == "fund"
    assert amount_kind(filing(is_equity=False, is_debt=True)) == "debt" and amount_kind(filing(is_merger=True)) == "undisclosed"


# ---- matching ---------------------------------------------------------------------------------------------
def recs(*rows):
    import pandas as pd
    base = dict(source="s", family="news", aliases=None, website=None, domain=None, city=None, state=None, zip=None, country=None, duns=None, uei=None, cik=None,
                founded_year=None, people=None, first_date=None, last_date=None, kind="company")
    return prepare(pd.DataFrame([{**base, "mention_id": f"m{i}", "name": r["name"], "name_norm": normalize_name(r["name"]), **r} for i, r in enumerate(rows)]))


def test_same_name_and_city_merges_but_two_states_do_not():
    a, b, c = recs(dict(name="Apptronik, Inc.", city="Austin", state="TX"), dict(name="Apptronik", city="Austin", state="TX"), dict(name="Summit", city="Boston", state="MA"))
    assert score_pair(a, b)[0] >= ACCEPT
    d = recs(dict(name="Summit", city="Austin", state="TX"))[0]
    assert score_pair(c, d)[0] < ACCEPT


def test_different_domains_block_a_generic_name():
    a, b = recs(dict(name="Beacon", domain="beacon.com", state="TX"), dict(name="Beacon", domain="beaconhealth.io", state="TX"))
    assert score_pair(a, b)[0] < ACCEPT


def test_investor_spellings():
    r = recs(dict(name="LiveOak Venture Partners"), dict(name="LiveOak Ventures"), dict(name="Highland Capital Partners"), dict(name="Highland Capital Management"))
    for x in r:
        x["sqcore"], x["core"] = {"liveoak": ("liveoak", "liveoak")}.get(x["norm"].split()[0], ("highland", "highland"))
    assert score_investor_pair(r[0], r[1])[0] >= ACCEPT and score_investor_pair(r[2], r[3])[0] < ACCEPT


def test_names_and_domains():
    assert normalize_name("The Acme Co., Inc.") == normalize_name("ACME")
    assert normalize_domain("https://www.acme.co/about") == "acme.co" and normalize_domain("linkedin.com/company/x") is None
    assert match_key("Silverton Partners Management LLC") == match_key("Silverton Partners")


def test_agencies_are_not_investors():
    assert investor_names("NASA|S3 Ventures|National Science Foundation|existing investors") == ["S3 Ventures"]


# ---- classifier ---------------------------------------------------------------------------------------------
@pytest.mark.parametrize("text,tag", [
    ("Machine learning platform for enterprise software teams", "ai-software"), ("Silicon carbide power semiconductor wafers", "semiconductors"),
    ("Hypersonic missile defense for the military", "defense"), ("Small satellites and launch vehicles in low earth orbit", "space"),
    ("Enhanced geothermal and energy storage", "energy-climate"), ("Clinical-stage oncology therapeutics", "health-bio"), ("Payments and lending for small business", "fintech"),
    ("Tutoring and curriculum for K-12 students", "edtech"), ("Industrial robots for welding and machining", "robotics-manufacturing"), ("Autonomous trucks and freight logistics", "mobility"),
    ("Better-for-you snacks and beverages", "consumer-cpg"), ("Property management for real estate landlords", "proptech"), ("Irrigation for farmers and crops", "agtech"),
    ("Ransomware threat detection and zero-trust encryption", "cybersecurity")])
def test_each_industry(text, tag):
    assert tag in classify(text)


def test_pentagon_money_alone_is_not_defense():
    assert "defense" not in classify("A coaching app for sleep", agencies={"Department of Defense": 5})


def test_name_is_a_clue_and_nothing_is_not_classified():
    assert classify(name="Lonestar Therapeutics")[0] == "health-bio" and classify("") == ["other"]


# ---- the rest ---------------------------------------------------------------------------------------------------
def test_stage_wording():
    assert [stage_bucket(x) for x in ("seed plus", "Series B extension", "series-d", "pre-seed", None, "bridge", "pre-series-a")] == ["seed", "series-b", "series-d-plus", "pre-seed", "unstated", "other", "seed"]
    # a combined total of two rounds belongs to neither stage; an extension or a numbered close still belongs to its stage
    assert [stage_bucket(x) for x in ("pre-seed and seed", "Seed + Series A", "series-b first close", "series-c-1", "seed and angel")] == ["other", "other", "series-b", "series-c", "seed"]


def test_regions():
    assert geo.region_of("Austin", "TX") == "Texas" and geo.region_of("Menlo Park", "CA") == "Bay Area" and geo.region_of("London", None, "United Kingdom") == "International" and geo.region_of(None, None) == "Unknown"


def test_deny_list():
    assert Fetcher.denied("https://www.crunchbase.com/x") and not Fetcher.denied("https://notcrunchbase.com.example.org/")


def test_overlap_estimate():
    e = chapman(100, 80, 40)
    assert 190 < e["estimate"] < 200 and e["low"] >= 140


def test_filler_duns_numbers_never_join_companies():
    from wildcatter.sources.sbir import valid_duns
    assert valid_duns("184758308") == "184758308"
    assert not any(valid_duns(d) for d in ("000000000", "9", "111111111", None)) and valid_duns("184758308", {"184758308": 9}) is None


def test_a_reviewed_pair_joins_and_a_kept_apart_pair_wins():
    from wildcatter.resolve import cluster
    r = recs(dict(name="Carbon Removal Co.", city="Houston", state="TX"), dict(name="Vaulted Deep", city="Houston", state="TX"))
    pair = frozenset((r[0]["id"], r[1]["id"]))
    row = {pair: {"a": r[0]["id"], "b": r[1]["id"], "name": "Vaulted Deep", "reason": "same rounds", "source_url": ""}}
    assert len(set(cluster(r)[0])) == 2
    roots, ev = cluster(r, same=row)
    assert len(set(roots)) == 1 and ev[-1]["rule"] == "joined_by_review"
    assert len(set(cluster(r, apart={pair}, same=row)[0])) == 2


def test_numbered_sister_entities_do_not_merge():
    a, b = recs(dict(name="Wildlife Partners EBP 8 LLC", city="Boerne", state="TX"), dict(name="Wildlife Partners EBP 9 LLC", city="Boerne", state="TX"))
    assert score_pair(a, b)[0] < ACCEPT


def test_descriptions_drop_collector_notes():
    from wildcatter.build import tidy_description as t
    assert t("Robots for welding. [stage: Seed]") == "Robots for welding."
    assert t("[stage: Seed]") is None and t("Syndicate; Veteran-Led") is None and t("Listed under Exited Deals") is None
    assert t("Engineering the future [YC status: Acquired]") == "Engineering the future"
    assert t("SBIR Phase I:Low Cost Antenna Array", "federal_awards") == "Award title: Low Cost Antenna Array"
    assert t("STTR PHASE I MICROGRAVITY SYNTHESIS OF PEROVSKITE", "federal_awards") == "Award title: Microgravity synthesis of perovskite"


def test_holding_companies_in_tech_groups_are_not_vehicles():
    from wildcatter.startup import reads_as_vehicle as v
    assert not v("Socialsuite Holdings, Inc.", ["Other Technology"]) and v("Socialsuite Holdings, Inc.", ["Other"]) and v("Acme Biotech Fund II, LP", ["Biotechnology"])


@pytest.mark.parametrize("name", ["USRC Garland", "Greenville Surgery Center", "North Texas Renal Management IV", "B&Z Homes"])
def test_clinics_and_local_businesses_need_more_than_a_form_d(name):
    kw = dict(name=name, families=["sec"], tx_families=["sec"], formd_groups=["Other Health Care"], signal_types=["formd_equity"])
    assert not ev(**kw)["tracked"] and ev(**{**kw, "name": "Nuvectra Health"})["tracked"]
    assert not ev(**{**kw, "name": "Oprex Baytown", "sister_entities": 6})["tracked"]


def test_standby_equity_lines_are_not_counted_as_raised():
    big = dict(total_sold=3e8, total_offering=3e8, n_investors=2)
    assert collapse_offerings([filing(**big)])[0]["amount"] is None
    assert collapse_offerings([filing(**{**big, "n_investors": 40})])[0]["amount"] == 3e8
    assert collapse_offerings([filing(total_sold=1.45e8, total_offering=1.45e8, n_investors=1)])[0]["amount"] is None      # the written rule asks for no round figure


def test_added_records_without_a_location_are_held_to_a_stricter_match():
    import pandas as pd

    from wildcatter import resolve

    def rec(name, source, state=None, added=False, remote=False, domain=None):
        r = resolve.prepare(pd.DataFrame([{"mention_id": name + source, "source": source, "family": "investor_page", "name": name,
                                           "name_norm": resolve.normalize_name(name), "aliases": None, "state": state, "city": None,
                                           "zip": None, "domain": domain, "kind": "company"}]))[0]
        r["added"], r["remote"] = added, remote
        return r

    def merged(a, b):
        return resolve.score_pair(a, b)[0] >= resolve.ACCEPT
    listing = lambda name, **kw: rec(name, "portfolio:x", added=True, **kw)          # noqa: E731
    assert not merged(listing("Dispatch", remote=True), rec("Dispatch", "sbir", "TX"))
    assert not merged(listing("Cadence Pharmaceuticals"), rec("Cadence Health", "formd", "TX"))
    assert not merged(listing("Geltor", domain="geltor.com"), rec("ECM Technologies", "program:y", "TX", domain="geltor.com"))
    assert merged(listing("Elligo Health Research", remote=True), rec("Elligo Health Research, Inc.", "formd", "TX"))


def test_student_contest_is_not_evidence_of_a_startup():
    assert program_signal("student_competition") is None
    assert program_signal("competition") == "program"
    assert program_signal("university_spinout_list") == "university_spinout"
    base = dict(name="Campus Drone Idea", families=["program_page"], tx_families=["program_page"], tx_historical=False, has_any_location=True,
                implied_tx=False, founded_year=None, first_seen_year=2024, first_signal_year=None)
    assert evaluate(**base, signal_types=[])["tracked"] is False
    assert evaluate(**base, signal_types=["program"])["tracked"] is True


# ---- rule 7: money paid to existing holders is not raised by the company ----------------------------
def test_a_secondary_sale_is_never_in_the_amount_raised():
    """Made-up rows. The note `secondary_usd=` is how a curated row says part of a deal bought existing holders' shares."""
    from wildcatter.rounds import secondary_of

    D = date(2026, 5, 1)

    def told(amt, note, kind="undisclosed", stage=None):
        return {**money("round", D, amt, kind=kind, stage=stage), "detail": {"notes": note}}

    # the source states the split: the row holds the primary amount, the secondary is recorded and never added
    r = reconcile("c", [told(775e6, "secondary_usd=225000000; $1 billion in two forms", kind="equity")])
    assert len(r) == 1 and r[0]["amount"] == 775e6 and r[0]["amount_kind"] == "equity" and r[0]["amount_basis"] == "announced_primary"
    assert r[0]["sources"][0]["secondary"] == 225000000
    # the source says only that the amount includes a secondary part: amount kept, flagged, not counted as equity
    r = reconcile("c", [told(300e6, "secondary_usd=unknown; primary and secondary equity", kind="equity")])
    assert r[0]["amount"] == 300e6 and r[0]["amount_kind"] == "undisclosed" and r[0]["amount_basis"] == "announced_includes_secondary"
    r = reconcile("c", [told(300e6, "secondary_usd=unknown", stage="series-c")])      # a priced stage does not make the unknown part new money
    assert r[0]["amount"] == 300e6 and r[0]["amount_kind"] == "undisclosed"
    # an equity Form D reports what the company itself sold, so its total stands whatever the news included
    r = reconcile("c", [told(300e6, "secondary_usd=unknown"), offering(date(2026, 4, 20), 120e6)])
    assert len(r) == 1 and r[0]["amount"] == 120e6 and r[0]["amount_kind"] == "equity" and r[0]["amount_basis"] == "form_d_total_sold"
    r = reconcile("c", [told(None, "secondary_usd=75000000"), offering(date(2026, 4, 20), 120e6)])   # a deal that was all secondary adds nothing
    assert len(r) == 1 and r[0]["amount"] == 120e6 and r[0]["amount_kind"] == "equity" and r[0]["amount_basis"] == "form_d_total_sold"
    # no note, no flag; and the note is read whether the detail arrives as text or as a dict
    assert reconcile("c", [money("round", D, 5e6)])[0]["amount_basis"] == "announced"
    assert secondary_of({"detail": '{"notes": "secondary_usd=unknown"}'}) == "unknown" and secondary_of({"detail": None}) is None
    assert secondary_of({"detail": {"notes": "separate secondary sale"}}) is None


def test_curated_rows_that_mention_a_secondary_sale_say_how_much():
    """Every curated round whose notes mention a secondary sale or a tender carries the secondary_usd note."""
    import csv
    from wildcatter import config
    for f in sorted((config.CURATED / "rounds").glob("*.csv")):
        for row in csv.DictReader(f.open(newline="", encoding="utf-8")):
            if re.search(r"secondar|tender offer|buyout of existing", row["notes"], re.I):
                assert re.search(r"\bsecondary_usd=(\d+|unknown)\b", row["notes"]), (f.name, row["company_name"], row["notes"][:80])


def test_two_records_a_person_found_to_be_different_companies_stay_apart():
    """Made-up records. A filing's former name matches another company's name; a reviewed pair is never joined."""
    import pandas as pd
    from wildcatter.resolve import cluster
    cols = dict(source="s", family="sec", kind="company", name_norm=None, website=None, domain=None, city="Dallas", state="TX", zip=None,
                aliases=None, description=None, founded_year=None)
    df = pd.DataFrame([{**cols, "mention_id": "formd:1", "name": "Newname Inc.", "aliases": ["Oldname Inc."]},
                       {**cols, "mention_id": "portfolio:x:oldname", "name": "Oldname", "family": "investor_page", "city": "Dallas"}])
    recs = prepare(df)
    roots, _ = cluster(recs)
    if roots[0] == roots[1]:                                   # the rule joins them on the former name
        roots, ev = cluster(recs, apart={frozenset(("formd:1", "portfolio:x:oldname"))})
        assert roots[0] != roots[1] and ev and ev[0]["rule"].endswith("+kept_apart_by_review") and not ev[0]["accepted"]
    else:
        pytest.fail("the made-up pair no longer merges, so this test checks nothing: rebuild it")


# ---- rule 8: an undated report of a dated round ------------------------------------------------------------
def test_the_exact_day_beats_a_month_and_a_month_beats_a_year():
    said = lambda d, note="": {"event_date": d, "detail": {"notes": note}}  # noqa: E731
    year, month = said(date(2021, 1, 1), "year only: 2021"), said(date(2021, 6, 1), "month only")
    day_, late, sale = said(date(2021, 6, 15)), said(date(2021, 8, 2)), {"event_date": date(2021, 5, 28), "detail": {}}
    assert round_date([year, day_], []) == date(2021, 6, 15) and round_date([day_, year, month], []) == date(2021, 6, 15)
    assert round_date([year, month], []) == date(2021, 6, 1)
    assert round_date([year], [sale]) == date(2021, 5, 28)                       # the filing gives the day of first sale
    assert round_date([said(None, "year only: 2021")], [sale]) == date(2021, 5, 28)
    assert round_date([month, late], []) == date(2021, 6, 1)                     # a later article does not move a round out of its month
    assert round_date([month], [sale]) == date(2021, 6, 1)                       # announced in June, first sold in May: the announcement stays
    assert round_date([year], []) == date(2021, 1, 1) and round_date([said(None)], []) is None


def test_a_round_with_no_date_is_in_no_total_and_its_sum_is_shown_apart():
    r = lambda day, amt, kind="equity", ann=True: {"date": day, "amount": amt, "amount_kind": kind, "has_announcement": ann}  # noqa: E731
    d = date(2020, 1, 1)
    got = profile_totals([r(d, 5e6), r(None, 975e3), r(None, None), r(d, 2e6, "undisclosed"), r(None, 3e6, "undisclosed"),
                          r(d, 9e6, "undisclosed", False), r(d, 7e6, "listed_sale"), r(None, 7e6, "debt")])
    assert got == {"equity_total": 5e6, "unstated_total": 2e6, "undated_equity": 975e3, "undated_unstated": 3e6}


def test_an_undated_report_of_the_same_amount_is_the_dated_round():
    """Made-up rows. A year list repeats a round that a filing or a dated article already records."""
    def undated(amt, note, kind="undisclosed", n=0):
        return {**money("round", None, amt, kind=kind, n=n), "event_id": f"news:nd:{amt}:{n}", "detail": {"notes": note}}

    filing = offering(date(2018, 3, 16), 43_936_167)
    r = reconcile("c", [filing, undated(43.9e6, "year only: 2018; source does not say equity or debt")])
    assert len(r) == 1 and r[0]["amount"] == 43.9e6 and r[0]["amount_kind"] == "equity" and r[0]["date"] == date(2018, 3, 16) and r[0]["n_sources"] == 2
    r = reconcile("c", [money("round", date(2022, 7, 27), 8.1e6), undated(8.1e6, "year only: 2022", kind="equity")])
    assert len(r) == 1 and r[0]["amount"] == 8.1e6 and r[0]["date"] == date(2022, 7, 27)
    r = reconcile("c", [money("round", date(2020, 1, 29), 3.2e6), undated(3.2e6, "late 2019; year only: 2019", kind="equity")])
    assert len(r) == 1                                              # announced in January for a round closed late the year before
    # an early close reported with no date is inside the offering it started
    r = reconcile("c", [offering(date(2016, 7, 6), 38e6, (date(2016, 7, 20), 2.75e6), (date(2016, 12, 1), 38e6)), undated(2.75e6, "third quarter 2016")])
    assert len(r) == 1 and r[0]["amount"] == 38e6
    # not the same: another year, another amount, or a person said so
    assert len(reconcile("c", [offering(date(2026, 1, 17), 1e6), undated(1e6, "roundup dated 2022-05-06; Year 2022", kind="equity")])) == 2
    assert len(reconcile("c", [filing, undated(40e6, "year only: 2018", kind="equity")])) == 2
    u = undated(43.9e6, "year only: 2018", kind="equity")
    apart = [{"a": event_ref(filing), "b": event_ref(u), "verdict": "different"}]
    assert len(reconcile("c", [filing, u], decisions=apart)) == 2
    # with no year in the notes the amount alone joins them; two undated reports of one amount stay two rounds
    assert len(reconcile("c", [filing, undated(43.9e6, "", kind="equity")])) == 1
    assert len(reconcile("c", [undated(5e6, "", kind="equity"), undated(5e6, "", kind="equity", n=1)])) == 2


def test_rows_that_are_not_rounds_are_never_loaded():
    """A customer contract or a total to date stays in the file as a visible correction and makes no record."""
    import csv
    from wildcatter import config
    from wildcatter.sources.curated import NOT_A_ROUND
    assert NOT_A_ROUND == {"contract", "withdrawn"}
    for f in sorted((config.CURATED / "rounds").glob("*.csv")):
        for row in csv.DictReader(f.open(newline="", encoding="utf-8")):
            if row["amount_kind"] in NOT_A_ROUND:
                assert len(row["notes"]) >= 40, (f.name, row["company_name"], "a withdrawn row says why")


def test_an_amendment_belongs_to_the_offering_whose_first_sale_it_states():
    """Made-up filings. A company amends its 2016 notice to report raises that began in 2018 and 2019."""
    from wildcatter.sources.formd import collapse_offerings
    row = dict(form="D", total_offering=None, n_investors=5)
    f = lambda acc, num, filed, sale, sold: {**row, "accession": acc, "file_num": num, "filing_date": filed, "sale_date": sale, "total_sold": sold}  # noqa: E731
    old = [f("a", "1", date(2016, 3, 8), date(2016, 3, 1), 1e6), f("b", "1", date(2017, 5, 19), date(2016, 3, 1), 14e6)]
    out = collapse_offerings([*old, f("c", "1", date(2018, 7, 26), date(2018, 6, 15), 4e6), f("d", "2", date(2019, 5, 24), date(2019, 5, 20), 36e6),
                              f("e", "1", date(2019, 10, 31), date(2019, 5, 20), 38e6)])
    assert sorted((o["first"]["accession"], o["amount"]) for o in out) == [("a", 14e6), ("c", 4e6), ("d", 38e6)]
    # a higher total with a new date and no other offering to belong to may include the old money: one offering, counted once
    assert [o["amount"] for o in collapse_offerings([*old, f("c", "1", date(2018, 7, 26), date(2018, 6, 15), 20e6)])] == [20e6]
    # a small change of the stated date is a correction, not another raise
    assert [o["amount"] for o in collapse_offerings([*old, f("c", "1", date(2018, 7, 26), date(2016, 4, 1), 3e6)])] == [3e6]


def test_a_raise_filed_from_outside_texas_before_any_texas_record_is_not_texas_money():
    from wildcatter.kinds import raised_elsewhere
    def one(day=date(2013, 5, 20), kind="equity", reason=None):
        return {"event_ids": ["formd:a"], "amount_kind": kind, "kind_reason": reason, "date": day, "sources": [{"date": day, "source_url": "https://www.sec.gov/x"}]}
    away, home, moved = {"formd:a": [("SAN DIEGO", "CA")]}, {"formd:a": [("DALLAS", "TX")]}, {"formd:a": [("SAN DIEGO", "CA"), ("DALLAS", "TX")]}
    assert raised_elsewhere([one()], away, [date(2023, 8, 9)])[0]["amount_kind"] == "outside_texas"
    assert "San Diego, CA" in raised_elsewhere([one()], away, [date(2023, 8, 9)])[0]["kind_reason"]
    assert raised_elsewhere([one()], away, [])[0]["amount_kind"] == "outside_texas"
    # in Texas before, or within a season of the raise: it stays; so does a filing that gave Texas in any version, a label set by hand, and a round with no filing
    for places, days in ((away, [date(2012, 1, 1)]), (away, [date(2013, 7, 1)]), (home, []), (moved, []), ({}, [])):
        assert raised_elsewhere([one()], places, days)[0]["amount_kind"] == "equity"
    assert raised_elsewhere([one(kind="debt", reason="read")], away, [])[0]["amount_kind"] == "debt"
