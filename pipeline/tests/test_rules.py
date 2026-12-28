"""One test per definition in SPEC.md, so a change of rule is a visible change of test."""
from datetime import date

import pytest

from wildcatter import geo
from wildcatter.classify import classify
from wildcatter.coverage import chapman
from wildcatter.export import _shard, stage_bucket
from wildcatter.fetch import Fetcher
from wildcatter.momentum import auc, score, signals
from wildcatter.names import normalize_domain, normalize_name
from wildcatter.resolve import ACCEPT, prepare, score_investor_pair, score_pair
from wildcatter.rounds import reconcile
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


def test_form_d_far_larger_than_the_announcement_is_other_money():
    assert len(reconcile("x", [money("formd", date(2021, 3, 1), 3e7), money("round", date(2021, 3, 10), 1e7)])) == 2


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


def test_regions():
    assert geo.region_of("Austin", "TX") == "Texas" and geo.region_of("Menlo Park", "CA") == "Bay Area" and geo.region_of("London", None, "United Kingdom") == "International" and geo.region_of(None, None) == "Unknown"


def test_deny_list():
    assert Fetcher.denied("https://www.crunchbase.com/x") and not Fetcher.denied("https://notcrunchbase.com.example.org/")


def test_momentum_uses_no_future_facts():
    t = date(2022, 12, 31)
    past = signals([(date(2022, 6, 1), 5e6)], [], 2, t)
    assert past == signals([(date(2022, 6, 1), 5e6), (date(2023, 6, 1), 9e8)], [date(2023, 2, 1)], 2, t)
    assert 0 < score(past) < 100 and score(signals([], [], 0, t)) == 0
    assert auc([(1, 0), (2, 1)]) == 1 and auc([(1, 0), (1, 1)]) == .5


def test_overlap_estimate():
    e = chapman(100, 80, 40)
    assert 190 < e["estimate"] < 200 and e["low"] >= 140


def test_filler_duns_numbers_never_join_companies():
    from wildcatter.sources.sbir import valid_duns
    assert valid_duns("184758308") == "184758308"
    assert not any(valid_duns(d) for d in ("000000000", "9", "111111111", None)) and valid_duns("184758308", {"184758308": 9}) is None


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
