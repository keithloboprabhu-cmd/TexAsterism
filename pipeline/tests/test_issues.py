"""The weekly issue: what a week holds, that a set issue never changes, and that what changed since is said. Made-up records."""
import copy
import json
from collections import Counter
from datetime import date, timedelta

import pytest

from wildcatter import config, issues as I

MON = date(2026, 3, 9)                                  # covers 2 to 8 March 2026


def rnd(co, when, amount=1e6, kind="equity", exact="day", url=None, **k):
    return {"co": co, "name": co.title(), "city": "Austin", "ind": "fintech", "date": when, "amount": amount, "kind": kind, "stage": "",
            "lead": [], "inv": [], "src": [["news", url or f"https://x.test/{co}/{when}", amount]], "exact": exact, **k}


def world(rounds, exits=(), funds=(), awards=(), as_of="2026-03-10", years=None):
    cos = sorted({r["co"] for r in rounds})
    return {"as_of": as_of, "formd_through": "2026-03-01", "companies": {c: c.title() for c in cos}, "investors": {"v": "V Capital"}, "rounds": list(rounds), "exits": list(exits),
            "funds": list(funds), "awards": list(awards), "first": I.first_seen(rounds, awards, exits, years or {c: 2026 for c in cos})}


def test_an_issue_covers_monday_to_sunday_before_it():
    assert I.covers(MON) == (date(2026, 3, 2), date(2026, 3, 8))
    assert I.newest("2026-03-09") == MON and I.newest("2026-03-15") == MON and I.newest("2026-03-16") == MON + I.WEEK
    F = world([rnd("a", "2026-03-01"), rnd("b", "2026-03-02", 5e6), rnd("c", "2026-03-08", 9e6), rnd("d", "2026-03-09")])
    assert [r["co"] for r in I.week(F, MON)["rounds"]] == ["c", "b"]


def test_a_round_known_only_to_its_month_is_in_no_week():
    F = world([rnd("a", "2026-03-02", exact="month"), rnd("b", "2026-03-02", exact="year"), rnd("c", "2026-03-02")])
    assert [r["co"] for r in I.week(F, MON)["rounds"]] == ["c"]


def test_first_seen_needs_nothing_earlier():
    rounds = [rnd("new", "2026-03-03"), rnd("old", "2020-01-05"), rnd("old", "2026-03-03"), rnd("known", "2026-03-03"), rnd("sold", "2026-03-03")]
    F = world(rounds, exits=[{**rnd("sold", "2026-02-01"), "type": "acquired", "label": "Acquired"}], years={"new": 2026, "old": 2020, "known": 2019, "sold": 2026})
    assert [r["co"] for r in I.week(F, MON)["first"]] == ["new"]


def test_a_quiet_week_is_below_the_lower_quarter_of_the_year_before():
    busy = [rnd(f"c{k}{j}", (date(2026, 3, 3) - timedelta(days=7 * k)).isoformat()) for k in range(1, 53) for j in range(3)]
    assert I.quiet(world(busy), MON)
    assert not I.quiet(world(busy + [rnd(f"n{j}", "2026-03-03") for j in range(3)]), MON)
    assert I.quiet(world(busy + [rnd(f"n{j}", "2026-03-03", kind="debt") for j in range(3)]), MON)      # loans are not raises


def test_a_set_issue_is_never_rewritten(tmp_path):
    issues = {}
    assert I.set_issues(world([rnd("a", "2026-03-03", 1e6)]), issues, back_from=date(2026, 2, 23)) == ["2026-02-23", "2026-03-02", "2026-03-09"]
    I.save(issues, tmp_path)
    before = {p.name: p.read_text() for p in tmp_path.glob("*.json")}
    again = I.load(tmp_path)
    assert I.set_issues(world([rnd("a", "2026-03-03", 7e6), rnd("b", "2026-03-04")]), again, back_from=date(2026, 2, 23)) == []
    I.save(again, tmp_path)
    assert {p.name: p.read_text() for p in tmp_path.glob("*.json")} == before
    assert [again[k]["back"] for k in sorted(again)] == [True, True, False]


def test_what_changed_since_is_said_once_each():
    F = world([rnd("same", "2026-03-03"), rnd("sum", "2026-03-03", 1e6), rnd("kind", "2026-03-03", 2e6), rnd("gone", "2026-03-04"), rnd("day", "2026-03-04", 3e6)])
    issue = I.compose(F, MON, False, {})
    assert I.since(issue, F) == []
    G = world([rnd("same", "2026-03-03"), rnd("sum", "2026-03-03", 4e6), rnd("kind", "2026-03-03", 2e6, "undisclosed"), rnd("day", "2026-02-20", 3e6), rnd("late", "2026-03-05")])
    got = {(d["old"] or d["new"])["co"]: d["how"] for d in I.since(issue, G) if d["what"] == "rounds"}
    assert got == {"sum": ["amount"], "kind": ["kind"], "gone": ["gone"], "day": ["date"], "late": ["added"]}


def test_the_record_is_compared_round_by_round():
    A = I.state(world([rnd("a", "2024-01-05", 2e6), rnd("b", "2024-02-05", 3e6), rnd("b", "2024-06-05", 3.1e6), rnd("twin", "2024-03-05", 4e6), rnd("out", "2024-04-05", 5e6)]), 3)
    B = I.state(world([rnd("a", "2024-01-05", 2.5e6), rnd("b", "2024-02-05", 3e6), rnd("one", "2024-03-05", 4e6, url="https://x.test/twin/2024-03-05"), rnd("came", "2024-04-05", 6e6)]), 4)
    ch = I.changes(A, B, {"Out": "a bank"}, {("b", "https://x.test/b/2024-06-05"): "2024-02-05"})
    assert {(r[0], r[2]) for r in ch["rounds"]} == {("a", "amount"), ("b", "joined"), ("one", "moved"), ("out", "left"), ("came", "came")}
    assert {(s[0], s[2]) for s in ch["startups"]} == {("came", "added"), ("one", "renamed"), ("twin", "renamed"), ("out", "gone")}
    assert next(s for s in ch["startups"] if s[0] == "out")[3] == "a bank"
    assert ch["after"]["equity"] - ch["before"]["equity"] == 0.5e6 - 3.1e6 - 5e6 + 6e6
    d = I.digest(ch)
    assert [r[0] for r in d["largest"]] == ["b", "a"] and d["rounds"]["joined"] == 1


def test_a_finding_is_not_repeated_until_each_has_run():
    ins = {"insights": [{"id": k, "headline": k, "finding": k, "record_type": "companies", "sides": {"a": {"label": "", "rows": [["c", "c", 1, None]]}}} for k in "xyz"]}
    issues, said = {}, []
    for n in range(4):
        k = (MON + I.WEEK * n).isoformat()
        issues[k] = {"finding": I.finding(ins, issues)}
        said.append(issues[k]["finding"]["id"])
    assert said == ["x", "y", "z", "x"]


SET = I.load()


@pytest.mark.skipif(not SET, reason="no issue has been set")
def test_the_issues_that_were_set_hold_their_own_week_and_a_source_for_all():
    days = sorted(SET)
    assert all(date.fromisoformat(b) - date.fromisoformat(a) == I.WEEK for a, b in zip(days, days[1:])), "a week is missing"
    for k, i in SET.items():
        assert date.fromisoformat(k).weekday() == 0 and (i["from"], i["to"]) == tuple(d.isoformat() for d in I.covers(date.fromisoformat(k)))
        for kind in I.KINDS:
            for r in i[kind]:
                assert i["from"] <= r["date"] <= i["to"] and r["src"] and all(s[1].startswith("http") for s in r["src"]), (k, r)


@pytest.mark.skipif(not (config.SITE_DATA / "issues" / "index.json").exists(), reason="site data not built")
def test_the_site_counts_each_week_as_core_json_does():
    """Counted again from core.json. A round known only to its month is in core.json and in no issue, so no week may hold more."""
    core = json.loads((config.SITE_DATA / "core.json").read_text())
    cos = [dict(zip(core["companies"]["cols"], r)) for r in core["companies"]["rows"]]
    have = Counter((cos[r[0]]["id"], r[1], r[2], r[3]) for r in core["rounds"]["rows"])
    index = json.loads((config.SITE_DATA / "issues" / "index.json").read_text())
    for y in {r[0][:4] for r in index["rows"]}:
        d = json.loads((config.SITE_DATA / "issues" / f"{y}.json").read_text())
        for i in d["issues"]:
            assert {k: v for k, v in i.items() if k != "since"} == SET[i["issue"]], "the site shows an issue that differs from the one that was set"
            now = copy.deepcopy(i["rounds"])
            for c in i["since"]:
                if c["what"] == "rounds" and c["old"]:
                    now.remove(c["old"])
                if c["what"] == "rounds" and c["new"]:
                    now.append(c["new"])
            for r in now:
                assert have[(r["co"], r["date"], r["amount"], r["kind"])], (i["issue"], r["co"])
