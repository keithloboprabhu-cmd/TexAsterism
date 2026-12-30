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
from wildcatter import rounds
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
                     measure=lambda v: Measure(Side("startups", [("acme", "acme", 3e6, None)]),
                                               extra={"with_awards": 4, "lists": {"left_out_moved_sold_public_or_closed": []}}), sources=["awards"],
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


def a_round(co, amount, on, filed=None, **kw):
    """A made-up round. `filed` is what the startup itself reported selling on Form D, if it filed one."""
    return {"id": f"{co}:r{on.year if on else 0}", "company": co, "date": on, "amount": amount, "kind": "equity", "stage": "unstated", "formd": filed is not None,
            "announced": filed is None, "investors": [], "leads": [], "url": "u", "precision": "day", "secondary": False,
            "formd_amount": filed, "formd_date": on if filed else None, **kw}


def record_outcome(*rounds):
    data = stub(companies=made_up_startups(3), rounds=list(rounds))
    c = next(c for c in ins.fact_families(data) if c.id == "records.largest_round.texas.texas")
    res = ins.run_engine(data, [c])
    return res["insights"][0] if res["insights"] else res["rejected"][0]


def test_a_record_ships_only_if_it_is_one_and_a_half_times_the_next_and_400m_clear():
    old = lambda amount: a_round("co1", amount, date(2021, 6, 1), filed=amount)  # noqa: E731
    ok = record_outcome(a_round("co0", 1.2e9, date(2026, 6, 1), filed=1.2e9), old(0.3e9))
    assert ok["finding"].startswith("Made-Up 0's $1.2B raise, reported on SEC Form D with a first sale on June 1, 2026, is the largest tracked equity round in Texas, 4.0 times")
    assert ok["tests"]["corrections"]["status"] == "pass" and ok["tests"]["size"]["status"] == "pass"
    assert record_outcome(a_round("co0", 0.5e9, date(2026, 6, 1), filed=0.5e9), old(0.4e9))["stopped_by"] == "size"
    assert record_outcome(a_round("co0", 0.6e9, date(2026, 6, 1), filed=0.6e9), old(0.3e9))["stopped_by"] == "corrections"      # twice the next, but only $300M ahead


def test_a_record_is_claimed_on_primary_money_only():
    """An announced $1B that includes shares sold by earlier holders is not $1B raised by the company. Only what the company
    itself reported selling on Form D can hold a record; an announcement alone holds none."""
    announced_only = a_round("co0", 1.0e9, date(2026, 5, 1), precision="month", secondary=True)
    no = record_outcome(announced_only, a_round("co1", 0.2e9, date(2021, 6, 1), filed=0.2e9))
    assert no["stopped_by"] == "nothing_to_report" and "not above every announced round" in no["reason"]
    with_filing = a_round("co0", 1.0e9, date(2026, 5, 1), filed=0.775e9, precision="month", secondary=True)      # $775M primary on Form D, $1B announced
    ok = record_outcome(with_filing, a_round("co1", 0.2e9, date(2021, 6, 1), filed=0.2e9))
    assert "$775M raise" in ok["finding"] and "$1.0B" not in ok["finding"] and "first" not in ok["finding"].replace("first sale", "")
    assert ok["sides"]["a"]["rows"][0][2] == 0.775e9


def test_another_startups_announced_round_counts_at_its_full_size_against_a_record():
    rival = a_round("co1", 0.9e9, date(2025, 1, 1))                                 # announced, never on Form D, perhaps part secondary
    no = record_outcome(a_round("co0", 1.2e9, date(2026, 6, 1), filed=1.2e9), rival, a_round("co2", 0.1e9, date(2020, 1, 1), filed=0.1e9))
    assert no["stopped_by"] == "size" and "1.33 times" in no["reason"]


def test_no_finding_claims_a_first_round_of_some_size():
    data = stub(companies=made_up_startups(3), rounds=[a_round("co0", 1.2e9, date(2026, 6, 1), filed=1.2e9)])
    assert not [c.id for c in ins.all_candidates(data) if c.id.startswith("records.first")]
    assert not [k for k in ins.TEMPLATES if k.startswith("records.first")]


def test_a_month_only_date_cannot_decide_an_order():
    assert rounds.date_precision("month only. 775M primary plus 225M secondary purchase") == "month" and rounds.date_precision("restated; 2021 (year only)") == "year"
    assert rounds.date_precision("June 2015 (month precision)") == "month" and rounds.date_precision("") == "day"
    may = {"date": date(2026, 5, 1), "precision": "month"}
    assert ins.latest_possible(may) == date(2026, 5, 31)
    assert ins.placed(may, date(2026, 5, 15)) is None                 # some day in May: before or after the 15th cannot be said
    assert ins.placed(may, date(2026, 4, 30)) == "after" and ins.placed(may, date(2026, 5, 31)) == "before"
    assert ins.placed({"date": date(2026, 5, 1), "precision": "day"}, date(2026, 5, 15)) == "before"
    assert ins.placed({"date": None, "precision": "day"}, date(2026, 5, 15)) is None
    assert ins.placed({"date": date(2025, 1, 1), "precision": "year"}, date(2025, 6, 30)) is None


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


def test_quiet_list_leaves_out_a_startup_with_a_later_round_in_any_source():
    comps = made_up_startups(40)
    offs = []
    for i in range(30):
        offs += [offering(i, date(2018, 1, 1), company=f"co{i}"), {**offering(100 + i, date(2019, 1, 1), company=f"co{i}"), "id": f"co{i}:r2"}]
    for i in (30, 31, 32, 33):
        offs.append(offering(i, date(2023, 1, 1), company=f"co{i}"))               # four startups whose last Form D raise is 45 months old
    rounds = [a_round("co31", 9e6, date(2026, 2, 1)),                               # an announced round last February: not quiet
              a_round("co32", None, None),                                          # a round with no date: cannot be called quiet
              a_round("co33", 5e6, date(2022, 1, 1))]                               # an announced round before the filing changes nothing
    data = stub(companies=comps, offerings=offs, rounds=rounds)
    c = next(c for c in ins.fact_families(data) if c.id == "quiet.texas")
    m = c.measure(View())
    assert sorted(r[1] for r in m.a.rows) == ["co30", "co33"]
    assert sorted(r[1] for r in m.extra["lists"]["left_out_later_or_undated_round"]) == ["co31", "co32"]
    i = ins.run_engine(data, [c])["insights"][0]
    assert i["finding"].startswith("2 tracked Texas startups that raised $1M or more in a single Form D filing") and "Left out: 2 more" in i["finding"] and "gaps between Form D raises" in i["finding"]
    assert "gaps of more than five years are not measured, and two filings less than 30 days apart are read as one raise" in i["finding"] and "The records do not say why" in i["finding"]
    assert i["headline"] == "2 Texas startups have gone unusually long, up to 5 years, without a new Form D raise."
    assert "last raise" not in i["finding"] and "raisers" not in i["finding"]


def test_fund_manager_key_folds_series_into_their_master():
    assert ins.fund_family_key("NORTHSTAR VC SERIES 36 A SERIES OF NORTHSTAR VENTURE CAPITAL LLC") == "northstar"
    assert ins.fund_family_key("Longshot, a series of VUVP Fund LLC") == "vuvp" and ins.fund_family_key("8VC Entrepreneurs Fund VII, L.P.") == "8vc"


def test_months_before_handles_month_ends():
    assert ins.months_before(date(2026, 9, 30), 12) == date(2025, 9, 30) and ins.months_before(date(2026, 3, 31), 1) == date(2026, 2, 28)
    assert ins.months_before(date(2026, 1, 15), 24) == date(2024, 1, 15)


# ---- lists and their sentences ---------------------------------------------------------------------------------------
def fact(data, cid):
    c = next(c for c in ins.fact_families(data) if c.id == cid)
    res = ins.run_engine(data, [c])
    return (res["insights"] or res["rejected"])[0], c.measure(View())


def test_awards_list_leaves_out_startups_that_left_or_have_an_investor_or_a_round_of_unknown_kind_and_says_so():
    comps = made_up_startups(10, grants=3e6)
    comps["co0"]["grants"] = 9e6
    comps["co1"].update(status="moved_out", moved_out=True)
    comps["co2"]["status"] = "acquired"
    comps["co3"]["status"] = "public"
    comps["co4"]["on_map"] = False                       # no coordinates: still a tracked startup, still counted
    rounds = [a_round("co6", 2e6, date(2024, 1, 1)),                                     # co6 has equity, so it is not on the list at all
              a_round("co7", None, date(2024, 1, 1), kind="undisclosed")]                # a round of unstated kind: unknown, left out and counted
    links = [{"investor": "inv0", "company": "co8", "relation": "portfolio", "round_id": None, "date": None},      # an investor lists it: left out and counted
             {"investor": "inv1", "company": "co9", "relation": "cohort", "round_id": None, "date": None}]         # a program is not an investor: stays
    data = stub(companies=comps, rounds=rounds, links=links)
    i, m = fact(data, "awards.list.texas")
    assert [r[1] for r in m.a.rows] == ["co0", "co4", "co5", "co9"]
    assert sorted(r[1] for r in m.extra["lists"]["left_out_moved_sold_public_or_closed"]) == ["co1", "co2", "co3"]
    assert i["finding"] == ("4 tracked Texas startups hold $1M or more in public awards, and we found no equity round and no investor for them. The largest is Made-Up 0, with $9M in awards. "
                            "Left out: 1 whose only tracked rounds are of mixed or unstated kind, 1 that an investor's portfolio page or a round ties to an investor, "
                            "and 3 that a source shows moved away, were sold, went public or closed.")
    assert i["headline"] == "4 Texas startups hold $1M+ in public awards; we found no equity round or investor."
    assert ins._lookup(data, [i])["companies_not_in_core"] == ["co4"]


def investor(i, region="Bay Area", tx=False):
    return {"id": f"inv{i}", "name": f"Invented Capital {i}", "region": region, "tx": tx, "type": "vc"}


def link(inv, co, on):
    return {"investor": f"inv{inv}", "company": co, "relation": "round_investor", "round_id": f"{co}:r{on.year}", "date": on}


def test_newcomers_name_the_most_common_named_sector_and_count_startups_and_unknown_headquarters():
    comps = made_up_startups(8)
    for k in ("co0", "co1", "co2"):
        comps[k]["sector"] = "other"                       # the most common tag, and not a sector
    for k in ("co3", "co4"):
        comps[k]["sector"] = "health-bio"
    invs = {f"inv{i}": investor(i) for i in range(6)}
    invs["inv6"], invs["inv7"], invs["inv8"] = investor(6, region="Unknown"), investor(7, region=None), investor(8, region="Texas", tx=True)
    invs["inv9"] = investor(9)
    links = [link(0, "co0", date(2026, 3, 1)), link(1, "co1", date(2026, 3, 1)), link(2, "co2", date(2026, 3, 1)),      # three pairings with no named sector
             link(3, "co3", date(2026, 4, 1)), link(3, "co4", date(2026, 4, 1)),                                         # one investor, two health startups
             link(4, "co5", date(2026, 5, 1)), link(5, "co5", date(2026, 5, 1)),                                         # two investors, one software startup
             link(6, "co6", date(2026, 6, 1)), link(7, "co6", date(2026, 6, 1)), link(8, "co6", date(2026, 6, 1)),       # no known headquarters; a Texas firm
             link(9, "co7", date(2024, 1, 1)), link(9, "co5", date(2026, 5, 1))]                                         # seen in Texas before 2026
    rounds = [{**a_round(co, 1e6, on), "id": rid} for rid, co, on in sorted({(l["round_id"], l["company"], l["date"]) for l in links})]
    i, _ = fact(stub(companies=comps, investors=invs, links=links, rounds=rounds), "newcomers.2026.texas")
    assert i["finding"].startswith("At least 6 investors based outside Texas appear in a tracked Texas round for the first time in 2026: 7 pairings with 6 startups. "
                                   "The most common named sectors are AI & software and Health & bio (2 pairings each); 3 pairings are with startups that have no named sector. "
                                   "Not counted: 2 more first-time investors with no known headquarters, and any investor whose round a source dates before 2026.")
    assert i["headline"] == "At least 6 out-of-state investors are new to our records of Texas rounds in 2026."
    assert "Other" not in i["finding"] and not ins.counts_not_reproduced(i)
    # a round that any source dates before the year is not new in it, even when a later item repeats it (DECISIONS.md 127)
    repeated = [{**r, "date": date(2025, 10, 1)} if r["company"] == "co3" else {**r, "dates": [date(2025, 12, 20), r["date"]]} if r["company"] == "co0" else r for r in rounds]
    j, m = fact(stub(companies=comps, investors=invs, links=links, rounds=repeated), "newcomers.2026.texas")
    assert {r[0] for r in m.a.rows} == {"inv1", "inv2", "inv4", "inv5"}
    assert "The most common named sector is AI & software (2 pairings)" in j["finding"]


def named_round(co, on, investors, leads=(), **kw):
    return a_round(co, 2e6, on, investors=sorted(investors), leads=sorted(leads), **kw)


def test_every_tied_lead_is_named_with_rounds_and_startups():
    invs = {f"inv{i}": investor(i) for i in range(4)}
    rs = [named_round("co0", date(2025, 6, 1), ["inv0"], ["inv0"]), named_round("co0", date(2026, 6, 1), ["inv0"], ["inv0"]), named_round("co1", date(2026, 1, 1), ["inv0"], ["inv0"]),
          named_round("co2", date(2025, 7, 1), ["inv1"], ["inv1"]), named_round("co3", date(2026, 2, 1), ["inv1"], ["inv1"]), named_round("co4", date(2026, 3, 1), ["inv1"], ["inv1"]),
          named_round("co5", date(2026, 4, 1), ["inv2"], ["inv2"]),
          named_round("co6", None, ["inv2"], ["inv2"]),                                           # a lead round with no date: not placed, and counted as such
          named_round("co7", date(2024, 12, 1), ["inv2"], ["inv2"], precision="month")]           # some day in the month the window opens: not placed either
    i, _ = fact(stub(companies=made_up_startups(8), investors=invs, rounds=rs), "syndicates.leads.texas")
    assert i["stopped_by"] == "nothing_to_report" and "could put another investor level" in i["reason"]     # inv2 has 1 and 2 more that may be inside: it could tie
    rs[5:] = [named_round("co4", date(2026, 3, 1), ["inv1"], ["inv1"]), named_round("co5", date(2026, 4, 1), ["inv2"], ["inv2"]),
              named_round("co6", None, ["inv2"], ["inv2"]),
              named_round("co7", date(2026, 5, 1), [], [])]                                       # a round that names no lead
    i, _ = fact(stub(companies=made_up_startups(8), investors=invs, rounds=rs), "syndicates.leads.texas")
    assert i["finding"] == ("2 investors are each named as lead in 3 tracked Texas rounds in the 24 months to December 28, 2026, and no investor we found has more: "
                            "Invented Capital 0 (2 startups); Invented Capital 1 (3 startups). Of 8 tracked rounds in that time, 7 name a lead; "
                            "1 more rounds that name a lead could not be placed for lack of an exact date.")
    assert i["headline"] == "2 investors each lead 3 of the 7 Texas rounds in 24 months where we found a named lead."
    assert not ins.counts_not_reproduced(i)
    alone, _ = fact(stub(companies=made_up_startups(8), investors=invs, rounds=rs[:3] + rs[6:]), "syndicates.leads.texas")
    assert alone["finding"].startswith("Invented Capital 0 is named as lead in 3 tracked Texas rounds of 2 startups in the 24 months")
    assert alone["headline"] == "Invented Capital 0 leads 3 of the 4 Texas rounds in 24 months where we found a named lead."


def test_pairs_count_rounds_with_no_date_so_ties_are_not_missed():
    invs = {f"inv{i}": investor(i) for i in range(6)}
    rs = [named_round(f"co{n}", date(2023, 1, 1), ["inv0", "inv1"]) for n in range(3)]
    rs += [named_round(f"co{n}", date(2023, 1, 1), ["inv2", "inv3"]) for n in (3, 4)] + [named_round("co5", None, ["inv2", "inv3"])]      # the third startup comes from an undated round
    rs += [named_round(f"co{n}", date(2023, 1, 1), ["inv4", "inv5"]) for n in (6, 7)]
    i, _ = fact(stub(companies=made_up_startups(8), investors=invs, rounds=rs), "syndicates.pairs.texas")
    assert i["finding"].startswith("2 pairs of investors are each named together in rounds of 3 tracked startups, and no pair has more: "
                                   "Invented Capital 0 and Invented Capital 1; Invented Capital 2 and Invented Capital 3.")
    assert not ins.counts_not_reproduced(i)


def test_new_pairs_are_counted_but_never_shipped_and_an_undated_pairing_is_not_new():
    invs = {f"inv{i}": investor(i) for i in range(5)}
    rs = [named_round(f"co{i}", date(2023, 1, 1), [f"inv{i}"]) for i in range(5)]                 # each investor has an earlier Texas round
    rs += [named_round("co5", date(2026, 6, 1), ["inv0", "inv1", "inv2"]),                        # three new pairs from one round
           named_round("co6", date(2026, 7, 1), ["inv0", "inv1"]),                                # one of them again, at a second startup
           named_round("co7", None, ["inv3", "inv4"]),                                            # undated: these two may have met long ago
           named_round("co8", date(2026, 8, 1), ["inv3", "inv4"])]
    i, m = fact(stub(companies=made_up_startups(9), investors=invs, rounds=rs), "syndicates.new_pairs.texas")
    assert len({r[0] for r in m.a.rows}) == 3 and "inv3|inv4" not in {r[0] for r in m.a.rows}
    assert i["stopped_by"] == "collecting"          # it counts our reading: a finding that grows when more pages are read is never shipped


# ---- every count in a sentence comes from its own record list ------------------------------------------------------------
def test_no_sentence_contains_a_count_its_record_list_does_not_reproduce():
    comps = made_up_startups(8, grants=3e6)
    invs = {f"inv{i}": investor(i) for i in range(4)}
    rs = [named_round(f"co{n}", date(2026, 1, 1) + timedelta(days=n), ["inv0", "inv1"], ["inv0"]) for n in range(4)]
    funds = [a_fund(i, f"Now{i} Ventures LP", [f"founder {i}"], on=date(2026, 3, 1), amount=(0 if i < 4 else 2e6)) for i in range(6)]
    data = stub(companies=comps, investors=invs, rounds=rs, funds=funds, links=[link(2, "co1", date(2026, 3, 1))])
    res = ins.run_engine(data, ins.fact_families(data) + [cand(rows(80), rows(40)), cand(rows(100, flagged=60), rows(100, flagged=30, prefix="e"), "proportion", cid="t.share")])
    assert {i["id"] for i in res["insights"]} >= {"awards.list.texas", "funds.filed.texas.12m", "syndicates.leads.texas", "syndicates.pairs.texas", "newcomers.2026.texas", "t.one", "t.share"}
    for i in res["insights"]:
        assert ins.counts_not_reproduced(i) == [], i["id"]
        wrong = {**i, "finding": re.sub(r"\b(\d+) (tracked|Texas funds|pairings|investors based)", lambda m: f"{int(m.group(1)) + 1000} {m.group(2)}", i["finding"], count=1)}
        if wrong["finding"] != i["finding"]:
            assert ins.counts_not_reproduced(wrong), i["id"]


def test_the_build_stops_if_a_sentence_states_a_count_that_is_not_in_its_records(monkeypatch):
    monkeypatch.setitem(ins.TEMPLATES, "change.raises", "{scope}: {a} tracked startups raised, {dir} from {b}, out of 5,000 tracked.")
    with pytest.raises(ValueError, match="5000"):
        ins.run_engine(stub(), [cand(rows(80), rows(40))])


def test_dollars_dates_percentages_and_names_are_not_read_as_counts():
    rec = {"finding": "8VC Capital leads 3 rounds of 2 startups worth $1.2B (51%) in the 24 months to June 1, 2026, 4.0 times the 2021 figure, and 9 in 10 lasted 35 months.",
           "filled": {}, "ranking": [{"names": ["8VC Capital"]}],
           "sides": {"a": {"rows": [["r1", "c1", None, None], ["r2", "c1", None, None], ["r3", "c2", None, None]]}, "b": None, "also": {}}}
    assert ins.counts_not_reproduced(rec) == []
    assert ins.counts_not_reproduced({**rec, "finding": rec["finding"].replace("3 rounds", "7 rounds")}) == [7]


# ---- the loader, on a made-up database ----------------------------------------------------------------------------------
def made_up_database():
    duckdb = pytest.importorskip("duckdb")
    con = duckdb.connect(":memory:")
    for schema in ("analytics", "clean", "raw"):
        con.execute(f"CREATE SCHEMA {schema}")
    con.execute("""CREATE TABLE analytics.company AS SELECT * FROM (VALUES
        ('mapped', 'Mapped Made-Up', 'austin', ['ai-software'], 'CONFIRMED', 'active', 0.0, 2e6, 0, 1, false, true, 30.2),
        ('unmapped', 'Unmapped Made-Up', NULL, ['space'], 'LIKELY', 'active', 0.0, 3e6, 0, 1, false, true, NULL),
        ('untracked', 'Untracked Made-Up', 'austin', ['space'], 'LIKELY', 'active', 0.0, 3e6, 0, 1, false, false, 30.2))
        t(company_id, name, metro, industries, label, status, equity_total, grant_total, n_rounds, n_grants, moved_out, tracked, lat)""")
    con.execute("""CREATE TABLE analytics.round AS SELECT * FROM (VALUES
        ('mapped:r1', 'mapped', DATE '2026-05-01', 1e9, 'equity', NULL, '[{"type": "round", "source_url": "u"}]', '["news:1", "formd:1"]', true, true))
        t(round_id, company_id, date, amount, amount_kind, stage, sources, event_ids, has_formd, has_announcement)""")
    con.execute("""CREATE TABLE clean.event AS SELECT * FROM (VALUES
        ('news:1', 'round', 'm1', 'equity', DATE '2026-05-01', 1e9, 'u', '{"notes": "month only. 775M primary plus 225M secondary purchase"}'),
        ('formd:1', 'formd', 'm2', 'equity', DATE '2026-05-12', 775e6, 'u', '{"filed": "2026-05-20", "history": [["2026-05-20", 775000000]]}'))
        t(event_id, type, mention_id, amount_kind, event_date, amount, source_url, detail)""")
    con.execute("CREATE TABLE analytics.entity_map AS SELECT * FROM (VALUES ('m1', 'mapped'), ('m2', 'mapped')) t(mention_id, entity_id)")
    con.execute("CREATE TABLE clean.mention AS SELECT DATE '2026-12-28' AS retrieved_at")
    con.execute("CREATE TABLE analytics.participation (investor_id VARCHAR, company_id VARCHAR, relation VARCHAR, round_id VARCHAR, date DATE)")
    con.execute("CREATE TABLE analytics.investor (investor_id VARCHAR, name VARCHAR, region VARCHAR, tx_based BOOLEAN, type VARCHAR)")
    con.execute("CREATE TABLE analytics.grant (grant_id VARCHAR, company_id VARCHAR, date DATE, amount DOUBLE, source VARCHAR, subtype VARCHAR, source_url VARCHAR)")
    con.execute("""CREATE TABLE analytics.fund AS SELECT * FROM (VALUES
        ('9001', 'Alder Fund LP', 'Austin', 'austin', DATE '2026-01-10', 0, NULL, 'u'), ('9001', 'Alder Fund LP', 'Austin', 'austin', DATE '2026-06-10', 5000000, NULL, 'u'),
        ('9002', 'Birch Fund LP', 'Austin', 'austin', DATE '2026-02-01', 0, NULL, 'u')) t(cik, name, city, metro, date, amount, target, source_url)""")
    con.execute("""CREATE TABLE raw.formd AS SELECT * FROM (VALUES
        ('9001', 'Pat  Example|Sam Sample', 'Venture Capital Fund', 'TX', DATE '2026-01-10'), ('9002', 'PAT EXAMPLE', 'Venture Capital Fund', 'TX', DATE '2026-09-30'))
        t(cik, people, fund_type, state, filing_date)""")
    return con


def test_a_source_that_gives_only_a_year_does_not_blur_the_exact_day_another_gives():
    con = made_up_database()
    con.execute("""INSERT INTO analytics.round VALUES
        ('mapped:r2', 'mapped', DATE '2022-03-02', 17e6, 'equity', NULL, '[{"type": "round", "source_url": "u"}]', '["news:2", "news:3"]', false, true),
        ('mapped:r3', 'mapped', DATE '2021-01-01', 2e6, 'equity', NULL, '[{"type": "round", "source_url": "u"}]', '["news:4"]', false, true)""")
    con.execute("""INSERT INTO clean.event VALUES
        ('news:2', 'round', 'm1', 'equity', NULL, 17e6, 'u', '{"notes": "year only: 2022"}'),
        ('news:3', 'round', 'm1', 'equity', DATE '2022-03-02', 17e6, 'u', '{"notes": ""}'),
        ('news:4', 'round', 'm1', 'equity', DATE '2021-01-01', 2e6, 'u', '{"notes": "year only"}')""")
    got = {r["id"]: r["precision"] for r in ins.load(con).rounds}
    assert got == {"mapped:r1": "month", "mapped:r2": "day", "mapped:r3": "year"}


def test_the_loader_keeps_a_startup_without_coordinates_and_counts_each_fund_once():
    data = ins.load(made_up_database())
    assert set(data.companies) == {"mapped", "unmapped"} and not data.companies["unmapped"]["on_map"] and data.companies["mapped"]["on_map"]
    assert [(f["cik"], f["date"], f["amount"]) for f in data.funds] == [("9001", date(2026, 1, 10), 5000000), ("9002", date(2026, 2, 1), 0)]
    assert data.funds[0]["people"] == {"pat example", "sam sample"} and data.funds[0]["manager"] == data.funds[1]["manager"]      # one manager: they share a signer
    r = data.rounds[0]
    assert (r["precision"], r["secondary"], r["amount"], r["formd_amount"], r["formd_date"]) == ("month", True, 1e9, 775e6, date(2026, 5, 12))
    i, _ = fact(data, "awards.list.texas")
    assert i["finding"].startswith("1 tracked Texas startups hold") and i["records"]["companies"] == ["unmapped"]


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


def a_fund(i, name, people, on=date(2025, 1, 1), metro="austin", amount=1e6):
    return {"cik": str(i), "name": name, "city": "Austin", "metro": metro, "date": on + timedelta(days=i % 300), "amount": amount, "target": None, "url": "u",
            "people": frozenset(people)}


def test_fund_managers_first_filing_is_marked_once():
    funds = [a_fund(0, "Made-Up Ventures I LP", ["pat example"]), a_fund(1, "Made-Up Ventures II LP", ["pat example", "sam sample"]),
             a_fund(2, "Other Invented Fund LP", ["lee nobody"]), a_fund(3, "Deal A, a series of Unrelated Master LLC", ["sam sample"])]
    data = stub(funds=funds)
    assert [f["first"] for f in data.funds] == [True, False, True, False]
    assert [f["first"] for f in ins.shuffled(data, "period", 1).funds if f["cik"] in "02"] == [True, True]


def test_one_person_behind_seven_fund_names_is_one_manager():
    """The first word of a fund's name is not a manager. Seven funds under seven names signed by one person are one manager;
    two funds that share a first word but no person are two."""
    seven = [a_fund(i, f"{w} Fund LP", ["pat example"]) for i, w in enumerate(["Alder", "Birch", "Cedar", "Dogwood", "Elm", "Fir", "Ginkgo"])]
    namesakes = [a_fund(7, "Texas Seed Fund LP", ["lee nobody"]), a_fund(8, "Texas Growth Partners LP", ["kim invented"])]
    key, shared = ins.fund_managers(seven + namesakes)
    assert len({key[f["cik"]] for f in seven}) == 1 and key["7"] != key["8"] and not shared
    assert len({ins.fund_family_key(f["name"]) for f in seven}) == 7 and len({ins.fund_family_key(f["name"]) for f in namesakes}) == 1


def test_managers_are_joined_along_a_chain_of_shared_people():
    funds = [a_fund(0, "Alder I LP", ["pat example"]), a_fund(1, "Alder II LP", ["pat example", "sam sample"]), a_fund(2, "Birch LP", ["sam sample", "lee nobody"]),
             a_fund(3, "Cedar LP", ["kim invented"])]
    key, _ = ins.fund_managers(funds)
    assert key["0"] == key["1"] == key["2"] != key["3"] and all(re.fullmatch(r"m\d+", k) for k in key.values())


def administrator(n, start=100, on=date(2026, 1, 1)):
    """n unrelated single-deal vehicles, each under its own name with its own sponsor, all signed by one fund administrator."""
    return [a_fund(start + i, f"Vehicle{i} SPV LLC", ["admin co llc", f"sponsor {i}"], on=on) for i in range(n)]


def test_an_administrator_who_signs_for_many_unrelated_funds_joins_nothing():
    funds = administrator(40) + [a_fund(0, "Alder I LP", ["pat example"]), a_fund(1, "Alder II LP", ["pat example"])]
    key, shared = ins.fund_managers(funds)
    assert shared == {"admin co llc": 40} and len({key[str(100 + i)] for i in range(40)}) == 40 and key["0"] == key["1"]
    at_the_cap = administrator(ins.SHARED_FILER_CAP)                          # ten names is still a manager with many funds
    key, shared = ins.fund_managers(at_the_cap)
    assert not shared and len(set(key.values())) == 1
    data = stub(funds=funds)
    assert sum(f["shared_filer"] for f in data.funds) == 40 and not [f for f in data.funds if f["shared_filer"] and f["cik"] in "01"]


def new_managers(funds):
    data = stub(funds=funds)
    c = next(c for c in ins.funds_family(data) if c.id == "funds.new_managers.texas.texas.12m")
    res = ins.run_engine(data, [c])
    return (res["insights"] or [None])[0], (res["rejected"] or [None])[0]


def test_a_fund_finding_must_hold_without_the_largest_shared_filer():
    """70 new managers against 30 looks like a jump. 40 of the 70 are vehicles one administrator filed for. Without them it
    is 30 against 30, so the finding fails the one-company gate."""
    real_now = [a_fund(i, f"Now{i} Ventures LP", [f"founder {i}"], on=date(2025, 11, 1)) for i in range(30)]
    real_then = [a_fund(50 + i, f"Then{i} Ventures LP", [f"partner {i}"], on=date(2024, 11, 1)) for i in range(30)]
    ok, no = new_managers(real_now + real_then + administrator(40, on=date(2025, 11, 1)))
    assert ok is None and "one_company" in no["failed_gates"].split("|") and "shared filer" in no["reason"]
    more_now = [a_fund(300 + i, f"Also{i} Ventures LP", [f"principal {i}"], on=date(2025, 11, 1)) for i in range(40)]
    # the same jump made by 70 real managers; three vehicles that share a signer are one more manager, not three
    ok, no = new_managers(real_now + real_then + more_now + administrator(3, on=date(2025, 11, 1)))
    assert no is None and ok["tests"]["one_company"]["status"] == "pass" and ok["finding"].startswith("71 Texas fund managers")
    assert "officers and directors" in ok["finding"]


def test_no_signers_name_is_published():
    funds = [a_fund(i, f"Now{i} Ventures LP", ["zebediah quuxworth"], on=date(2026, 3, 1), amount=(0 if i < 4 else 2e6)) for i in range(6)]
    data = stub(funds=funds)
    res = ins.run_engine(data, ins.funds_family(data) + [c for c in ins.fact_families(data) if c.family == "funds"])
    out = json.dumps({"i": res["insights"], "r": res["rejected"], "l": ins._lookup(data, res["insights"])}, default=str).lower()
    assert "zebediah" not in out and "quuxworth" not in out and res["insights"]


def test_funds_are_counted_once_and_the_sentence_claims_no_managers():
    filings = [{"cik": "1", "name": "Alder Fund LP", "city": "Austin", "metro": "austin", "date": date(2026, 1, 10), "amount": 0, "target": None, "url": "u"},
               {"cik": "1", "name": "Alder Fund LP", "city": "Austin", "metro": "austin", "date": date(2026, 6, 10), "amount": 5e6, "target": None, "url": "u"},
               {"cik": "2", "name": "Birch SPV LLC", "city": "Austin", "metro": "austin", "date": date(2026, 2, 1), "amount": 0, "target": None, "url": "u"},
               {"cik": "3", "name": "Cedar SPV LLC", "city": "Austin", "metro": "austin", "date": date(2026, 2, 2), "amount": 1e6, "target": None, "url": "u"}]
    funds = ins.funds_once(filings, {"1": {"pat example"}})
    assert [f["cik"] for f in funds] == ["1", "2", "3"] and funds[0]["date"] == date(2026, 1, 10) and funds[0]["amount"] == 5e6      # the running total, not a sum
    data = stub(funds=funds)
    i = ins.run_engine(data, [c for c in ins.fact_families(data) if c.id == "funds.filed.texas.12m"])["insights"][0]
    assert i["finding"].startswith("3 Texas funds and single-deal vehicles") and "1 of them had reported nothing sold; the others had reported $6M in all" in i["finding"]
    assert "0 had filed a Form D before without ticking venture capital" in i["finding"]
    assert i["headline"] == "3 Texas funds and deal vehicles first filed as venture funds in 12 months; 1 sold $0."
    funds[1]["filed_before"] = True
    again = ins.run_engine(data, [c for c in ins.fact_families(data) if c.id == "funds.filed.texas.12m"])["insights"][0]
    assert "1 had filed a Form D before without ticking venture capital" in again["finding"] and not ins.counts_not_reproduced(again)
    assert "manager" not in i["finding"] and i["records"]["funds"] == ["1", "2", "3"]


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
    same_build = len(known) == d["built_on"]["startups_in_core"]       # core.json may be left from an older build; then ids cannot be compared
    for i in d["insights"]:
        assert all(g["status"] != "fail" for g in i["tests"].values()) and set(i["tests"]) == set(d["gates"]), i["id"]
        assert set(i["alternatives"]) <= set(d["alternatives"]) and i["finding"] and i["sources"], i["id"]
        assert (i["kind"] == "single_fact") == (i["label"] == "Single fact") and "all startups" not in i["finding"].lower()
        for kind in ("companies", "rounds", "investors", "funds"):
            assert set(i["records"][kind]) <= set(look[kind]), (i["id"], kind)
        assert not same_build or set(i["records"]["companies"]) <= known | set(look["companies_not_in_core"]), i["id"]
        assert not ins.counts_not_reproduced(i), i["id"]
        if i["kind"] == "comparison":
            e = i["effect"]
            assert e["p_adjusted"] <= d["thresholds"]["false_discovery_rate"] and min(i["sample"].values()) >= d["thresholds"]["min_records_each_side"]
            assert not (e["low"] <= (0 if e["unit"] == "percentage_points" else 1) <= e["high"]), i["id"]
    rejected = (config.ROOT / "ops" / "insights" / "rejected.csv").read_text().strip().splitlines()
    assert len(rejected) - 1 == c["rejected"]
    if not same_build:
        pytest.skip(f"core.json holds {len(known)} startups and insights.json was built on {d['built_on']['startups_in_core']}: run build-db, then this test also checks every id")


# ---- headlines, terms and order ----------------------------------------------------------------------------------------
def a_fact(cid, family="test", template="awards.list", name="Acme Made-Up Robotics", **kw):
    return Candidate(id=cid, family=family, audience=["vc"], question="?", template=template, kind="fact", scope=TEXAS, window={},
                     measure=lambda v: Measure(Side("startups", [("acme", "acme", 3e6, None)]), extra={"with_awards": 4, "lists": {"left_out_moved_sold_public_or_closed": []}}),
                     sources=["awards"], alternatives=["untracked_equity"], record_type="companies",
                     fact_gates=lambda m: {"size": ("not_applicable", "-"), "noise": ("not_applicable", "-"), "one_company": ("not_applicable", "-"),
                                           "collecting": ("disclosed", "-"), "time": ("not_applicable", "-"), "corrections": ("pass", "-")}, **kw)


def test_every_template_has_a_headline_and_every_term_is_fifteen_words_or_fewer():
    assert set(ins.HEADLINES) == set(ins.TEMPLATES)
    for term, (pattern, plain) in ins.TERMS.items():
        assert len(plain.split()) <= 15, term
        re.compile(pattern)


def test_a_headline_is_short_has_no_brackets_and_carries_the_terms_it_uses():
    shipped, _, _ = run_one(cand(rows(100, flagged=60), rows(100, flagged=30, prefix="e"), "proportion", cid="t.share"))
    assert len(shipped["headline"]) <= 90 and not re.search(r"[()\[\]]", shipped["headline"])
    assert shipped["headline"] == "$1M+ award winners with no equity round seen: 60% in Texas, 30% in the rest of Texas."
    assert set(shipped["terms"]) == {"public awards", "tracked", "equity"}
    assert "Form D" in ins.terms_for("A raise reported on SEC Form D.") and "lead" not in ins.terms_for("A misleading word.")


def test_a_headline_falls_back_when_a_name_is_too_long_and_the_build_stops_when_nothing_fits():
    v = {"who": "A Very Long Made-Up Investor Name That Goes On And On And On Capital Partners", "each": "6", "with_lead": "178"}
    assert ins.headline_for("syndicates.leads", v) == "One investor leads 6 of the 178 Texas rounds in 24 months where we found a named lead."
    assert ins.headline_for("syndicates.leads", {**v, "who": "Made-Up Capital"}) == "Made-Up Capital leads 6 of the 178 Texas rounds in 24 months where we found a named lead."
    with pytest.raises(ValueError, match="no headline"):
        ins.headline_for("awards.list", {"n": "9" * 40})


def test_a_count_in_a_headline_must_be_in_the_records_too(monkeypatch):
    monkeypatch.setitem(ins.HEADLINES, "change.raises", ["{scope}: {a} startups raised on Form D, among 5,000 tracked."])
    with pytest.raises(ValueError, match="5000"):
        ins.run_engine(stub(), [cand(rows(80), rows(40))])


def test_a_single_facts_headline_may_not_sound_like_a_comparison(monkeypatch):
    monkeypatch.setitem(ins.HEADLINES, "awards.list", ["{n} Texas startup holds more in public awards than any other."])
    with pytest.raises(ValueError, match="comparison"):
        ins.run_engine(stub(companies={"acme": {"name": "Acme Made-Up Robotics"}}), [a_fact("t.fact")])
    assert not ins.COMPARISON_WORDS.search("261 Texas startups hold $1M or more in public awards.".replace(" or more", ""))


def test_rank_puts_comparisons_first_then_named_facts_then_new_families_and_caps_a_family_in_the_first_six():
    comps = {"acme": {"name": "Acme Made-Up Robotics"}}
    named = [a_fact(f"t.named{i}", family="old") for i in range(4)]                       # four facts of one family that name a startup
    new = a_fact("t.new", family="fresh", template="funds.filed", since=ins.SECOND_SET)
    new = Candidate(**{**new.__dict__, "measure": lambda v: Measure(Side("funds", [("1", "m1", 2e6, False)]), extra={"sold": 2e6}), "record_type": "funds"})
    plain = a_fact("t.plain", family="plain", template="funds.filed")
    plain = Candidate(**{**plain.__dict__, "measure": new.measure, "record_type": "funds"})
    res = ins.run_engine(stub(companies=comps), [plain, new, *named, cand(rows(80), rows(40))])
    order = [(i["rank"], i["id"]) for i in res["insights"]]
    assert order == [(1, "t.one"), (2, "t.named0"), (3, "t.named1"), (4, "t.new"), (5, "t.plain"), (6, "t.named2"), (7, "t.named3")]


# ---- a sector tag may not be made by the thing measured --------------------------------------------------------------
def test_gate_4_stops_a_sector_difference_that_exists_only_because_form_d_made_the_tag():
    sector = {"type": "sector", "key": "health-bio", "name": "Health & bio"}

    def measure(view):          # with the published tags the sector differs; with tags made without Form D it does not
        if view.blind_sector:
            return Measure(Side("Health & bio", rows(100, flagged=50)), Side("the rest of Texas", rows(100, flagged=50, prefix="e")))
        return Measure(Side("Health & bio", rows(100, flagged=20)), Side("the rest of Texas", rows(100, flagged=60, prefix="e")))
    made = cand(None, None, "proportion", cid="t.made", measure=measure, scope=sector, blind_sector=True)
    shipped, rejected, _ = run_one(made)
    assert shipped is None and rejected["stopped_by"] == "collecting" and "without the Form D industry group" in rejected["reason"]
    real = cand(rows(100, flagged=20), rows(100, flagged=60, prefix="e"), "proportion", cid="t.real", scope=sector, blind_sector=True)
    shipped, _, _ = run_one(real)
    assert shipped and shipped["tests"]["collecting"]["numbers"]["effect_blind_sector"] == pytest.approx(-40)


def test_scope_uses_the_blind_tag_only_when_the_view_asks():
    co = {"sector": "health-bio", "sector_blind": "other", "metro": "austin"}
    sector = {"type": "sector", "key": "health-bio"}
    assert ins.in_scope(co, sector) and ins.in_scope(co, sector, View()) and not ins.in_scope(co, sector, View(blind_sector=True))
    assert ins.in_scope(co, {"type": "metro", "key": "austin"}, View(blind_sector=True))


def blind_database(shown_tag):
    con = made_up_database()
    con.execute("DROP TABLE clean.mention")
    con.execute("DROP TABLE analytics.entity_map")
    con.execute("""CREATE TABLE clean.mention AS SELECT * FROM (VALUES
        ('m1', 'news', 'A made-up company.', NULL, DATE '2026-12-28'), ('m2', 'formd', NULL, NULL, DATE '2026-12-28'), ('m3', 'news', 'Another made-up company.', NULL, DATE '2026-12-28'))
        t(mention_id, family, description, sector_hint, retrieved_at)""")
    con.execute("""CREATE TABLE analytics.entity_map AS SELECT * FROM (VALUES ('m1', 'mapped', 'company', 'Mapped Made-Up'), ('m2', 'mapped', 'company', 'Mapped Made-Up'),
        ('m3', 'unmapped', 'company', 'Unmapped Made-Up')) t(mention_id, entity_id, kind, display_name)""")
    con.execute("""UPDATE clean.event SET detail = '{"filed": "2026-05-20", "history": [["2026-05-20", 775000000]], "industry_group": "Biotechnology"}' WHERE event_id = 'formd:1'""")
    con.execute(f"UPDATE analytics.company SET industries = ['{shown_tag}'] WHERE company_id = 'mapped'")
    con.execute("UPDATE analytics.company SET industries = ['other'] WHERE company_id = 'unmapped'")
    return con


def test_the_loader_rebuilds_each_tag_and_gives_the_one_made_without_form_d():
    data = ins.load(blind_database("health-bio"))            # health-bio only because its Form D says Biotechnology
    assert data.companies["mapped"]["sector"] == "health-bio" and data.companies["mapped"]["sector_blind"] == "other"
    assert data.companies["unmapped"]["sector_blind"] == "other"


def test_the_loader_stops_when_it_cannot_rebuild_a_published_tag():
    with pytest.raises(ValueError, match="could not be rebuilt"):
        ins.load(blind_database("space"))
