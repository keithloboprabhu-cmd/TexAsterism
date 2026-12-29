"""The second set of questions, each on a small made-up table with a known answer.

Everything here is invented for the test: the startups, the investors, the programs, the dates and the dollar amounts.
"""
from datetime import date, timedelta

import pytest

from test_insights import CUTOFF, a_round, investor, made_up_startups, named_round, offering, stub
from wildcatter import insight_questions as q
from wildcatter import insights as ins
from wildcatter.insights import View


def one(data, family, cid):
    c = next(c for c in family(data) if c.id == cid)
    res = ins.run_engine(data, [c])
    return (res["insights"] or res["rejected"])[0], c.measure(View())


def off(i, on, n=0, **kw):
    """Offering n of startup i: its own round id, so two offerings are two raises."""
    return {**offering(i, on, **kw), "id": f"co{i}:r{n}", "event": f"formd:{i:04d}:{n}"}


def test_every_new_template_has_a_headline_and_every_new_alternative_is_in_the_fixed_list():
    assert set(ins.HEADLINES) == set(ins.TEMPLATES)
    data = stub(companies=made_up_startups(3))
    for c in q.families(data):
        assert c.template in ins.TEMPLATES and set(c.alternatives) <= set(ins.ALTERNATIVES) and c.since == "2.0", c.id


# ---- again -------------------------------------------------------------------------------------------------------------
def test_again_counts_a_second_raise_only_inside_24_months_and_only_for_cohort_first_raises():
    first = date(2023, 1, 10)
    offs = [off(0, first), off(0, first + timedelta(days=400), 1),          # raised again after 400 days: counted
            off(1, first), off(1, first + timedelta(days=20), 1),           # a second filing 20 days later is the same raise
            off(2, first), off(2, date(2025, 1, 11), 1),                    # one day past 24 months
            off(3, first), off(3, date(2025, 1, 10), 1),                    # exactly 24 months: counted
            off(4, date(2025, 3, 1)),                                       # too recent to have 24 months of follow-up
            off(5, date(2019, 9, 30)), off(5, date(2020, 3, 1), 1)]         # first raise one day before the cohort opens
    i, m = one(stub(companies=made_up_startups(6), offerings=offs), q.again_family, "again.texas")
    assert [(r[1], r[2], bool(r[3])) for r in m.a.rows] == [("co0", 400, True), ("co1", None, False), ("co2", None, False), ("co3", 731, True)]
    assert i["finding"].startswith("2 of 4 tracked Texas startups") and "October 1, 2019 to September 30, 2024" in i["finding"] and "(50%)" in i["finding"]
    assert i["headline"] == "2 of 4 Texas startups reported a second Form D raise within 24 months of their first."
    assert i["tests"]["collecting"]["status"] == "pass" and i["label"] == "Single fact"


def test_again_comparison_ships_when_one_sector_really_differs():
    comps = made_up_startups(200)
    offs = []
    for n in range(200):
        comps[f"co{n}"]["sector"] = "health-bio" if n < 100 else "ai-software"
        offs.append(off(n, date(2022, 6, 1)))
        if n < 80 or n >= 180:                                             # 80 of 100 in health, 20 of 100 elsewhere
            offs.append(off(n, date(2023, 6, 1), 1))
    data = stub(companies=comps, offerings=offs)
    c = next(c for c in q.again_family(data) if c.id == "again.share.sector.health-bio")
    res = ins.run_engine(data, [c])
    i = res["insights"][0]
    assert i["numbers"]["x_a"] == 80 and i["numbers"]["x_b"] == 20 and i["tests"]["collecting"]["status"] == "pass"
    assert i["headline"] == "Health & bio: 80% raised again within 24 months of a first Form D raise; 20% elsewhere."      # the longer form does not fit in 90


# ---- gaps --------------------------------------------------------------------------------------------------------------
def test_gaps_start_before_the_horizon_and_the_list_holds_startups_between_the_two_marks():
    comps = made_up_startups(34)
    offs = []
    for n in range(30):                                                     # 30 gaps: 100, 200, ... 3000 days would be too long, so 30 to 900 days
        a = date(2018, 1, 1)
        offs += [off(n, a), off(n, a + timedelta(days=30 * (n + 1)), 1)]
    offs += [off(30, date(2025, 3, 1), amount=5e6),                         # last raise 578 days before the cut-off: between the marks (480 and 840 days)
             off(31, date(2026, 6, 1), amount=5e6),                         # too recent
             off(32, date(2025, 3, 1), amount=5e5),                         # under $1M
             off(33, date(2025, 3, 1), amount=5e6)]                         # between the marks, but news shows a later round
    rounds = [a_round("co33", 1e6, date(2026, 2, 1))]
    i, m = one(stub(companies=comps, offerings=offs, rounds=rounds), q.gaps_family, "gaps.texas")
    assert (m.extra["median_days"], m.extra["p90_days"]) == (480, 840)
    assert [r[1] for r in m.a.rows] == ["co30"] and [r[1] for r in m.extra["lists"]["left_out_later_or_undated_round"]] == ["co33"]
    assert "Among 30 gaps between two Form D equity raises by 30 tracked Texas startups" in i["finding"] and "half closed within 16 months and 9 in 10 within 28 months" in i["finding"]
    assert i["headline"] == "Half of repeat Form D raises came within 16 months, and 9 in 10 within 28 months."


def test_a_gap_that_starts_after_the_horizon_or_runs_past_five_years_is_not_a_gap():
    offs = [off(0, date(2022, 1, 1)), off(0, date(2023, 1, 1), 1),          # starts after September 30, 2021
            off(1, date(2015, 1, 1)), off(1, date(2021, 1, 1), 1)]          # six years
    assert q.gap_rows(stub(companies=made_up_startups(2), offerings=offs), View()) == []


# ---- awardraise --------------------------------------------------------------------------------------------------------
def grant(co, on):
    return {"id": f"g:{co}:{on}", "company": co, "date": on, "amount": 2e5, "source": "sbir", "subtype": "sbir-phase-1", "url": "u"}


def test_award_cohort_counts_a_raise_only_in_the_two_calendar_years_after_and_leaves_out_what_cannot_be_ordered():
    grants = [grant("co0", date(2019, 6, 1)), grant("co1", date(2019, 6, 1)), grant("co2", date(2019, 6, 1)), grant("co3", date(2019, 6, 1)),
              grant("co4", date(2019, 6, 1)), grant("co5", date(2024, 2, 1)), grant("co6", date(2014, 5, 1)), grant("co6", date(2019, 5, 1)),
              grant("co7", date(2019, 6, 1)), grant("co7", None)]
    offs = [off(0, date(2021, 12, 31)),                                     # two calendar years after: counted
            off(1, date(2022, 1, 1)),                                       # three years after
            off(2, date(2019, 12, 1)),                                      # in the award year: order unknown, left out
            off(3, date(2017, 1, 1)), off(3, date(2020, 5, 1), 1)]          # raised before the award year: left out
    data = stub(companies=made_up_startups(8), grants=grants, offerings=offs)
    c = q.award_cohort(data, View())
    assert [(r[1], bool(r[3])) for r in c["cohort"]] == [("co0", True), ("co1", False), ("co4", False)]       # co5 too recent, co6 first award 2014, co7 has an undated award
    assert [r[1] for r in c["same"]] == ["co2"] and [r[1] for r in c["before"]] == ["co3"]
    i, _ = one(data, q.awardraise_family, "awardraise.texas")
    assert i["finding"].startswith("1 of 3 tracked Texas startups whose first public award came in 2015 to 2023") and "Left out: 1 that had raised before the award year and 1 that raised in it" in i["finding"]
    assert i["headline"] == "1 of 3 award winners with no earlier Form D raise reported one in the next two years."


def test_investors_after_an_award_are_named_only_at_three_startups():
    grants = [grant(f"co{n}", date(2019, 6, 1)) for n in range(4)]
    offs = [off(n, date(2020, 6, 1)) for n in range(4)]
    invs = {f"inv{i}": investor(i) for i in range(2)}
    rs = [named_round(f"co{n}", date(2020, 6, 1), ["inv0"] + (["inv1"] if n < 2 else [])) for n in range(3)] + [named_round("co3", date(2023, 6, 1), ["inv1"])]
    data = stub(companies=made_up_startups(4), grants=grants, offerings=offs, investors=invs, rounds=rs)
    i, m = one(data, q.awardraise_family, "awardraise.investors.texas")
    assert m.extra["tied"] == ["inv0"] and m.extra["each"] == 3
    assert i["finding"].startswith("Invented Capital 0 is named in rounds of 3 tracked startups") and "3 rounds of 3 such startups in those years name an investor, out of 4 startups" in i["finding"]
    none, _ = one(stub(companies=made_up_startups(4), grants=grants, offerings=offs, investors=invs, rounds=rs[:2]), q.awardraise_family, "awardraise.investors.texas")
    assert none["stopped_by"] == "nothing_to_report"


# ---- programs ----------------------------------------------------------------------------------------------------------
def place(co, program, year, typ="accelerator"):
    return {"company": co, "program": program, "year": year, "type": typ, "name": program.title()}


def test_program_fact_uses_the_first_cohort_year_and_only_dated_cohorts_through_2023():
    places = [place("co0", "alpha", 2020), place("co0", "beta", 2022), place("co1", "alpha", 2020), place("co2", "alpha", 2024)]
    offs = [off(0, date(2022, 3, 1)),                                       # two years after its first cohort (2020): counted
            off(1, date(2020, 8, 1))]                                       # in the cohort year: not counted
    i, m = one(stub(companies=made_up_startups(3), programs=places, offerings=offs), q.programs_family, "programs.texas")
    assert [(r[1], bool(r[3])) for r in m.a.rows] == [("co0", True), ("co1", False)]
    assert i["finding"].startswith("1 of 2 tracked startups listed in a dated cohort of 2 Texas programs from 2015 to 2023")
    assert i["tests"]["collecting"]["status"] == "disclosed" and "list_survivors" in i["alternatives"] and "selection" in i["alternatives"]


def test_a_program_comparison_is_stopped_by_gate_4_however_large_it_is():
    places = [place(f"co{n}", "alpha", 2020) for n in range(60)] + [place(f"co{n}", "beta", 2020) for n in range(60, 120)]
    places += [place("co0", "beta", 2020), place("co130", "gamma", 2020, "incubator"), place("co131", "beta", 2023)]     # in both; another type; another year
    offs = [off(n, date(2021, 6, 1)) for n in range(50)]                    # 50 of 60 in alpha, none in beta
    data = stub(companies=made_up_startups(132), programs=places, offerings=offs)
    r, m = one(data, q.programs_family, "programs.share.program.alpha")
    assert (m.a.n, m.a.x, m.b.n, m.b.x) == (60, 50, 60, 0)
    assert r["stopped_by"] == "collecting" and "program lists" in r["reason"]


# ---- quietmoney --------------------------------------------------------------------------------------------------------
def quiet_round(co, amount, on=date(2026, 1, 15), **kw):
    return {**a_round(co, amount, on), "formd": True, "announced": False, "formd_amount": amount, **kw}


def test_quiet_money_leaves_out_announced_startups_and_those_that_left_and_needs_600m():
    comps = made_up_startups(6)
    comps["co4"].update(status="acquired")
    rs = [quiet_round("co0", 500e6), quiet_round("co1", 200e6), {**quiet_round("co1", 50e6, date(2025, 5, 1)), "id": "co1:r2"},
          quiet_round("co2", 90e6), {**a_round("co2", 5e6, date(2019, 1, 1)), "announced": True, "id": "co2:old"},      # announced at another time
          quiet_round("co3", 80e6, date(2024, 9, 30)),                                                            # before the window
          quiet_round("co4", 70e6),                                                                               # sold
          quiet_round("co5", 60e6, kind="debt")]
    i, m = one(stub(companies=comps, rounds=rs), q.quietmoney_family, "quietmoney.texas")
    assert [r[1] for r in m.a.rows] == ["co0", "co1", "co1"] and m.extra["total"] == 750e6
    assert i["finding"].startswith("2 tracked Texas startups reported 3 equity raises on SEC Form D in the 24 months to September 30, 2026")
    assert "the largest is Made-Up 0's $500M, and without it the total is $250M" in i["finding"] and "Left out: 1 more unannounced raises" in i["finding"] and "and 1 by startups a source shows" in i["finding"]
    assert i["headline"] == "2 Texas startups reported $750M sold on Form D, with no announcement in any source read."
    small, _ = one(stub(companies=comps, rounds=rs[1:]), q.quietmoney_family, "quietmoney.texas")
    assert small["stopped_by"] == "corrections"                              # $250M is under 1.5 times the $400M budget


# ---- notexas, beside, followon ---------------------------------------------------------------------------------------
def people():
    return {"inv0": investor(0, "Texas", True), "inv1": investor(1, "Bay Area"), "inv2": investor(2, "Unknown"), "inv3": investor(3, "Texas", True), "inv4": investor(4, "Boston")}


def test_no_texas_uses_only_rounds_whose_investors_all_have_a_known_headquarters():
    rs = [named_round("co0", date(2026, 3, 1), ["inv1"]), named_round("co1", date(2026, 3, 1), ["inv0", "inv1"]), named_round("co2", date(2026, 3, 1), ["inv1", "inv2"]),
          named_round("co3", date(2026, 3, 1), ["inv0", "inv2"]), named_round("co4", None, ["inv1"]), named_round("co5", date(2023, 3, 1), ["inv1"])]
    i, m = one(stub(companies=made_up_startups(6), investors=people(), rounds=rs), q.notexas_family, "notexas.texas")
    assert [(r[1], bool(r[3])) for r in m.a.rows] == [("co0", True), ("co1", False)]
    # 1 of 4 is certain and one more is unknown, so the true share is 25% or 50%: too wide to say
    assert i["stopped_by"] == "collecting" and "from 25% to 50%" in str(i)


def test_no_texas_is_said_when_the_rounds_it_cannot_place_barely_matter():
    rs = [named_round(f"co{n}", date(2026, 3, 1), ["inv1"] if n < 20 else ["inv0"]) for n in range(30)] + [named_round("co30", date(2026, 3, 1), ["inv1", "inv2"]),
          named_round("co31", date(2026, 3, 1), ["inv0", "inv2"]), named_round("co32", None, ["inv1"])]
    i, m = one(stub(companies=made_up_startups(33), investors=people(), rounds=rs), q.notexas_family, "notexas.texas")
    assert i["finding"].startswith("20 of 30 tracked Texas rounds") and "Left out: 2 rounds naming an investor with no known headquarters, 1 of which name a Texas-based investor, and 1 with no exact date" in i["finding"]


def test_a_no_texas_comparison_is_stopped_by_gate_4_however_large_it_is():
    comps = made_up_startups(80)
    for n in range(40, 80):
        comps[f"co{n}"]["metro"] = "houston"
    rs = [named_round(f"co{n}", date(2026, 3, 1), ["inv1"] if n < 40 else ["inv0"]) for n in range(80)]         # Austin rounds name no Texas investor; Houston rounds all do
    r, m = one(stub(companies=comps, investors=people(), rounds=rs), q.notexas_family, "notexas.share.metro.austin")
    assert (m.a.n, m.a.x, m.b.n, m.b.x) == (40, 40, 40, 0) and r["stopped_by"] == "collecting"


def lnk(inv, r):
    return {"investor": inv, "company": r["company"], "relation": "round_participant", "round_id": r["id"], "date": r["date"]}


def test_beside_counts_rounds_with_a_first_time_outsider_and_names_a_texas_investor_only_at_three():
    rs = [{**named_round(f"co{n}", date(2026, 2, 1 + n), [f"new{n}"] + (["inv0"] if n < 3 else [])), "id": f"co{n}:r2026"} for n in range(4)]
    rs.append({**named_round("co5", date(2026, 5, 1), ["inv1", "inv3"]), "id": "co5:r2026"})                    # inv1 was here before: not a first deal
    rs.append({**named_round("co6", date(2021, 5, 1), ["inv1"]), "id": "co6:r2021"})
    invs = {**people(), **{f"new{n}": {**investor(10 + n), "id": f"new{n}"} for n in range(4)}}
    links = [lnk(i, r) for r in rs for i in r["investors"]]
    data = stub(companies=made_up_startups(7), investors=invs, rounds=rs, links=links)
    i, m = one(data, q.beside_family, "beside.texas.2026")
    assert m.a.n == 4 and m.a.x == 3 and m.extra["tied"] == ["inv0"]
    assert i["finding"].startswith("4 tracked Texas rounds in 2026 name an investor based outside Texas") and "Invented Capital 0 is in 3 of those rounds" in i["finding"]
    assert i["headline"] == "3 of 4 rounds with a first-time out-of-state investor also name a Texas investor."
    fewer = stub(companies=made_up_startups(7), investors=invs, rounds=rs[1:], links=[l for l in links if l["round_id"] != "co0:r2026"])
    assert "No Texas-based investor is in three or more" in one(fewer, q.beside_family, "beside.texas.2026")[0]["finding"]


def test_a_first_cheque_is_followed_only_by_a_later_round_wholly_inside_24_months():
    def r(co, on, invs, leads=(), n=0, **kw):
        return {**named_round(co, on, invs, leads, **kw), "id": f"{co}:r{n}"}
    rs = [r("co0", date(2022, 1, 10), ["inv0"]), r("co0", date(2023, 6, 1), ["inv1"], ["inv1"], 1),               # followed, with a different lead
          r("co1", date(2022, 1, 10), ["inv0"]), r("co1", date(2024, 1, 11), [], (), 1),                        # one day late
          r("co2", date(2022, 1, 10), ["inv0"]), r("co2", date(2024, 1, 5), [], (), 1, precision="month"),      # a month-only date that may fall after the 24 months
          r("co3", date(2022, 1, 10), ["inv0"]), r("co3", date(2022, 6, 1), [], (), 1, kind="debt"),            # a loan is not a round
          r("co4", date(2025, 1, 10), ["inv0"]),                                                                # too recent to follow
          r("co5", date(2022, 1, 10), ["inv0"]), r("co5", date(2022, 9, 1), ["inv0"], ["inv0"], 1)]             # followed, led by the same investor
    data = stub(companies=made_up_startups(6), investors=people(), rounds=rs)
    i, m = one(data, q.followon_family, "followon.texas")
    assert [(x[1], bool(x[3])) for x in m.a.rows] == [("co0", True), ("co1", False), ("co2", False), ("co3", False), ("co5", True)]
    assert [x[1] for x in m.extra["lists"]["followed_with_a_different_lead"]] == ["co0"]
    assert i["finding"].startswith("5 first cheques by 1 Texas-based investors into 5 tracked startups") and "2 were followed" in i["finding"] and "in 1 of those" in i["finding"]
    assert [f["company"] for f in q.first_cheques(data, View()) if f["investor"] == "inv1"] == ["co0"]


def test_an_investor_is_tested_only_with_twenty_first_cheques_and_gate_4_stops_it():
    rs, comps = [], made_up_startups(60)
    for n in range(60):
        who = "inv0" if n < 30 else "inv3"
        rs.append({**named_round(f"co{n}", date(2022, 1, 10), [who]), "id": f"co{n}:r0"})
        if n < 27:
            rs.append({**named_round(f"co{n}", date(2023, 1, 10), []), "id": f"co{n}:r1"})
    data = stub(companies=comps, investors=people(), rounds=rs)
    ids = [c.id for c in q.followon_family(data)]
    assert ids == ["followon.share.investor.inv0", "followon.share.investor.inv3", "followon.share.texas_vs_elsewhere", "followon.texas"]
    r, m = one(data, q.followon_family, "followon.share.investor.inv0")
    assert (m.a.n, m.a.x, m.b.n, m.b.x) == (30, 27, 30, 0) and r["stopped_by"] == "collecting"


def test_the_new_families_ship_nothing_that_a_count_check_would_refuse():
    data = stub(companies=made_up_startups(3))
    res = ins.run_engine(data, q.families(data))
    assert not res["insights"] and all(r["stopped_by"] == "nothing_to_report" for r in res["rejected"])


def test_every_headline_has_a_form_that_fits_the_longest_names_and_largest_numbers():
    from wildcatter import geo
    from wildcatter.classify import TAXONOMY
    metros = [v["name"] for v in geo.metros().values()]
    worst = dict(scope=max(metros + [n for _, n in TAXONOMY], key=len), a="1,234", b="1,234", dir="down", va="$999.9M", vb="$999.9M", pa="100%", pb="100%", stage="Series A",
                 n="1,234", year=2026, who="A Very Long Made-Up Name " * 8, each="123", t="12", company="A Very Long Made-Up Name " * 8, amount="$999.9M",
                 where=f"in the {max(metros, key=len)} area", x="1,234", med=14, p90=34, total="$999.9M", r="1,234", months=24)
    for tpl in ins.HEADLINES:
        assert len(ins.headline_for(tpl, worst)) <= 90, tpl


def test_a_gap_comparison_counts_each_startup_once_however_many_gaps_it_has():
    comps = made_up_startups(3)
    a = date(2015, 1, 1)
    offs = [off(0, a + timedelta(days=100 * n), n) for n in range(11)]                 # one startup, ten gaps of 100 days
    offs += [off(1, a), off(1, a + timedelta(days=300), 1), off(2, a), off(2, a + timedelta(days=500), 1)]
    rows = q.typical_gaps(q.gap_rows(stub(companies=comps, offerings=offs), View()))
    assert [(r[1], r[2]) for r in rows] == [("co0", 100), ("co1", 300), ("co2", 500)]
