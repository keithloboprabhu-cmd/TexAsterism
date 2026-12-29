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
    assert i["headline"] == "2 of 4 Texas startups reported a second Form D raise 1 to 24 months after their first."
    assert "A filing within 30 days of the first is read as the same raise" in i["finding"]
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
    assert i["headline"] == "Health & bio: 80% raised again on Form D within 24 months; 20% in other sectors."      # the longer forms do not fit in 90
    assert "against 20% in other sectors" in i["finding"] and i["sides"]["b"]["label"] == "other sectors"      # the other side of a sector is sectors, not a place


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
    assert i["headline"] == "Of repeat Form D raises by Texas startups within 5 years, 9 in 10 came within 28 months."
    assert "Gaps of more than five years are not measured, and two filings less than 30 days apart are read as one raise" in i["finding"] and "in a single Form D filing" in i["finding"]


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
def place(co, program, year, typ="accelerator", state="TX"):
    return {"company": co, "program": program, "year": year, "type": typ, "name": program.title(), "state": state}


def test_program_fact_uses_the_first_cohort_year_and_only_dated_cohorts_through_2023():
    places = [place("co0", "alpha", 2020), place("co0", "beta", 2022), place("co1", "alpha", 2020), place("co2", "alpha", 2024),
              place("co3", "valley", 2020, state="CA"), place("co4", "valley", 2020, state="CA"),       # a program recorded in another state
              place("co5", "nowhere", 2020, state=""), place("co0", "nobody", 2019, state=None)]         # two with no recorded base
    offs = [off(0, date(2022, 3, 1)),                                       # two years after its first Texas cohort (2020): counted
            off(1, date(2020, 8, 1)),                                       # in the cohort year: not counted
            off(3, date(2021, 3, 1))]                                       # raised, but its program is not recorded as based in Texas
    i, m = one(stub(companies=made_up_startups(6), programs=places, offerings=offs), q.programs_family, "programs.texas")
    assert [(r[1], bool(r[3])) for r in m.a.rows] == [("co0", True), ("co1", False)]
    assert i["finding"].startswith("1 of 2 tracked startups listed in a dated cohort of 2 Texas-based programs from 2015 to 2023")
    assert "Left out: 1 programs recorded as based in another state and 2 with no recorded base." in i["finding"]
    assert i["headline"] == "1 of 2 startups in Texas-based programs raised on Form D in the next 2 calendar years."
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


def test_quiet_money_counts_startups_and_raises_and_gives_no_dollar_figure():
    comps = made_up_startups(6)
    comps["co4"].update(status="acquired")
    rs = [quiet_round("co0", 500e6), quiet_round("co1", 200e6), {**quiet_round("co1", 50e6, date(2025, 5, 1)), "id": "co1:r2"},
          quiet_round("co2", 90e6), {**a_round("co2", 5e6, date(2019, 1, 1)), "announced": True, "id": "co2:old"},      # announced at another time
          quiet_round("co3", 80e6, date(2024, 9, 30)),                                                            # before the window
          quiet_round("co4", 70e6),                                                                               # sold
          quiet_round("co5", 60e6, kind="debt")]
    links = [{"investor": "inv0", "company": "co1", "relation": "portfolio", "round_id": None, "date": None},      # an investor's own page lists co1
             {"investor": "inv0", "company": "co0", "relation": "cohort", "round_id": None, "date": None}]         # a program is not a portfolio page
    i, m = one(stub(companies=comps, rounds=rs, investors=people(), links=links), q.quietmoney_family, "quietmoney.texas")
    assert [r[1] for r in m.a.rows] == ["co0", "co1", "co1"]
    assert i["finding"].startswith("2 tracked Texas startups reported 3 equity raises on SEC Form D in the 24 months to September 30, 2026 that we found no funding announcement for")
    assert "1 of the startups are on an investor's portfolio page" in i["finding"] and "Left out: 1 more unannounced raises" in i["finding"] and "and 1 by startups a source shows" in i["finding"]
    assert i["headline"] == "In 24 months, 2 Texas startups filed Form D raises that we found no announcement for."
    assert "$" not in i["finding"] + i["headline"] and i["names"] == []      # no dollar figure and no named raise: the total halved when more was read
    small, _ = one(stub(companies=comps, rounds=rs[1:]), q.quietmoney_family, "quietmoney.texas")
    assert small["id"] == "quietmoney.texas" and "stopped_by" not in small       # a count needs no dollar floor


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


def test_a_startup_is_followed_once_from_its_earliest_round_naming_a_texas_investor_and_only_inside_24_months():
    def r(co, on, invs, leads=(), n=0, **kw):
        return {**named_round(co, on, invs, leads, **kw), "id": f"{co}:r{n}"}
    rs = [r("co0", date(2022, 1, 10), ["inv0"]), r("co0", date(2023, 6, 1), ["inv1"], ["inv1"], 1),               # followed, with a different lead
          r("co1", date(2022, 1, 10), ["inv0"]), r("co1", date(2024, 1, 11), [], (), 1),                        # one day late
          r("co2", date(2022, 1, 10), ["inv0"]), r("co2", date(2024, 1, 5), [], (), 1, precision="month"),      # a month-only date that may fall after the 24 months
          r("co3", date(2022, 1, 10), ["inv0"]), r("co3", date(2022, 6, 1), [], (), 1, kind="debt"),            # a loan is not a round
          r("co4", date(2025, 1, 10), ["inv0"]),                                                                # too recent to follow
          r("co5", date(2022, 1, 10), ["inv0"]), r("co5", date(2022, 9, 1), ["inv0"], ["inv0"], 1),             # followed, led by the same investor
          r("co6", date(2021, 1, 10), ["inv0"]), r("co6", date(2024, 1, 10), ["inv3"], (), 1), r("co6", date(2024, 6, 1), [], (), 2),   # counted once, from the earliest: not followed
          r("co7", date(2022, 1, 10), ["inv2"]), r("co7", date(2022, 6, 1), [], (), 1),                         # only an investor of unknown headquarters
          r("co8", date(2022, 1, 10), ["inv1"]), r("co8", date(2022, 6, 1), [], (), 1)]                         # only an investor based elsewhere: not in the question
    data = stub(companies=made_up_startups(9), investors=people(), rounds=rs)
    i, m = one(data, q.followon_family, "followon.texas")
    assert [(x[1], bool(x[3])) for x in m.a.rows] == [("co0", True), ("co1", False), ("co2", False), ("co3", False), ("co5", True), ("co6", False)]
    assert [x[1] for x in m.extra["lists"]["not_counted_only_an_investor_of_unknown_headquarters"]] == ["co7"]
    assert i["finding"].startswith("6 tracked startups have a round that names a Texas-based investor") and "2 of them had another tracked round within 24 months of the earliest such round (33%)" in i["finding"]
    assert "Not counted: 1 startups with a round naming an investor of unknown headquarters" in i["finding"]
    assert i["headline"] == "After a first round naming a Texas investor, 2 of 6 startups had another in 24 months."
    assert [f["company"] for f in q.first_cheques(data, View()) if f["investor"] == "inv1"] == ["co0", "co8"]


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
                 where=f"in the {max(metros, key=len)} area", x="1,234", med=14, p90=34, total="$999.9M", r="1,234", months=24, with_lead="1,234", zero="1,234")
    for tpl in ins.HEADLINES:
        for rest, else_ in (("the rest of Texas", "elsewhere"), ("other sectors", "in other sectors")):
            assert len(ins.headline_for(tpl, {**worst, "rest": rest, "else_": else_})) <= 90, tpl
    return
    for tpl in ins.HEADLINES:
        assert len(ins.headline_for(tpl, worst)) <= 90, tpl


def test_a_gap_comparison_counts_each_startup_once_however_many_gaps_it_has():
    comps = made_up_startups(3)
    a = date(2015, 1, 1)
    offs = [off(0, a + timedelta(days=100 * n), n) for n in range(11)]                 # one startup, ten gaps of 100 days
    offs += [off(1, a), off(1, a + timedelta(days=300), 1), off(2, a), off(2, a + timedelta(days=500), 1)]
    rows = q.typical_gaps(q.gap_rows(stub(companies=comps, offerings=offs), View()))
    assert [(r[1], r[2]) for r in rows] == [("co0", 100), ("co1", 300), ("co2", 500)]


# ---- after the independent recount (DECISIONS.md 121 to 129) ---------------------------------------------------------------
def test_beside_is_withheld_while_investors_of_unknown_headquarters_could_move_the_share_by_more_than_ten_points():
    def deal(n, others):
        return {**named_round(f"co{n}", date(2026, 2, 1), [f"new{n}", *others]), "id": f"co{n}:r2026"}
    invs = {**people(), **{f"new{n}": {**investor(10 + n), "id": f"new{n}"} for n in range(10)}}
    rs = [deal(n, ["inv0"] if n < 4 else ["inv2"] if n < 6 else []) for n in range(10)]            # 4 with a Texas investor, 2 beside one nobody can place
    data = stub(companies=made_up_startups(10), investors=invs, rounds=rs, links=[lnk(i, r) for r in rs for i in r["investors"]])
    r, m = one(data, q.beside_family, "beside.texas.2026")
    assert (m.a.n, m.a.x) == (10, 4) and [x[1] for x in m.extra["lists"]["no_texas_investor_but_one_of_unknown_headquarters"]] == ["co4", "co5"]
    assert r["stopped_by"] == "collecting" and "from 40% to 60%" in r["reason"]
    rs[5] = deal(5, [])                                                                             # one unplaced round of ten: 40% to 50%, and it is said
    data = stub(companies=made_up_startups(10), investors=invs, rounds=rs, links=[lnk(i, r) for r in rs for i in r["investors"]])
    assert one(data, q.beside_family, "beside.texas.2026")[0]["headline"] == "4 of 10 rounds with a first-time out-of-state investor also name a Texas investor."


def test_a_rounds_date_is_as_exact_as_the_source_that_gives_it():
    day_ = date(2022, 8, 23)
    assert ins.round_precision(day_, [(None, "summer 2022; year only: 2022"), (day_, "")]) == "day"       # the undated source says nothing about this date
    assert ins.round_precision(day_, [(day_, "year only: 2022")]) == "year"
    assert ins.round_precision(date(2022, 2, 1), [(date(2022, 2, 1), "month only (newsletter month)"), (date(2022, 2, 8), "")]) == "month"
    assert ins.round_precision(day_, [(day_, "month only"), (day_, "")]) == "day"                          # a Form D on the same day settles it
    assert ins.round_precision(None, [(None, "year only: 2018")]) == "year" and ins.round_precision(day_, []) == "day"


def test_awards_comparison_leaves_startups_with_only_rounds_of_unknown_kind_out_of_both_sides():
    comps = made_up_startups(60, grants=2e6)
    for n in range(30):
        comps[f"co{n}"]["sector"] = "health-bio"
    rs = [a_round(f"co{n}", 1e6, date(2024, 1, 1)) for n in range(10)]                                  # ten health startups with equity
    rs += [a_round("co29", None, date(2024, 1, 1), kind="undisclosed"), a_round("co59", 1e6, date(2024, 1, 1), kind="mixed")]
    data = stub(companies=comps, rounds=rs)
    c = next(c for c in ins.awards_family(data) if c.id == "awards.no_equity.sector.health-bio")
    m = c.measure(View())
    assert (m.a.n, m.a.x, m.b.n, m.b.x) == (29, 19, 29, 29) and m.a.label == "Health & bio" and m.b.label == "other sectors"
    assert [r[1] for r in m.extra["lists"]["left_out_only_rounds_of_mixed_or_unstated_kind"]] == ["co29", "co59"]
    fd = c.measure(View(formd_only=True))                                                              # on Form D alone a startup has a raise or has none
    assert (fd.a.n, fd.b.n) == (30, 30)
    tpl, v = ins.values(c, m, ins.evaluate(c, m, 0.95, with_p=False), data)
    text = ins.TEMPLATES[tpl].format(**v)
    assert "against 100% in other sectors (29 of 29). Each startup is counted in its main sector only. Left out as unknown: 2 whose only tracked rounds" in text


def test_hiding_named_rounds_removes_names_links_and_announcement_only_rounds():
    rs = [{**named_round(f"co{n}", date(2026, 1, 1), ["inv0"], filed=(1e6 if n % 2 else None)), "id": f"co{n}:r"} for n in range(40)] + [a_round("co40", 1e6, date(2026, 1, 1))]
    data = stub(companies=made_up_startups(41), investors=people(), rounds=rs, links=[lnk("inv0", r) for r in rs[:40]])
    less = ins.hide_named(data, 0)
    kept = {r["id"]: r for r in less.rounds}
    hidden = [r for r in rs[:40] if r["id"] not in kept or not kept[r["id"]]["investors"]]
    assert len(hidden) == 4 and len(less.links) == 36 and "co40:r2026" in kept                         # a tenth of the forty named rounds
    for r in hidden:
        assert (r["id"] in kept) == r["formd"] and (not r["formd"] or (kept[r["id"]]["announced"] is False and kept[r["id"]]["leads"] == []))
    assert len(data.rounds) == 41 and all(r["investors"] for r in data.rounds[:40])                    # the real data is untouched
    assert ins.hide_named(data, 0).rounds == less.rounds and ins.hide_named(data, 1).rounds != less.rounds


def test_a_headline_move_is_the_largest_relative_change_and_a_change_of_wording_is_a_full_move():
    old = "LiveOak Ventures leads 6 of the 178 Texas rounds in 24 months where we found a named lead."
    assert ins.headline_move(old, old) == 0
    assert ins.headline_move(old, old.replace("6 of the 178", "5 of the 160")) == pytest.approx(1 / 6)
    assert ins.headline_move(old, old.replace("LiveOak Ventures", "Another Made-Up Fund")) == 1 and ins.headline_move(old, None) == 1
    assert ins.headline_move("1,700 gaps, 53% of them", "1,275 gaps, 53% of them") == pytest.approx(0.25)


def test_a_finding_that_moves_by_more_than_a_quarter_when_a_tenth_of_named_rounds_are_hidden_is_withheld():
    invs = {f"inv{i}": investor(i) for i in range(7)}
    # three pairs of investors, each named together in exactly three startups: hide any one of those nine rounds and a pair drops out
    rs = [{**named_round(f"co{n}", date(2025, 1, 1), [f"inv{2 * (n // 3)}", f"inv{2 * (n // 3) + 1}"] if n < 9 else ["inv6"]), "id": f"co{n}:r"} for n in range(10)]
    data = stub(companies=made_up_startups(40, grants=2e6), investors=invs, rounds=rs)
    build = lambda d: [c for c in ins.fact_families(d) if c.id in ("syndicates.pairs.texas", "awards.list.texas")]  # noqa: E731
    plain = ins.run_engine(data, build(data))
    assert sorted(i["id"] for i in plain["insights"]) == ["awards.list.texas", "syndicates.pairs.texas"] and "reading" not in plain["insights"][0]
    res = ins.run_engine(data, build(data), reading=build)
    assert [i["id"] for i in res["insights"]] == ["awards.list.texas"]
    # the list grows by one startup of thirty each time, because the hidden round was the only sign of its equity: a small move, so it stays
    assert res["insights"][0]["reading"] == {"hidden_share": 0.1, "draws": 20, "mean_move": 0.0333, "largest_move": 0.0333, "limit": 0.25} and res["insights"][0]["rank"] == 1
    out = next(r for r in res["rejected"] if r["id"] == "syndicates.pairs.texas")
    assert out["stopped_by"] == "collecting" and "hidden at random" in out["reason"] and "It measures how much was read" in out["reason"]
    assert res["counts"]["shipped"] == 1 and res["counts"]["rejected_by_first_failed_gate"]["collecting"] == 1
