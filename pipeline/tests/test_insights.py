"""The insight gates, each shown to pass and to fail on small made-up tables with known answers.

Everything here is invented for the test: the startups, the dates and the dollar amounts.
"""
import json
import re
from datetime import date, timedelta

import pytest

from wildcatter import config
from wildcatter import insight_stats as st
from wildcatter import insights as ins
from wildcatter.insights import Candidate, Data, Measure, Side, View

CUTOFF = date(2026, 9, 30)
TEXAS = {"type": "texas", "key": "texas", "name": "Texas"}
WINDOW = {"months": 12, "recent": ["2025-09-30", "2026-09-30"], "earlier": ["2024-09-30", "2025-09-30"], "earlier_counted_as_of": "2025-09-30"}


def rows(n, amount=None, flagged=0, prefix="r"):
    """n made-up records; the first `flagged` carry the flag."""
    return [(f"{prefix}{i}", f"co-{prefix}{i}", amount, (i < flagged) if flagged or amount is None else None) for i in range(n)]


def stub(**kw) -> Data:
    base = dict(as_of=date(2026, 12, 28), cutoff=CUTOFF, companies={}, offerings=[], rounds=[], grants=[], links=[], investors={}, funds=[],
                metro_names={"austin": "Austin", "houston": "Houston"}, sector_names={"ai-software": "AI & software", "health-bio": "Health & bio"})
    return Data(**{**base, **kw})


def cand(a, b, kind="count_ratio", cid="t.one", measure=None, **kw) -> Candidate:
    """A candidate whose measurement is a fixed made-up table (or a function of the view, to exercise gates 4 and 6)."""
    base = dict(id=cid, family="test", audience=["vc"], question="?", template={"count_ratio": "change.raises", "proportion": "awards.no_equity",
                "median_ratio": "change.median", "sum_ratio": "change.dollars"}[kind], kind=kind, scope=TEXAS, window=WINDOW,
                measure=measure or (lambda view: Measure(Side("now", a), Side("before", b))), sources=["formd"], alternatives=["who_files"],
                native_formd=True)
    return Candidate(**{**base, **kw})


def run_one(c, extra=()):
    res = ins.run_engine(stub(), [c, *extra])
    shipped = {i["id"]: i for i in res["insights"]}
    rejected = {r["id"]: r for r in res["rejected"]}
    return shipped.get(c.id), rejected.get(c.id), res


# ---- the statistics give known answers -----------------------------------------------------------------
def test_exact_binomial_interval_matches_the_textbook_value():
    lo, hi = st.clopper_pearson(5, 20, 0.95)
    assert abs(lo - 0.0866) < 5e-4 and abs(hi - 0.4910) < 5e-4
    assert st.clopper_pearson(0, 10)[0] == 0.0 and st.clopper_pearson(10, 10)[1] == 1.0


def test_exact_p_values_match_known_values():
    assert abs(st.binom_two_sided_p(2, 10) - 0.109375) < 1e-9          # 2 * (1 + 10 + 45) / 1024
    assert abs(st.fisher_p(3, 10, 8, 10) - 0.0698) < 5e-4              # the classic 2x2 table 3/7 against 8/2
    assert st.binom_two_sided_p(50, 100) > 0.99


def test_count_ratio_interval_contains_one_only_when_counts_are_close():
    far, near = st.count_ratio(60, 30), st.count_ratio(33, 30)
    assert far["effect"] == 2.0 and far["low"] > 1 and far["p"] < 0.01
    assert near["low"] < 1 < near["high"] and near["p"] > 0.5


def test_resampled_median_and_sum_ratios_see_a_real_difference_and_not_a_fake_one():
    same = st.median_ratio([1e6, 2e6, 3e6, 4e6, 5e6] * 8, [1e6, 2e6, 3e6, 4e6, 5e6] * 8, salt="same")
    assert same["effect"] == 1 and same["p"] > 0.5 and same["low"] <= 1 <= same["high"]
    apart = st.median_ratio([8e6, 9e6, 10e6, 11e6] * 10, [1e6, 2e6, 3e6, 4e6] * 10, salt="apart")
    assert apart["low"] > 1 and apart["p"] < 0.001
    total = st.sum_ratio([5e6] * 60, [5e6] * 20, salt="total")
    assert total["effect"] == 3 and total["low"] > 1 and total["p"] < 0.001


def test_benjamini_hochberg_on_a_worked_example():
    keep, adj = st.benjamini_hochberg([0.001, 0.02, 0.03, 0.5, 0.9], 0.05)
    assert keep == [True, True, True, False, False]
    assert adj[0] == pytest.approx(0.005) and adj[1] == pytest.approx(0.05) and adj[3] == pytest.approx(0.625)
    assert st.adjusted_level(2, 100, 0.05) == pytest.approx(0.999) and st.adjusted_level(0, 100) == 0.95


def test_the_same_inputs_give_the_same_draws():
    a = st.median_ratio([1e6, 5e6, 9e6] * 9, [2e6, 3e6, 4e6] * 9, salt="x")
    assert a == st.median_ratio([1e6, 5e6, 9e6] * 9, [2e6, 3e6, 4e6] * 9, salt="x")


# ---- gate 1: big enough -----------------------------------------------------------------------------------
def test_gate_1_passes_at_two_times_and_fails_at_one_point_two():
    ok, _, _ = run_one(cand(rows(80), rows(40)))
    assert ok and ok["tests"]["size"]["status"] == "pass" and ok["effect"]["value"] == 2.0
    _, no, _ = run_one(cand(rows(120), rows(100)))
    assert no["stopped_by"] == "size"


def test_gate_1_accepts_ten_points_or_one_and_a_half_times_for_shares():
    assert ins.size_ok("proportion", 12.0, (0.52, 0.40)) and ins.size_ok("proportion", 4.0, (0.08, 0.04))
    assert not ins.size_ok("proportion", 6.0, (0.46, 0.40)) and not ins.size_ok("count_ratio", 1.49) and ins.size_ok("count_ratio", 1 / 1.5)


# ---- gate 2: enough evidence ------------------------------------------------------------------------------
def test_gate_2_needs_twenty_on_each_side():
    _, no, _ = run_one(cand(rows(45), rows(15)))
    assert no["stopped_by"] == "evidence" and no["n_b"] == 15
    ok, _, _ = run_one(cand(rows(60), rows(20)))
    assert ok["tests"]["evidence"]["status"] == "pass" and ok["sample"] == {"a": 60, "b": 20}


def test_a_single_fact_is_labelled_and_never_pretends_to_be_tested():
    fact = Candidate(id="t.fact", family="test", audience=["reporter"], question="?", template="awards.list", kind="fact", scope=TEXAS, window={},
                     measure=lambda v: Measure(Side("startups", [("acme", "acme", 3e6, None)]), extra={"with_awards": 4}), sources=["awards"],
                     alternatives=["untracked_equity"], record_type="companies",
                     fact_gates=lambda m: {"size": ("not_applicable", "no comparison"), "noise": ("not_applicable", "a count"), "one_company": ("not_applicable", "a list"),
                                           "collecting": ("disclosed", "says tracked"), "time": ("not_applicable", "no periods"), "corrections": ("pass", "no dollars")})
    res = ins.run_engine(stub(companies={"acme": {"name": "Acme Made-Up Robotics"}}), [fact])
    i = res["insights"][0]
    assert i["kind"] == "single_fact" and i["label"] == "Single fact" and i["test"] is None and i["effect"] is None
    assert i["tests"]["evidence"]["status"] == "disclosed" and i["tests"]["noise"]["status"] == "not_applicable"
    assert "Acme Made-Up Robotics" in i["finding"] and res["counts"]["single_facts_shipped"] == 1 and res["counts"]["comparisons_tried"] == 0


def test_a_fact_with_no_records_is_logged_not_shipped():
    fact = Candidate(id="t.none", family="test", audience=["vc"], question="?", template="awards.list", kind="fact", scope=TEXAS, window={},
                     measure=lambda v: Measure(Side("startups", [])), sources=["awards"], alternatives=[], fact_gates=lambda m: {})
    res = ins.run_engine(stub(), [fact])
    assert not res["insights"] and res["rejected"][0]["stopped_by"] == "nothing_to_report"


# ---- gate 3: unlikely to be noise ---------------------------------------------------------------------------
def test_gate_3_passes_alone_and_fails_once_many_comparisons_are_run():
    borderline = cand(rows(45), rows(26))                    # 1.73 times, p about 0.03
    ok, _, _ = run_one(borderline)
    assert ok and ok["tests"]["noise"]["status"] == "pass" and 0.02 < ok["effect"]["p"] < 0.04
    nulls = [cand(rows(50), rows(50), cid=f"t.null{i}") for i in range(30)]
    ok, no, res = run_one(borderline, nulls)
    assert ok is None and no["stopped_by"] == "noise" and no["p_adjusted"] > 0.05 and res["counts"]["comparisons_tried"] == 31


def test_gate_3_widens_the_interval_for_selection():
    strong = cand(rows(200), rows(80))
    nulls = [cand(rows(50), rows(50), cid=f"t.null{i}") for i in range(99)]
    ok, _, res = run_one(strong, nulls)
    assert ok["effect"]["level"] == pytest.approx(1 - 0.05 * 1 / 100) and res["counts"]["passed_benjamini_hochberg"] == 1
    assert ok["effect"]["low"] < ok["effect"]["low_95"] and ok["effect"]["high"] > ok["effect"]["high_95"] and ok["effect"]["low"] > 1


def test_candidates_that_fail_other_gates_still_count_as_comparisons_tried():
    _, _, res = run_one(cand(rows(80), rows(40)), [cand(rows(5), rows(2), cid="t.tiny"), cand(rows(100), rows(99), cid="t.flat")])
    assert res["counts"]["comparisons_tried"] == 3 and res["counts"]["tried"] == res["counts"]["shipped"] + res["counts"]["rejected"]


# ---- gate 4: not caused by our own collecting -------------------------------------------------------------------
def share_measure(all_sources, formd_alone):
    def m(view):
        (xa, na, xb, nb) = formd_alone if view.formd_only else all_sources
        return Measure(Side("here", rows(na, flagged=xa)), Side("elsewhere", rows(nb, flagged=xb, prefix="e")))
    return m


def test_gate_4_passes_when_the_finding_holds_on_form_d_alone():
    c = cand(None, None, "proportion", measure=share_measure((60, 100, 30, 100), (55, 100, 30, 100)), native_formd=False, formd_testable=True, record_type="companies")
    ok, _, _ = run_one(c)
    assert ok["tests"]["collecting"]["status"] == "pass" and ok["tests"]["collecting"]["numbers"]["effect"] == pytest.approx(25.0)


def test_gate_4_fails_when_the_difference_is_only_in_what_we_collected():
    c = cand(None, None, "proportion", measure=share_measure((60, 100, 30, 100), (31, 100, 30, 100)), native_formd=False, formd_testable=True, record_type="companies")
    _, no, _ = run_one(c)
    assert no["stopped_by"] == "collecting"


def test_gate_4_stops_a_comparison_that_cannot_be_tested_on_an_even_source():
    c = cand(rows(100, flagged=60), rows(100, flagged=30, prefix="e"), "proportion", native_formd=False, formd_testable=False, record_type="companies")
    _, no, _ = run_one(c)
    assert no["stopped_by"] == "collecting" and "does not ship" in no["reason"]


# ---- gate 5: not one company ---------------------------------------------------------------------------------
def test_gate_5_fails_when_one_round_makes_the_total():
    one_giant = rows(29, 2e6) + [("big", "co-big", 100e6, None)]
    _, no, _ = run_one(cand(one_giant, rows(30, 2e6, prefix="e"), "sum_ratio", correction="none"))      # $158M against $60M
    assert "one_company" in no["failed_gates"].split("|") and no["effect"] == pytest.approx(158 / 60, abs=1e-3)


def test_gate_5_passes_when_the_total_is_spread_over_many_rounds():
    ok, _, _ = run_one(cand(rows(90, 2e6), rows(30, 2e6, prefix="e"), "sum_ratio", correction="none"))
    assert ok["tests"]["one_company"]["status"] == "pass" and ok["effect"]["value"] == 3.0


# ---- gate 6: fair in time ---------------------------------------------------------------------------------------
def test_gate_6_fails_a_period_comparison_that_cannot_be_rewound():
    _, no, _ = run_one(cand(rows(80), rows(40), period=True, native_formd=False, formd_testable=True))
    assert "time" in no["failed_gates"].split("|")


def test_gate_6_fails_when_the_change_depends_on_leaving_out_unconfirmed_startups():
    def m(view):
        return Measure(Side("now", rows(100 if view.with_unconfirmed else 40)), Side("before", rows(110 if view.with_unconfirmed else 80, prefix="e")))
    _, no, _ = run_one(cand(None, None, measure=m, period=True))
    assert no["stopped_by"] == "time"


def test_gate_6_passes_and_reports_what_late_filings_would_have_done():
    def m(view):
        return Measure(Side("now", rows(40)), Side("before", rows(80 if view.same_point else 100, prefix="e")))
    ok, _, _ = run_one(cand(None, None, measure=m, period=True))
    assert ok["tests"]["time"]["status"] == "pass" and ok["tests"]["time"]["numbers"]["effect_all_filings"] == pytest.approx(0.4)


def offering(i, sold_on, filed_after=14, amount=2e6, company=None):
    filed = sold_on + timedelta(days=filed_after)
    return {"id": f"co{i}:r1", "event": f"formd:{i:04d}", "company": company or f"co{i}", "date": sold_on, "filed": filed, "history": [(filed, amount)], "amount": amount, "url": "u"}


def made_up_startups(n, **kw):
    return {f"co{i}": {"id": f"co{i}", "name": f"Made-Up {i}", "metro": "austin", "sector": "ai-software", "headline": True, "status": "active",
                       "equity": 0, "grants": 0, "moved_out": False, **kw} for i in range(n)}


def test_an_earlier_period_is_counted_as_it_stood_at_the_same_point():
    """60 raises in the earlier year, 30 of them filed eight months late; 30 in the recent year. Counted today that is a
    halving. Counted as each year stood at its own end it is 30 against 30, and nothing ships."""
    offs = [offering(i, date(2025, 3, 1), filed_after=240 if i < 30 else 14) for i in range(60)]
    offs += [offering(i, date(2026, 3, 1)) for i in range(60, 90)]
    data = stub(companies=made_up_startups(90), offerings=offs)
    c = next(c for c in ins.change_family(data) if c.id == "change.raises.texas.texas.12m")
    fair, naive = c.measure(View()), c.measure(View(same_point=False))
    assert (fair.a.n, fair.b.n) == (30, 30) and (naive.a.n, naive.b.n) == (30, 60)
    res = ins.run_engine(data, [c])
    assert not res["insights"] and res["rejected"][0]["stopped_by"] == "size"


def test_an_amendment_filed_later_does_not_reach_back_into_the_earlier_period():
    o = offering(0, date(2025, 3, 1), amount=9e6)
    o["history"] = [(date(2025, 3, 15), 1e6), (date(2026, 2, 1), 9e6)]         # most of the money was reported after the window closed
    data = stub(companies=made_up_startups(1), offerings=[o])
    then = ins.formd_window(data, View(), date(2024, 9, 30), date(2025, 9, 30), date(2025, 9, 30))
    now = ins.formd_window(data, View(), date(2024, 9, 30), date(2025, 9, 30), CUTOFF)
    assert then[0]["amount_then"] == 1e6 and now[0]["amount_then"] == 9e6


def test_filing_lag_is_measured_from_sale_date_to_first_filing():
    offs = [offering(i, date(2024, 1, 1), filed_after=d) for i, d in enumerate([10] * 8 + [100, 200])]
    lag = ins.filing_lag(stub(companies=made_up_startups(10), offerings=offs))
    assert lag["n"] == 10 and lag["median_days"] == 10 and lag["within_15_days"] == 0.8 and lag["within_180_days"] == 0.9


# ---- gate 7: does not flip if $400M of equity moves ----------------------------------------------------------------
def test_gate_7_fails_a_dollar_finding_that_400m_could_reverse():
    _, no, _ = run_one(cand(rows(90, 10e6), rows(30, 10e6, prefix="e"), "sum_ratio", correction="dollars"))     # $900M against $300M
    assert no["stopped_by"] == "corrections"


def test_gate_7_passes_a_dollar_finding_too_big_to_reverse():
    ok, _, _ = run_one(cand(rows(300, 10e6), rows(30, 10e6, prefix="e"), "sum_ratio", correction="dollars"))    # $3B against $300M
    assert ok["tests"]["corrections"]["status"] == "pass" and ok["tests"]["corrections"]["numbers"]["effect"] == pytest.approx(2600 / 700)


def test_gate_7_removes_the_rounds_that_would_hurt_a_median_most():
    high = rows(5, 2e6) + rows(19, 20e6, prefix="h")           # median $20M rests on 19 rounds worth $380M: removing them leaves $2M
    _, no, _ = run_one(cand(high, rows(30, 2e6, prefix="e"), "median_ratio", correction="median"))
    assert no["stopped_by"] == "corrections"
    solid = rows(5, 2e6) + rows(60, 20e6, prefix="h")          # $1.2B of large rounds: $400M cannot move the median
    ok, _, _ = run_one(cand(solid, rows(30, 2e6, prefix="e"), "median_ratio", correction="median"))
    assert ok["tests"]["corrections"]["status"] == "pass"


def record_data(top, runner_up):
    comps = made_up_startups(2)
    rounds = [{"id": "co0:r1", "company": "co0", "date": date(2026, 6, 1), "amount": top, "kind": "equity", "stage": "unstated", "formd": True, "announced": False, "investors": [], "leads": [], "url": "u"},
              {"id": "co1:r1", "company": "co1", "date": date(2021, 6, 1), "amount": runner_up, "kind": "equity", "stage": "unstated", "formd": True, "announced": False, "investors": [], "leads": [], "url": "u"}]
    return stub(companies=comps, rounds=rounds)


def test_a_record_ships_only_if_it_is_one_and_a_half_times_the_next_and_400m_clear():
    def outcome(top, runner_up):
        data = record_data(top, runner_up)
        c = next(c for c in ins.fact_families(data) if c.id == "records.largest_round.texas.texas")
        res = ins.run_engine(data, [c])
        return res["insights"][0] if res["insights"] else res["rejected"][0]
    assert outcome(1.2e9, 0.3e9)["finding"].startswith("Made-Up 0's $1.2B round of June 1, 2026 is the largest tracked equity round in Texas, 4.0 times")
    assert outcome(0.5e9, 0.4e9)["stopped_by"] == "size"
    assert outcome(0.6e9, 0.3e9)["stopped_by"] == "corrections"      # twice the next, but only $300M ahead


# ---- families on made-up data ---------------------------------------------------------------------------------------
def test_awards_comparison_uses_form_d_alone_when_asked():
    comps = made_up_startups(4, grants=2e6)
    comps["co3"]["sector"] = "health-bio"
    rnd = lambda co, formd: {"id": f"{co}:r1", "company": co, "date": date(2024, 1, 1), "amount": 2e6, "kind": "equity", "stage": "unstated",  # noqa: E731
                             "formd": formd, "announced": not formd, "investors": [], "leads": [], "url": "u"}
    padding = {f"pad{i}": {**comps["co3" if i < 20 else "co0"], "id": f"pad{i}", "grants": 0} for i in range(40)}     # so both sectors reach 20 startups
    data = stub(companies={**comps, **padding}, offerings=[offering(0, date(2024, 1, 1))], rounds=[rnd("co0", True), rnd("co1", False)])
    fam = {x.id: x for x in ins.awards_family(data)}
    m_all = fam["awards.no_equity.sector.ai-software"].measure(View())
    m_fd = fam["awards.no_equity.sector.ai-software"].measure(View(formd_only=True))
    assert (m_all.a.x, m_all.a.n) == (1, 3) and (m_fd.a.x, m_fd.a.n) == (2, 3)        # co1 has only an announced round, which Form D alone cannot see


def test_quiet_list_measures_each_startup_against_repeat_raisers():
    comps = made_up_startups(40)
    offs = []
    for i in range(30):                                   # thirty startups that raised twice, 12 months apart, long ago
        offs += [offering(i, date(2018, 1, 1), company=f"co{i}"), {**offering(100 + i, date(2019, 1, 1), company=f"co{i}"), "id": f"co{i}:r2"}]
    offs.append(offering(30, date(2023, 1, 1), company="co30"))       # quiet for 45 months: longer than the 12-month habit
    offs.append(offering(31, date(2026, 5, 1), company="co31"))       # raised four months ago: not quiet
    offs.append(offering(32, date(2023, 1, 1), amount=2e5, company="co32"))   # quiet but never raised $1M
    comps["co33"]["status"] = "acquired"
    offs.append(offering(33, date(2023, 1, 1), company="co33"))       # quiet because it was bought
    data = stub(companies=comps, offerings=offs)
    c = next(c for c in ins.fact_families(data) if c.id == "quiet.texas")
    m = c.measure(View())
    assert [r[1] for r in m.a.rows] == ["co30"] and m.extra["p90_days"] == 365 and m.extra["gaps"] == 30


def test_fund_manager_key_folds_series_into_their_master():
    assert ins.fund_family_key("NORTHSTAR VC SERIES 36 A SERIES OF NORTHSTAR VENTURE CAPITAL LLC") == "northstar"
    assert ins.fund_family_key("Longshot, a series of VUVP Fund LLC") == "vuvp" and ins.fund_family_key("8VC Entrepreneurs Fund VII, L.P.") == "8vc"


def test_months_before_handles_month_ends():
    assert ins.months_before(date(2026, 9, 30), 12) == date(2025, 9, 30) and ins.months_before(date(2026, 3, 31), 1) == date(2026, 2, 28)
    assert ins.months_before(date(2026, 1, 15), 24) == date(2024, 1, 15)


# ---- the shuffle ------------------------------------------------------------------------------------------------------
def test_a_real_change_ships_and_disappears_when_dates_are_shuffled():
    offs = [offering(i, date(2025, 10, 5) + timedelta(days=3 * i)) for i in range(110)]               # 110 raises in the recent year
    offs += [offering(200 + i, date(2024, 10, 5) + timedelta(days=9 * i)) for i in range(35)]         # 35 the year before
    offs += [offering(400 + i, date(2022, 10, 5) + timedelta(days=5 * i)) for i in range(145)]        # and as many again in the two years before that
    data = stub(companies=made_up_startups(600), offerings=offs)
    cands = [c for c in ins.change_family(data) if c.id.startswith("change.raises.texas")]
    assert [i["id"] for i in ins.run_engine(data, cands)["insights"]] == ["change.raises.texas.texas.12m"]
    for seed in range(5):
        mixed = ins.shuffled(data, "period", seed)
        assert not ins.run_engine(mixed, [c for c in ins.change_family(mixed) if c.id.startswith("change.raises.texas")])["insights"]


def test_first_raise_is_a_fact_about_the_record_and_survives_the_shuffle():
    """A startup's first raise is marked once, from the real dates. If it were worked out again after the dates were
    shuffled, the earliest of several random dates would always look like the first, and every shuffle would show a fall."""
    offs = [offering(i, date(2023, 1, 1) + timedelta(days=i), company=f"co{i % 40}") for i in range(120)]      # 40 startups, three raises each
    data = stub(companies=made_up_startups(40), offerings=offs)
    firsts = {o["event"] for o in data.offerings if o["first"]}
    assert len(firsts) == 40 and firsts == {f"formd:{i:04d}" for i in range(40)}
    mixed = ins.shuffled(data, "period", 3)
    assert {o["event"] for o in mixed.offerings if o["first"]} == firsts and [o["date"] for o in mixed.offerings] != [o["date"] for o in offs]


def test_fund_managers_first_filing_is_marked_once():
    funds = [{"cik": str(i), "name": n, "city": "Austin", "metro": "austin", "date": date(2025, 1, 1) + timedelta(days=i), "amount": 1e6, "target": None, "url": "u"}
             for i, n in enumerate(["Made-Up Ventures I LP", "Made-Up Ventures II LP", "Other Invented Fund LP", "Deal A, a series of Made-Up Master LLC"])]
    data = stub(funds=funds)
    assert [f["first"] for f in data.funds] == [True, False, True, False]
    assert [f["first"] for f in ins.shuffled(data, "period", 1).funds if f["cik"] in "02"] == [True, True]


def test_group_shuffle_deals_metros_across_startups_and_funds_together():
    comps = made_up_startups(60)                                                  # every startup in Austin
    funds = [{"cik": str(i), "name": f"Fund{i} LP", "city": "Houston", "metro": "houston", "date": date(2025, 1, 1), "amount": 1e6, "target": None, "url": "u"} for i in range(60)]
    mixed = ins.shuffled(stub(companies=comps, funds=funds), "group", 2)          # every fund in Houston: as different as can be
    in_austin = sum(1 for c in mixed.companies.values() if c["metro"] == "austin")
    assert 15 < in_austin < 45 and in_austin + sum(1 for f in mixed.funds if f["metro"] == "austin") == 60


def test_shuffling_groups_keeps_every_total():
    comps = made_up_startups(50)
    for i in range(25):
        comps[f"co{i}"]["metro"] = "houston"
    mixed = ins.shuffled(stub(companies=comps), "group", 1)
    assert sorted(c["metro"] for c in mixed.companies.values()) == sorted(c["metro"] for c in comps.values())
    assert [c["metro"] for c in mixed.companies.values()] != [c["metro"] for c in comps.values()]


# ---- what is published --------------------------------------------------------------------------------------------------
def test_every_sentence_comes_from_a_template_and_every_alternative_from_the_fixed_list():
    for key, text in ins.TEMPLATES.items():
        assert not re.search(r"\b(because|caus\w+|due to|driv\w+|will|expect\w*|forecast\w*|should|recommend\w*|all startups|every startup)\b", text, re.I), key
    data = stub()
    for c in [cand(rows(80), rows(40)), cand(rows(80), rows(40), cid="t.two", alternatives=["who_files", "national"])]:
        i = ins.run_engine(data, [c])["insights"][0]
        assert set(i["alternatives"]) <= set(ins.ALTERNATIVES) and i["finding"] == ins.TEMPLATES[i["template"]].format(**i["filled"])


def test_a_shipped_insight_names_every_record_behind_it():
    ok, _, _ = run_one(cand(rows(60), rows(20, prefix="e")))
    assert len(ok["records"]["rounds"]) == 80 and len(ok["records"]["companies"]) == 80
    assert len(ok["sides"]["a"]["rows"]) == 60 and ok["sides"]["b"]["n"] == 20 and set(ok["tests"]) == set(ins.GATES)


OUT = config.SITE_DATA / "insights.json"


@pytest.mark.skipif(not OUT.exists(), reason="insights not built")
def test_the_published_file_adds_up_and_opens_its_records():
    d = json.loads(OUT.read_text())
    c = d["counts"]
    assert c["tried"] == c["shipped"] + c["rejected"] == c["comparisons_tried"] + c["single_facts_tried"]
    assert c["shipped"] == len(d["insights"]) and sum(c["rejected_by_first_failed_gate"].values()) == c["rejected"]
    look = json.loads((config.SITE_DATA / d["lookup_file"]).read_text())
    core = json.loads((config.SITE_DATA / "core.json").read_text())
    known = {r[0] for r in core["companies"]["rows"]}
    for i in d["insights"]:
        assert all(g["status"] != "fail" for g in i["tests"].values()) and set(i["tests"]) == set(d["gates"]), i["id"]
        assert set(i["alternatives"]) <= set(d["alternatives"]) and i["finding"] and i["sources"], i["id"]
        assert (i["kind"] == "single_fact") == (i["label"] == "Single fact") and "all startups" not in i["finding"].lower()
        for kind in ("companies", "rounds", "investors", "funds"):
            assert set(i["records"][kind]) <= set(look[kind]), (i["id"], kind)
        assert set(i["records"]["companies"]) <= known, i["id"]
        if i["kind"] == "comparison":
            e = i["effect"]
            assert e["p_adjusted"] <= d["thresholds"]["false_discovery_rate"] and min(i["sample"].values()) >= d["thresholds"]["min_records_each_side"]
            assert not (e["low"] <= (0 if e["unit"] == "percentage_points" else 1) <= e["high"]), i["id"]
    rejected = (config.ROOT / "ops" / "insights" / "rejected.csv").read_text().strip().splitlines()
    assert len(rejected) - 1 == c["rejected"]
