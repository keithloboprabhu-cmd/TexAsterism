"""The second set of questions for the insight engine (method version 2.0).

Each family joins records from more than one source and follows them forward for a fixed time. The definitions were
written in DECISIONS.md (106 to 119) before any number was computed, and changed after an independent recount (121 to
129). Every candidate here goes through the same gates, in `insights.run_engine`, as the first set. Nothing here changes
a gate or a threshold.

  again        after a first Form D raise, the share that reported another within 24 months
  gaps         how long between Form D raises, and who sits between the median and the nine-in-ten mark now
  awardraise   first-time public award winners that later raised on Form D, and who is named in those rounds
  programs     after a cohort of a Texas-based program, the share with a Form D raise in the two calendar years after
  quietmoney   startups that raised on Form D and that we found no funding announcement for (counted, no dollars)
  notexas      rounds naming no Texas-based investor, where every named investor's headquarters is known
  beside       which Texas-based investors are beside an out-of-state investor on its first tracked Texas deal
  followon     what follows the first round of a startup that names a Texas-based investor
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import timedelta
from statistics import median

from . import insights as ins
from .insights import (FAIL, MIN_N, NA, PAIR_MIN, PASS, SAID, Candidate, Measure, Side, _alts, day, in_scope, latest_possible, months_before,
                       named_share, new_in_year, num, pct, placed, pool, rest_of, scopes, usd)

SINCE = "2.0"
FOLLOW_MONTHS = 24            # one follow-up length for every question, fixed before anything was computed
FOLLOW_YEARS = 2              # the same where a date is known only to the year: the two calendar years after
COHORT_FROM = 2015            # where headline coverage starts
AGAIN_COHORT_MONTHS = 84      # first raises more than 24 and at most 84 months before the Form D extract ends
SEPARATE_RAISE_DAYS = 30      # two filings closer than this are not two raises (the quiet list's floor)
GAP_CAP_MONTHS = ins.QUIET_CAP_MONTHS
ROUND_KINDS = ("equity", "undisclosed", "mixed")      # what "a tracked round" means wherever a later round is looked for
TEXAS = {"type": "texas", "key": "texas", "name": "Texas"}
DAYS_PER_MONTH = 30.44

ins.ALTERNATIVES.update({
    "selection": "Programs choose whom to admit and startups choose where to apply, so a difference can reflect who went in, not what happened there.",
    "list_survivors": "Program lists are as published. An alumni page can leave out startups that closed, which would raise the share that went on to raise.",
    "never_again": "These marks come from startups that did raise again within five years. A startup that never raised again has no gap and is not in them.",
    "unannounced": "A raise with no announcement here may have been announced in a source that was not read.",
    "hq_known": "Rounds naming an investor with no known headquarters are left out, and they may differ from the rounds that are kept.",
    "year_only": "Award and cohort dates are used to the year, so 'after' means in a later calendar year and a raise in the same year is not counted.",
    "sold_means": "The amount a Form D reports sold can include notes converted to shares or shares exchanged in a merger, so not all of it need be new cash.",
    "public_unseen": "A company that went public or was sold with no report read here still counts as a startup, and such companies file Form D too.",
    "later_moved": "Startups that later moved away, were sold, went public or closed are counted, since the question is what followed the starting point.",
    "later_round_unseen": "A later round counts only if Form D or a collected announcement shows it, so some first cheques were followed by rounds not seen here.",
})

ins.TEMPLATES.update({
    "again.share": "{scope}: {pa} of tracked startups whose first Form D equity raise was first sold from {from_} to {to} reported another within 24 months ({xa} of {na}), against {pb} in {rest} ({xb} of {nb}).",
    "again.fact": "{x} of {n} tracked Texas startups whose first Form D equity raise was first sold from {from_} to {to} reported another Form D raise within 24 months ({p}). For those that did, the median wait was {med} months. A filing within 30 days of the first is read as the same raise, and a raise never filed on Form D is not seen.",
    "gaps.median": "{scope}: the median startup went {va} months between two Form D equity raises ({na} startups), against {vb} months in {rest} ({nb} startups). Each startup counts once, at the median of its own gaps; a gap starts at a raise before {horizon} and counts only if the next raise came within 60 months.",
    "gaps.fact": "Among {g} gaps between two Form D equity raises by {gs} tracked Texas startups, each starting before {horizon} and closing within 60 months, half closed within {med} months and 9 in 10 within {p90} months. Gaps of more than five years are not measured, and two filings less than 30 days apart are read as one raise. {n} startups that raised $1M or more in a single Form D filing, with no exit found and no later round in any source, are now between those two marks for their sector, as of {end}. Left out: {since} more with a later or undated round. The marks describe startups that did raise again; many never do.",
    "awardraise.share": "{scope}: {pa} of tracked startups whose first public award came in 2015 to {ymax}, and that had reported no Form D equity raise by the end of that year, reported one in the two calendar years after ({xa} of {na}), against {pb} in {rest} ({xb} of {nb}).",
    "awardraise.fact": "{x} of {n} tracked Texas startups whose first public award came in 2015 to {ymax}, and that had reported no Form D equity raise by the end of that year, reported one in the two calendar years after ({p}). Left out: {before} that had raised before the award year and {same} that raised in it, where the order cannot be known. Equity raised without a Form D is not seen.",
    "awardraise.investors": "{who} is named in rounds of {each} tracked startups that reported a Form D raise in the two calendar years after the year of their first public award, more than any other investor. {r} rounds of {s} such startups in those years name an investor, out of {x} startups; only {named} of tracked rounds (equity, mixed or of unstated kind) name an investor.",
    "awardraise.investors.tie": "{t} investors are each named in rounds of {each} tracked startups that reported a Form D raise in the two calendar years after the year of their first public award, and no investor has more: {who}. {r} rounds of {s} such startups in those years name an investor, out of {x} startups; only {named} of tracked rounds (equity, mixed or of unstated kind) name an investor.",
    "programs.share": "{scope}: {pa} of tracked startups in its {y0} to {y1} cohorts reported a Form D equity raise in the two calendar years after their cohort year ({xa} of {na}), against {pb} for startups in other Texas {type} programs' cohorts of the same years ({xb} of {nb}).",
    "programs.fact": "{x} of {n} tracked startups listed in a dated cohort of {k} Texas-based programs from 2015 to {ymax} reported a Form D equity raise in the two calendar years after their first cohort year ({p}). Left out: {away} programs recorded as based in another state and {nobase} with no recorded base. Program lists are as published and can leave out startups that closed; cohorts listed without a year are not used.",
    "quietmoney.fact": "{n} tracked Texas startups reported {r} equity raises on SEC Form D in the 24 months to {end} that we found no funding announcement for, at any time, in any source we read. {pf} of the startups are on an investor's portfolio page. Left out: {o} more unannounced raises by startups that have an announced round at another time, and {gone} by startups a source shows moved away, were sold, went public or closed. News is read unevenly, so some of these raises were announced somewhere we did not read.",
    "notexas.share": "{scope}: {pa} of tracked rounds in the 24 months to {end} that name only investors with a known headquarters name no Texas-based investor ({xa} of {na}), against {pb} in {rest} ({xb} of {nb}).",
    "notexas.fact": "{x} of {n} tracked Texas rounds in the 24 months to {end} whose named investors all have a known headquarters name no Texas-based investor ({p}). Left out: {u} rounds naming an investor with no known headquarters, {ut} of which name a Texas-based investor, and {d} with no exact date. Only {named} of tracked rounds (equity, mixed or of unstated kind) name an investor, and news is read unevenly.",
    "beside.share": "{pa} of tracked rounds in {year} that name a first-time investor based outside Texas also name a Texas-based investor ({xa} of {na}), against {pb} of the year's other rounds that name an investor based outside Texas ({xb} of {nb}).",
    "beside.fact": "{r} tracked Texas rounds in {year} name an investor based outside Texas that appears in these records for the first time. {x} of them also name a Texas-based investor ({p}). {who} is in {each} of those rounds, the highest number for a Texas-based investor. First means first in these records, and only {named} of tracked rounds (equity, mixed or of unstated kind) name an investor.",
    "beside.fact.tie": "{r} tracked Texas rounds in {year} name an investor based outside Texas that appears in these records for the first time. {x} of them also name a Texas-based investor ({p}). {t} Texas-based investors are each in {each} of those rounds, and none is in more: {who}. First means first in these records, and only {named} of tracked rounds (equity, mixed or of unstated kind) name an investor.",
    "beside.fact.none": "{r} tracked Texas rounds in {year} name an investor based outside Texas that appears in these records for the first time. {x} of them also name a Texas-based investor ({p}). No Texas-based investor is in three or more of those rounds. First means first in these records, and only {named} of tracked rounds (equity, mixed or of unstated kind) name an investor.",
    "followon.investor": "{scope}: {pa} of its first cheques into tracked startups were followed by a later tracked round within 24 months ({xa} of {na}), against {pb} for first cheques by other Texas-based investors of the same type in the same years ({xb} of {nb}).",
    "followon.texas_vs": "{pa} of first cheques by Texas-based investors into tracked startups were followed by a later tracked round within 24 months ({xa} of {na}), against {pb} for investors based elsewhere ({xb} of {nb}).",
    "followon.fact": "{n} tracked startups have a round that names a Texas-based investor and can be followed for 24 months. {x} of them had another tracked round within 24 months of the earliest such round ({p}). Each startup is counted once. Not counted: {u} startups with a round naming an investor of unknown headquarters and none naming a Texas-based one. Only {named} of tracked rounds (equity, mixed or of unstated kind) name an investor, so an investor can have been in an earlier round, and later rounds can be missing.",
})

ins.HEADLINES.update({
    "again.share": ["{scope}: {pa} of first-time Form D raisers raised again within 24 months; {pb} {else_}.",
                    "{scope}: {pa} raised again within 24 months of a first Form D raise; {pb} {else_}.",
                        "{scope}: {pa} raised again on Form D within 24 months; {pb} {else_}.",
                    "{scope}: {pa} raised again within 24 months; {pb} {else_}."],
    "again.fact": ["{x} of {n} Texas startups reported a second Form D raise 1 to 24 months after their first.",
                   "{x} of {n} Texas startups had a second Form D raise 1 to 24 months after the first."],
    "gaps.median": ["{scope}: median gap between Form D raises {va} months, against {vb} months {else_}.",
                        "{scope}: median gap between Form D raises {va} months; {vb} {else_}.",
                        "{scope}: Form D raises a median {va} months apart; {vb} {else_}.",
                    "{scope}: median gap {va} months; {vb} {else_}."],
    "gaps.fact": ["Of repeat Form D raises by Texas startups within 5 years, 9 in 10 came within {p90} months."],
    "awardraise.share": ["{scope}: {pa} of first-time award winners raised on Form D in the next two years; {pb} {else_}.",
                         "{scope}: {pa} of new award winners raised on Form D in the next two years; {pb} {else_}.",
                         "{scope}: {pa} of new award winners then raised on Form D; {pb} {else_}.",
                         "{scope}: {pa} of new awardees raised on Form D; {pb} {else_}."],
    "awardraise.fact": ["{x} of {n} award winners with no earlier Form D raise reported one in the next two years.",
                        "{x} of {n} award winners with no prior Form D raise had one in the next two years."],
    "awardraise.investors": ["{who} is named in rounds of {each} startups that raised after a first public award.",
                             "One investor is named in rounds of {each} startups that raised after a first public award."],
    "awardraise.investors.tie": ["{t} investors are each named in rounds of {each} startups that raised after a first award."],
    "programs.share": ["{scope}: {pa} raised on Form D in the two years after their cohort; {pb} at its peers.",
                       "One program: {pa} raised on Form D in the two years after their cohort; {pb} at its peers."],
    "programs.fact": ["{x} of {n} startups in Texas-based programs raised on Form D in the next 2 calendar years.",
                      "{x} of {n} Texas program startups raised on Form D in the next 2 calendar years."],
    "quietmoney.fact": ["In 24 months, {n} Texas startups filed Form D raises that we found no announcement for."],
    "notexas.share": ["{scope}: {pa} of rounds with known investors name no Texas investor; {pb} {else_}.",
                        "{scope}: {pa} of known-investor rounds name no Texas investor; {pb} {else_}.",
                        "{scope}: no Texas investor in {pa} of fully known rounds; {pb} {else_}.",
                      "{scope}: no Texas investor in {pa} of rounds; {pb} {else_}."],
    "notexas.fact": ["{x} of {n} tracked Texas rounds with known investors name no Texas-based investor."],
    "beside.share": ["{pa} of rounds with a first-time outside investor name a Texas one; {pb} of other rounds."],
    "beside.fact": ["{x} of {r} rounds with a first-time out-of-state investor also name a Texas investor."],
    "beside.fact.tie": ["{x} of {r} rounds with a first-time out-of-state investor also name a Texas investor."],
    "beside.fact.none": ["{x} of {r} rounds with a first-time out-of-state investor also name a Texas investor."],
    "followon.investor": ["{scope}: {pa} of first cheques were followed within 24 months; {pb} for its peers.",
                          "One investor: {pa} of first cheques were followed within 24 months; {pb} for its peers."],
    "followon.texas_vs": ["{pa} of Texas investors' first cheques were followed within 24 months; {pb} for outsiders."],
    "followon.fact": ["After a first round naming a Texas investor, {x} of {n} startups had another in 24 months.",
                      "{x} of {n} startups had another round within 24 months of one naming a Texas investor."],
})

NO_COMPARE = (NA, "States a fact and claims no comparison.")
ENUMERATED = (NA, "A count of records, not an estimate from a sample, so there is no interval.")
UNEVEN_NEWS = "Rests on rounds that name their investors, which come from news read unevenly, and cannot be recomputed on Form D or another evenly collected source. A comparison in that position does not ship."
UNEVEN_LISTS = ("Rests on program lists, which are web pages read once and can leave out startups that closed, and cannot be recomputed on Form D or another evenly collected source. "
                "A comparison in that position does not ship.")
EVEN_AWARDS = "Computed on SEC Form D and public award records alone, both read in bulk the same way for every place."


def add_months(d, n: int):
    return months_before(d, -n)


def months(days: float) -> int:
    return round(days / DAYS_PER_MONTH)


def last_full_year(data) -> int:
    """The last calendar year the Form D extract covers to its end."""
    c = data.cutoff
    return c.year if (c.month, c.day) == (12, 31) else c.year - 1


def fact_gates(collecting, time, corrections=(PASS, "Counts startups and rounds, not dollars."), one=(NA, "A count of records; no total depends on one of them.")):
    return lambda m: {"size": NO_COMPARE, "noise": ENUMERATED, "one_company": one, "collecting": collecting, "time": time, "corrections": corrections}


def said_named(data):
    ns = named_share(data)
    return (SAID, f"Rests on the {pct(ns['share'] or 0)} of tracked rounds that name an investor, from news and portfolio pages read unevenly. The sentence says so.")


def known_hq(inv: dict | None) -> bool:
    return bool(inv) and (inv["tx"] or inv["region"] not in (None, "Unknown"))


def texan(inv: dict | None) -> bool:
    return bool(inv) and (inv["tx"] or inv["region"] == "Texas")


def offerings_by_company(data) -> dict:
    by = defaultdict(list)
    for o in data.offerings:
        by[o["company"]].append(o)
    return by


def raise_years(data) -> dict:
    """company -> the calendar years in which it first sold a Form D equity offering."""
    ys = defaultdict(set)
    for o in data.offerings:
        ys[o["company"]].add(o["date"].year)
    return ys


def top_named(count: dict, name) -> dict:
    """Who has the most, every tie counted; named only at PAIR_MIN or more, and in the sentence only up to NAME_UP_TO."""
    most = max((len(v) for v in count.values()), default=0)
    tied = sorted(k for k, v in count.items() if len(v) == most) if most >= PAIR_MIN else []
    ranked = sorted(((len(v), k) for k, v in count.items() if len(v) >= PAIR_MIN), key=lambda t: (-t[0], t[1]))[:10]
    return {"each": most, "tied": tied, "ranked": ranked}


# ---- again: a second Form D raise within 24 months of the first --------------------------------------------------------
def again_family(data) -> list[Candidate]:
    C = data.cutoff
    lo, hi = months_before(C, AGAIN_COHORT_MONTHS), months_before(C, FOLLOW_MONTHS)
    by_co = offerings_by_company(data)

    def cohort(view):
        cs, rows = pool(data, view), []
        for cid in sorted(by_co):
            first = next((o for o in by_co[cid] if o["first"]), None)
            if cid not in cs or first is None or not (lo < first["date"] <= hi):
                continue
            waits = sorted((o["date"] - first["date"]).days for o in by_co[cid]
                           if o["id"] != first["id"] and (o["date"] - first["date"]).days > SEPARATE_RAISE_DAYS and o["date"] <= add_months(first["date"], FOLLOW_MONTHS))
            rows.append((first["id"], cid, waits[0] if waits else None, bool(waits)))      # third value: days to the next raise
        return rows
    window = {"months": FOLLOW_MONTHS, "first_raises": [lo.isoformat(), hi.isoformat()], "through": C.isoformat()}
    span = dict(from_=day(lo + timedelta(days=1)), to=day(hi))
    out = []
    for sc in scopes(data)[1:]:
        def m(view, sc=sc):
            rows = cohort(view)
            return Measure(Side(sc["name"], [r for r in rows if in_scope(data.companies[r[1]], sc, view)]),
                           Side(rest_of(sc), [r for r in rows if not in_scope(data.companies[r[1]], sc, view)]))
        out.append(Candidate(id=f"again.share.{sc['type']}.{sc['key']}", family="again", audience=["founder", "vc"], since=SINCE,
                             question="After a first Form D raise, how many startups report another within 24 months?", template="again.share", kind="proportion",
                             scope=sc, window=window, measure=m, sources=["formd"], alternatives=_alts(sc, "who_files", "mix", "late_filings", "later_moved"),
                             group=True, native_formd=True, describe=lambda m, s, d: span,
                             seen=lambda m: {"share": None, "numerator": m.a.n + m.b.n, "denominator": None, "what": "first Form D equity raises by tracked startups in the cohort window; a raise with no Form D is not seen"}))

    def m_fact(view):
        rows = cohort(view)
        waits = [r[2] for r in rows if r[3]]
        return Measure(Side("first raises", rows), extra={"median_days": median(waits) if waits else None})

    def describe(m, s, d):
        x = sum(1 for r in m.a.rows if r[3])
        return {**span, "x": num(x), "n": num(len(m.a.rows)), "p": pct(x / len(m.a.rows)), "med": months(m.extra["median_days"]) if m.extra["median_days"] else "unknown"}
    out.append(Candidate(id="again.texas", kind="fact", family="again", audience=["founder", "vc"], since=SINCE, scope=TEXAS, template="again.fact",
                         question="After a first Form D raise, how many startups report another within 24 months?", window=window, measure=m_fact, sources=["formd"],
                         alternatives=["who_files", "late_filings", "later_moved", "tracked_only"], describe=describe,
                         fact_gates=fact_gates((PASS, "Computed on SEC Form D alone."),
                                               (PASS, f"Every first raise is at least {FOLLOW_MONTHS} months before {day(C)} and is watched for the same {FOLLOW_MONTHS} months.")),
                         seen=lambda m: {"share": None, "numerator": m.a.n, "denominator": None, "what": "first Form D equity raises by tracked startups in the cohort window"}))
    return out


# ---- gaps: how long between Form D raises ----------------------------------------------------------------------------------
def gap_rows(data, view) -> list:
    """One row per gap between two consecutive Form D equity raises of one startup: the quiet list's definition."""
    C = data.cutoff
    horizon = months_before(C, GAP_CAP_MONTHS)
    cap = (C - horizon).days
    cs, rows = pool(data, view), []
    by_co = offerings_by_company(data)
    for cid in sorted(by_co):
        if cid not in cs:
            continue
        os_ = sorted(by_co[cid], key=lambda o: (o["date"], o["event"]))
        for a, b in zip(os_, os_[1:]):
            if a["date"] <= horizon and SEPARATE_RAISE_DAYS <= (b["date"] - a["date"]).days <= cap:
                rows.append((a["id"], cid, (b["date"] - a["date"]).days, None))     # the raise the gap starts at; third value: days
    return rows


def typical_gaps(gaps: list) -> list:
    """One row per startup: the median of its gaps. Several gaps of one startup are not independent records, so a test
    between groups counts the startup once (the shuffle test showed what counting each gap does; DECISIONS.md 118)."""
    by = defaultdict(list)
    for r in gaps:
        by[r[1]].append(r)
    return [(min(rs)[0], cid, median(r[2] for r in rs), None) for cid, rs in sorted(by.items())]


def gaps_family(data) -> list[Candidate]:
    C, comps = data.cutoff, data.companies
    horizon = months_before(C, GAP_CAP_MONTHS)
    window = {"through": C.isoformat(), "gaps_from_raises_before": horizon.isoformat(), "months": GAP_CAP_MONTHS}
    out = []
    in_months = lambda m, s, d: {"va": months(s["value_a"]), "vb": months(s["value_b"]), "horizon": day(horizon)}  # noqa: E731
    for sc in scopes(data)[1:]:
        def m(view, sc=sc):
            rows = typical_gaps(gap_rows(data, view))
            return Measure(Side(sc["name"], [r for r in rows if in_scope(comps[r[1]], sc, view)]),
                           Side(rest_of(sc), [r for r in rows if not in_scope(comps[r[1]], sc, view)]))
        out.append(Candidate(id=f"gaps.median.{sc['type']}.{sc['key']}", family="gaps", audience=["founder", "vc"], since=SINCE,
                             question="How long do Texas startups go between tracked raises?", template="gaps.median", kind="median_ratio", scope=sc,
                             window=window, measure=m, sources=["formd"], alternatives=_alts(sc, "never_again", "who_files", "mix"), group=True,
                             native_formd=True, describe=in_months,
                             seen=lambda m: {"share": None, "numerator": m.a.n + m.b.n, "denominator": None, "what": "tracked startups with a gap between two Form D raises"}))

    def m_fact(view):
        gaps = gap_rows(data, view)
        every = sorted(r[2] for r in gaps)
        if len(every) < MIN_N:
            return Measure(Side("startups", []), extra={"none": f"Fewer than {MIN_N} gaps between Form D raises to describe."})
        p90 = lambda gs: sorted(gs)[int(0.9 * len(gs))]  # noqa: E731
        mid = lambda gs: sorted(gs)[len(gs) // 2]  # noqa: E731
        by_sector = defaultdict(list)
        for r in gaps:
            by_sector[comps[r[1]]["sector"]].append(r[2])
        marks = {k: (mid(gs), p90(gs)) for k, gs in by_sector.items() if len(gs) >= MIN_N and k not in ins.SKIP_SCOPES}
        cap = (C - horizon).days
        gone = lambda c: c["status"] != "active" or c["moved_out"]  # noqa: E731
        rounds_of = defaultdict(list)
        for r in data.rounds:
            rounds_of[r["company"]].append(r)
        cs, rows, since = pool(data, view), [], []
        for cid, os_ in sorted(offerings_by_company(data).items()):
            if cid not in cs:
                continue
            last = max(os_, key=lambda o: (o["date"], o["event"]))
            quiet = (C - last["date"]).days
            lo, hi = marks.get(comps[cid]["sector"], (mid(every), p90(every)))
            if gone(comps[cid]) or not (lo < quiet <= min(hi, cap)) or max(o["amount"] for o in os_) < 1e6:
                continue
            later = [r for r in rounds_of[cid] if r["id"] != last["id"] and (r["date"] is None or latest_possible(r) > last["date"])]
            (since if later else rows).append((last["id"], cid, last["amount"] or None, None))
        key = lambda r: (-(r[2] or 0), r[1])  # noqa: E731
        return Measure(Side("startups", sorted(rows, key=key)),
                       extra={"median_days": mid(every), "p90_days": p90(every), "marks_days_by_sector": {k: list(v) for k, v in sorted(marks.items())},
                              "lists": {"gaps_measured": gaps, "left_out_later_or_undated_round": sorted(since, key=key)}})

    def describe(m, s, d):
        g = m.extra["lists"]["gaps_measured"]
        return {"g": num(len(g)), "gs": num(len({r[1] for r in g})), "horizon": day(horizon), "med": months(m.extra["median_days"]), "p90": months(m.extra["p90_days"]),
                "n": num(len(m.a.rows)), "since": num(len(m.extra["lists"]["left_out_later_or_undated_round"])), "end": day(C)}
    out.append(Candidate(id="gaps.texas", kind="fact", family="gaps", audience=["founder", "vc"], since=SINCE, scope=TEXAS, template="gaps.fact",
                         question="How long do Texas startups go between tracked raises, and who is inside that window now?", window=window, measure=m_fact,
                         sources=["formd", "news"], alternatives=["never_again", "exit_unseen", "who_files", "late_filings", "tracked_only"], describe=describe,
                         fact_gates=fact_gates((PASS, "Gaps and time since the last raise are computed on SEC Form D alone. Other sources are used only to take a startup off the list."),
                                               (PASS, f"Every gap starts at a raise at least {GAP_CAP_MONTHS} months before {day(C)} and is watched for {GAP_CAP_MONTHS} months."),
                                               (PASS, "Uses dates of filings, not dollar totals.")),
                         seen=lambda m: {"share": None, "numerator": len(m.extra.get("lists", {}).get("gaps_measured", [])), "denominator": None,
                                         "what": "gaps between two Form D raises by the same tracked startup"}))
    return out


# ---- awardraise: first-time public award winners that later raised ----------------------------------------------------------
def award_cohort(data, view) -> dict:
    """Startups by what happened around their first public award: 'cohort' rows carry the flag 'raised in the two years after'."""
    ymax = last_full_year(data) - FOLLOW_YEARS
    years, undated = defaultdict(set), set()
    for g in data.grants:
        (years[g["company"]].add(g["date"].year) if g["date"] else undated.add(g["company"]))
    raised = raise_years(data)
    cs = pool(data, view)
    out = {"cohort": [], "before": [], "same": [], "first_year": {}}
    for cid in sorted(years):
        y = min(years[cid])
        if cid not in cs or cid in undated or not (COHORT_FROM <= y <= ymax):
            continue
        ry = raised.get(cid, set())
        if any(r < y for r in ry):
            out["before"].append((cid, cid, None, None))
        elif y in ry:
            out["same"].append((cid, cid, None, None))
        else:
            out["cohort"].append((cid, cid, None, any(y < r <= y + FOLLOW_YEARS for r in ry)))
            out["first_year"][cid] = y
    return out


def awardraise_family(data) -> list[Candidate]:
    comps = data.companies
    ymax = last_full_year(data) - FOLLOW_YEARS
    window = {"first_award_years": [COHORT_FROM, ymax], "follow_up": "the two calendar years after the year of the first award", "through": data.cutoff.isoformat()}
    q = "Which public award winners later raised equity?"
    out = []
    for sc in scopes(data)[1:]:
        def m(view, sc=sc):
            rows = award_cohort(data, view)["cohort"]
            return Measure(Side(sc["name"], [r for r in rows if in_scope(comps[r[1]], sc, view)]),
                           Side(rest_of(sc), [r for r in rows if not in_scope(comps[r[1]], sc, view)]))
        out.append(Candidate(id=f"awardraise.share.{sc['type']}.{sc['key']}", family="awardraise", audience=["vc", "founder"], since=SINCE, record_type="companies",
                             question=q, template="awardraise.share", kind="proportion", scope=sc, window=window, measure=m, sources=["awards", "formd"],
                             alternatives=_alts(sc, "who_files", "award_types", "year_only", "mix", "later_moved"), group=True, native_formd=True, even_source=EVEN_AWARDS,
                             blind_sector=True, describe=lambda m, s, d: {"ymax": ymax},
                             seen=lambda m: {"share": None, "numerator": m.a.n + m.b.n, "denominator": None,
                                             "what": "tracked startups with a first public award in the cohort years and no Form D raise by the end of that year"}))

    def m_fact(view):
        c = award_cohort(data, view)
        return Measure(Side("startups", c["cohort"]), extra={"lists": {"left_out_raised_before_the_award_year": c["before"], "left_out_raised_in_the_award_year": c["same"]}})

    def describe(m, s, d):
        x = sum(1 for r in m.a.rows if r[3])
        return {"x": num(x), "n": num(len(m.a.rows)), "p": pct(x / len(m.a.rows)), "ymax": ymax,
                "before": num(len(m.extra["lists"]["left_out_raised_before_the_award_year"])), "same": num(len(m.extra["lists"]["left_out_raised_in_the_award_year"]))}
    timed = (PASS, f"Every startup's first award is in {ymax} or earlier, so each has two full calendar years of Form D filings after it.")
    out.append(Candidate(id="awardraise.texas", kind="fact", family="awardraise", audience=["vc", "founder"], since=SINCE, scope=TEXAS, template="awardraise.fact",
                         question=q, window=window, measure=m_fact, sources=["awards", "formd"], record_type="companies",
                         alternatives=["who_files", "award_types", "year_only", "later_moved", "tracked_only"], describe=describe,
                         fact_gates=fact_gates((PASS, EVEN_AWARDS), timed),
                         seen=lambda m: {"share": None, "numerator": m.a.n, "denominator": None, "what": "tracked startups with a first public award in the cohort years and no Form D raise by the end of that year"}))

    def m_who(view):
        c = award_cohort(data, view)
        raisers = {r[1] for r in c["cohort"] if r[3]}
        rs = [r for r in data.rounds if r["company"] in raisers and r["investors"] and r["date"]
              and c["first_year"][r["company"]] < r["date"].year <= c["first_year"][r["company"]] + FOLLOW_YEARS]
        count = defaultdict(set)
        for r in rs:
            for i in r["investors"]:
                count[i].add(r["company"])
        top = top_named(count, None)
        if not top["tied"]:
            return Measure(Side("investors", []), extra={"none": f"No investor is named in rounds of {PAIR_MIN} or more of these startups."})
        return Measure(Side("investors", [(i, cid, None, None) for i in top["tied"] for cid in sorted(count[i])]),
                       extra={"tied": top["tied"], "each": top["each"], "ranking": [([i], n, sorted(count[i])) for n, i in top["ranked"]],
                              "lists": {"rounds_naming_an_investor": sorted((r["id"], r["company"], r["amount"], None) for r in rs),
                                        "startups_that_raised_after_a_first_award": sorted((cid, cid, None, None) for cid in raisers)}})

    def describe_who(m, s, d):
        tied, lists = m.extra["tied"], m.extra["lists"]
        names = [d.investors[i]["name"] for i in tied]
        shown = len(tied) <= ins.NAME_UP_TO
        return {"_template": "awardraise.investors" + ("" if len(tied) == 1 else ".tie"), "_names": names if shown else [], "t": num(len(tied)), "each": num(m.extra["each"]),
                "who": (names[0] if len(tied) == 1 else "; ".join(names)) if shown else f"{len(tied)} investors, listed in the ranking",
                "r": num(len(lists["rounds_naming_an_investor"])), "s": num(len({r[1] for r in lists["rounds_naming_an_investor"]})),
                "x": num(len(lists["startups_that_raised_after_a_first_award"]))}
    out.append(Candidate(id="awardraise.investors.texas", kind="fact", family="awardraise", audience=["vc", "founder"], since=SINCE, scope=TEXAS,
                         template="awardraise.investors", question="Who invested in public award winners that later raised?", window=window, measure=m_who,
                         sources=["awards", "formd", "news", "portfolio"], record_type="investors", alternatives=["named_share", "news_uneven", "year_only", "tracked_only"],
                         describe=describe_who, fact_gates=fact_gates(said_named(data), timed), seen=lambda m: named_share(data)))
    return out


# ---- programs: a Form D raise in the two calendar years after a cohort year ----------------------------------------------------
def programs_family(data) -> list[Candidate]:
    ymax = last_full_year(data) - FOLLOW_YEARS
    raised = raise_years(data)
    head = {k for k, c in data.companies.items() if c["headline"]}
    dated = [p for p in data.programs if p["year"] is not None and COHORT_FROM <= p["year"] <= ymax]
    places = [p for p in dated if p.get("state") == "TX"]                   # only programs recorded as based in Texas (DECISIONS.md 139)
    flag = lambda cid, y: any(y < r <= y + FOLLOW_YEARS for r in raised.get(cid, ()))  # noqa: E731
    size = Counter(p["program"] for p in places if p["company"] in head)
    window = {"cohort_years": [COHORT_FROM, ymax], "follow_up": "the two calendar years after the cohort year", "through": data.cutoff.isoformat()}
    q = "After a program, what share have a tracked raise in the next two years?"
    out = []
    for slug in sorted(k for k, n in size.items() if n >= MIN_N):
        mine = [p for p in places if p["program"] == slug and p["company"] in head]
        typ, name = mine[0]["type"] or "unclassified", mine[0]["name"] or slug
        y0, y1 = min(p["year"] for p in mine), max(p["year"] for p in mine)

        def m(view, slug=slug, typ=typ, y0=y0, y1=y1, name=name):
            cs = pool(data, view)
            a = {p["company"]: p["year"] for p in places if p["program"] == slug and p["company"] in cs}
            b = {}
            for p in places:
                if p["program"] != slug and (p["type"] or "unclassified") == typ and y0 <= p["year"] <= y1 and p["company"] in cs and p["company"] not in a:
                    b[p["company"]] = min(p["year"], b.get(p["company"], p["year"]))
            row = lambda cid, y: (cid, cid, None, flag(cid, y))  # noqa: E731
            return Measure(Side(name, [row(c, y) for c, y in sorted(a.items())]), Side(f"other {typ} programs", [row(c, y) for c, y in sorted(b.items())]))
        sc = {"type": "program", "key": slug, "name": name}
        out.append(Candidate(id=f"programs.share.program.{slug}", family="programs", audience=["founder", "vc"], since=SINCE, record_type="companies", question=q,
                             template="programs.share", kind="proportion", scope=sc, window=window, measure=m, sources=["programs", "formd"],
                             alternatives=["selection", "list_survivors", "year_only", "who_files", "later_moved", "tracked_only"], group=True, uneven=UNEVEN_LISTS,
                             describe=lambda m, s, d, typ=typ, y0=y0, y1=y1: {"type": typ.replace("_", " "), "y0": y0, "y1": y1},
                             seen=lambda m: {"share": None, "numerator": m.a.n, "denominator": None, "what": "tracked startups the program lists with a cohort year; lists without a year are not used"}))

    def m_fact(view):
        cs = pool(data, view)
        first = {}
        for p in places:
            if p["company"] in cs:
                first[p["company"]] = min(p["year"], first.get(p["company"], p["year"]))
        return Measure(Side("startups", [(cid, cid, None, flag(cid, y)) for cid, y in sorted(first.items())]),
                       extra={"lists": {"programs_with_a_dated_cohort": sorted((p["program"], p["company"], None, None) for p in places if p["company"] in cs),
                                        "left_out_program_recorded_in_another_state": sorted((p["program"], p["company"], None, None) for p in dated
                                                                                             if p["company"] in cs and p.get("state") and p["state"] != "TX"),
                                        "left_out_program_with_no_recorded_base": sorted((p["program"], p["company"], None, None) for p in dated
                                                                                         if p["company"] in cs and not p.get("state"))}})

    def describe(m, s, d):
        x = sum(1 for r in m.a.rows if r[3])
        return {"x": num(x), "n": num(len(m.a.rows)), "p": pct(x / len(m.a.rows)), "ymax": ymax, "k": num(len({r[0] for r in m.extra["lists"]["programs_with_a_dated_cohort"]})),
                "away": num(len({r[0] for r in m.extra["lists"]["left_out_program_recorded_in_another_state"]})),
                "nobase": num(len({r[0] for r in m.extra["lists"]["left_out_program_with_no_recorded_base"]}))}
    out.append(Candidate(id="programs.texas", kind="fact", family="programs", audience=["founder", "vc"], since=SINCE, scope=TEXAS, template="programs.fact", question=q,
                         window=window, measure=m_fact, sources=["programs", "formd"], record_type="companies",
                         alternatives=["selection", "list_survivors", "year_only", "who_files", "later_moved", "tracked_only"], describe=describe,
                         fact_gates=fact_gates((SAID, "The raise is read from SEC Form D alone. Who was in a cohort comes from the programs' own lists, read once, and the sentence says they can leave out startups that closed. Only programs recorded as based in Texas are used."),
                                               (PASS, f"Every cohort year is {ymax} or earlier, so each startup has two full calendar years of Form D filings after it.")),
                         seen=lambda m: {"share": None, "numerator": m.a.n, "denominator": None, "what": "tracked startups in a program cohort listed with a year; cohorts listed without a year are not used"}))
    return out


# ---- quietmoney: raised on Form D, announced nowhere we read ----------------------------------------------------------------
def quietmoney_family(data) -> list[Candidate]:
    C = data.cutoff
    start = months_before(C, FOLLOW_MONTHS)

    def m(view):
        cs = pool(data, view)
        announced = {r["company"] for r in data.rounds if r["announced"]}
        quiet = [r for r in data.rounds if r["company"] in cs and r["kind"] == "equity" and r["formd"] and not r["announced"] and r["date"] and start < r["date"] <= C]
        row = lambda r: (r["id"], r["company"], r["formd_amount"] or None, None)  # noqa: E731
        key = lambda r: (-(r[2] or 0), str(r[0]))  # noqa: E731
        gone = lambda cid: data.companies[cid]["status"] != "active" or data.companies[cid]["moved_out"]  # noqa: E731
        rows = sorted((row(r) for r in quiet if r["company"] not in announced and not gone(r["company"])), key=key)
        listed = {l["company"] for l in data.links if l["relation"] == "portfolio"}
        return Measure(Side("raises", rows), extra={"lists": {"on_an_investors_portfolio_page": sorted({(r[1], r[1], None, None) for r in rows if r[1] in listed}),
                                                              "left_out_startup_has_an_announced_round": sorted((row(r) for r in quiet if r["company"] in announced), key=key),
                                                              "left_out_moved_sold_public_or_closed": sorted((row(r) for r in quiet if r["company"] not in announced and gone(r["company"])), key=key)}})

    def describe(m, s, d):
        rows = m.a.rows
        return {"n": num(len({r[1] for r in rows})), "r": num(len(rows)), "pf": num(len(m.extra["lists"]["on_an_investors_portfolio_page"])),
                "o": num(len(m.extra["lists"]["left_out_startup_has_an_announced_round"])),
                "gone": num(len(m.extra["lists"]["left_out_moved_sold_public_or_closed"])), "end": day(C)}

    def gates(m):
        return {"size": NO_COMPARE, "noise": ENUMERATED,
                "one_company": (NA, "A count of startups and raises; no total is given, so none depends on one of them."),
                "collecting": (SAID, "The raises are read from SEC Form D alone. That none was announced is true only of the sources read, and the sentence says so."),
                "time": (PASS, f"One window, the {FOLLOW_MONTHS} months to {day(C)}, where the Form D extract ends; no periods are compared."),
                "corrections": (PASS, "Counts startups and raises, not dollars. No dollar figure is given: the total halved when more announcements were read.")}
    return [Candidate(id="quietmoney.texas", kind="fact", family="quietmoney", audience=["vc", "reporter"], since=SINCE, scope=TEXAS, template="quietmoney.fact",
                      question="Which startups raised on Form D with no announcement in any source we read?",
                      window={"months": FOLLOW_MONTHS, "recent": [start.isoformat(), C.isoformat()]}, measure=m, sources=["formd", "news"],
                      alternatives=["unannounced", "public_unseen", "news_uneven", "tracked_only"], describe=describe, fact_gates=gates,
                      seen=lambda m: {"share": None, "numerator": m.a.n, "denominator": None, "what": "Form D equity raises in the window with no announcement matched to them"})]


UNPLACED_MAX = 0.10      # how far the rounds we cannot place may move a share before it is not said


def unplaced(gates: dict, lo: float, hi: float, what: str) -> dict:
    """Stop a share at gate 4 when settling every investor of unknown headquarters, either way, moves it by more than UNPLACED_MAX."""
    if hi - lo > UNPLACED_MAX:
        gates["collecting"] = (FAIL, f"{what} The true share could be anywhere from {pct(lo)} to {pct(hi)}.")
    return gates


# ---- notexas: rounds with no Texas-based investor -------------------------------------------------------------------------------
def notexas_family(data) -> list[Candidate]:
    comps, inv = data.companies, data.investors
    start = months_before(data.as_of, FOLLOW_MONTHS)
    window = {"months": FOLLOW_MONTHS, "recent": [start.isoformat(), data.as_of.isoformat()]}
    q = "What share of rounds include no Texas investor?"

    def split(view):
        cs = pool(data, view)
        named = [r for r in data.rounds if r["company"] in cs and r["investors"]]
        usable, unknown, undated = [], [], []
        for r in named:
            where = placed(r, start)
            if where is None:
                undated.append((r["id"], r["company"], r["amount"], None))
            elif where == "after" and all(known_hq(inv.get(i)) for i in r["investors"]):
                usable.append((r["id"], r["company"], r["amount"], not any(texan(inv.get(i)) for i in r["investors"])))
            elif where == "after":                       # flag: it does name a Texas-based investor, so it is known not to be a round without one
                unknown.append((r["id"], r["company"], r["amount"], any(texan(inv.get(i)) for i in r["investors"])))
        return usable, unknown, undated
    out = []
    for sc in scopes(data)[1:]:
        def m(view, sc=sc):
            rows = split(view)[0]
            return Measure(Side(sc["name"], [r for r in rows if in_scope(comps[r[1]], sc, view)]),
                           Side(rest_of(sc), [r for r in rows if not in_scope(comps[r[1]], sc, view)]))
        out.append(Candidate(id=f"notexas.share.{sc['type']}.{sc['key']}", family="notexas", audience=["vc", "reporter"], since=SINCE, question=q,
                             template="notexas.share", kind="proportion", scope=sc, window=window, measure=m, sources=["news", "adv"],
                             alternatives=_alts(sc, "hq_known", "news_uneven", "named_share"), group=True, uneven=UNEVEN_NEWS,
                             describe=lambda m, s, d: {"end": day(d.as_of)}, seen=lambda m: named_share(data)))

    def m_fact(view):
        usable, unknown, undated = split(view)
        return Measure(Side("rounds", sorted(usable)), extra={"lists": {"left_out_an_investor_with_no_known_headquarters": sorted(unknown), "left_out_no_exact_date": sorted(undated)}})

    def describe(m, s, d):
        x = sum(1 for r in m.a.rows if r[3])
        return {"x": num(x), "n": num(len(m.a.rows)), "p": pct(x / len(m.a.rows)), "end": day(d.as_of),
                "u": num(len(m.extra["lists"]["left_out_an_investor_with_no_known_headquarters"])),
                "ut": num(sum(1 for r in m.extra["lists"]["left_out_an_investor_with_no_known_headquarters"] if r[3])), "d": num(len(m.extra["lists"]["left_out_no_exact_date"]))}
    def gates(m):
        # The rounds left out are not a random draw: a round that names a Texas-based investor beside one we cannot place is left out too.
        # So the share is said only when every way of settling the unplaced rounds gives nearly the same answer.
        left = m.extra["lists"]["left_out_an_investor_with_no_known_headquarters"]
        x, n = sum(1 for r in m.a.rows if r[3]), len(m.a.rows) + len(left)
        lo, hi = (x / n, (x + sum(1 for r in left if not r[3])) / n) if n else (0, 1)
        return unplaced(fact_gates(said_named(data), (NA, "No periods are compared."))(m), lo, hi, f"Of {num(n)} rounds, {num(len(left))} name an investor whose headquarters is not known.")
    out.append(Candidate(id="notexas.texas", kind="fact", family="notexas", audience=["vc", "reporter"], since=SINCE, scope=TEXAS, template="notexas.fact", question=q,
                         window=window, measure=m_fact, sources=["news", "adv"], alternatives=["hq_known", "news_uneven", "named_share", "tracked_only"], describe=describe,
                         fact_gates=gates, seen=lambda m: named_share(data)))
    return out


# ---- beside: Texas-based investors next to a first-time out-of-state investor ------------------------------------------------------
def beside_family(data) -> list[Candidate]:
    inv, year = data.investors, data.as_of.year
    by_id = {r["id"]: r for r in data.rounds}
    window = {"year": year, "through": data.as_of.isoformat()}

    def parts(view):
        cs = pool(data, view)
        by_inv = defaultdict(list)
        for l in data.links:
            if l["company"] in cs:
                by_inv[l["investor"]].append(l)
        new = {i for i, ls in by_inv.items() if inv.get(i) and not texan(inv[i]) and known_hq(inv[i]) and new_in_year(ls, by_id, year)}
        first_rounds = sorted({l["round_id"] for i in new for l in by_inv[i] if l["round_id"] in by_id})
        row = lambda r: (r["id"], r["company"], r["amount"], any(texan(inv.get(i)) for i in r["investors"]))  # noqa: E731
        a = [by_id[k] for k in first_rounds]
        others = [r for r in data.rounds if r["company"] in cs and r["id"] not in set(first_rounds) and r["date"] and r["date"].year == year
                  and any(inv.get(i) and known_hq(inv[i]) and not texan(inv[i]) for i in r["investors"])]
        return a, others, row
    share = Candidate(id=f"beside.share.texas.{year}", family="beside", audience=["vc"], since=SINCE, scope=TEXAS, template="beside.share", kind="proportion",
                      question="When an out-of-state investor makes its first tracked Texas deal, which Texas investors are beside it?", window=window,
                      measure=lambda view: (lambda a, o, row: Measure(Side("rounds naming a first-time out-of-state investor", [row(r) for r in a]),
                                                                      Side("other rounds naming an out-of-state investor", [row(r) for r in o])))(*parts(view)),
                      sources=["news", "portfolio", "adv"], alternatives=["first_seen", "news_uneven", "named_share", "hq_known", "tracked_only"], group=True,
                      uneven=UNEVEN_NEWS, describe=lambda m, s, d: {"year": year}, seen=lambda m: named_share(data))

    def m_fact(view):
        a, _, row = parts(view)
        count = defaultdict(set)
        for r in a:
            for i in r["investors"]:
                if texan(inv.get(i)):
                    count[i].add(r["id"])
        top = top_named(count, None)
        lists = {f"beside:{i}": sorted(row(by_id[k])[:3] + (None,) for k in count[i]) for i in top["tied"]}
        lists["no_texas_investor_but_one_of_unknown_headquarters"] = sorted(
            row(r)[:3] + (None,) for r in a if not any(texan(inv.get(i)) for i in r["investors"]) and not all(known_hq(inv.get(i)) for i in r["investors"]))
        return Measure(Side("rounds", sorted(row(r) for r in a)),
                       extra={"tied": top["tied"], "each": top["each"], "lists": lists,
                              "ranking": [([i], n, sorted({by_id[k]["company"] for k in count[i]})) for n, i in top["ranked"]]})

    def describe(m, s, d):
        tied = m.extra["tied"]
        names = [inv[i]["name"] for i in tied]
        x = sum(1 for r in m.a.rows if r[3])
        shown = 0 < len(tied) <= ins.NAME_UP_TO
        return {"_template": "beside.fact" + ("" if len(tied) == 1 else ".tie" if shown else ".none"), "_names": names if shown else [],
                "r": num(len(m.a.rows)), "x": num(x), "p": pct(x / len(m.a.rows)), "year": year, "t": num(len(tied)), "each": num(m.extra["each"]),
                "who": names[0] if len(tied) == 1 else "; ".join(names)}
    def gates(m):
        # A round with no known Texas-based investor but an investor we cannot place can only move the share up (DECISIONS.md 140).
        x, n, open_ = sum(1 for r in m.a.rows if r[3]), len(m.a.rows), len(m.extra["lists"]["no_texas_investor_but_one_of_unknown_headquarters"])
        g = fact_gates(said_named(data), (SAID, "First means first in these records, and the sentence says so; news for earlier years was not collected evenly."))(m)
        return unplaced(g, x / n, (x + open_) / n, f"Of {num(n)} rounds, {num(open_)} name no Texas-based investor but one whose headquarters is not known.")

    fact = Candidate(id=f"beside.texas.{year}", kind="fact", family="beside", audience=["vc"], since=SINCE, scope=TEXAS, template="beside.fact",
                     question="When an out-of-state investor makes its first tracked Texas deal, which Texas investors are beside it?", window=window, measure=m_fact,
                     sources=["news", "portfolio", "adv"], alternatives=["first_seen", "news_uneven", "named_share", "hq_known", "tracked_only"], describe=describe,
                     fact_gates=gates, seen=lambda m: named_share(data))
    return [share, fact]


# ---- followon: what follows a Texas-based investor's first cheque ---------------------------------------------------------------------
def first_cheques(data, view) -> list:
    """One dict per investor and startup: the earliest dated round of the startup naming the investor, where that date is
    exact to the day or month and leaves 24 months of follow-up before the Form D extract ends."""
    cs = pool(data, view)
    last_start = months_before(data.cutoff, FOLLOW_MONTHS)
    rounds_of = defaultdict(list)
    for r in data.rounds:
        if r["company"] in cs and r["date"]:
            rounds_of[r["company"]].append(r)
    out = []
    for cid in sorted(rounds_of):
        rs = sorted(rounds_of[cid], key=lambda r: (r["date"], r["id"]))
        seen = set()
        for r in rs:
            for i in r["investors"]:
                if i in seen:
                    continue
                seen.add(i)
                anchor = latest_possible(r)
                if r.get("precision", "day") == "year" or anchor > last_start:
                    continue
                # a later round counts only when its date, as exact as it is, lies wholly inside the 24 months
                later = [x for x in rs if x["id"] != r["id"] and x["kind"] in ROUND_KINDS and anchor < x["date"] and latest_possible(x) <= add_months(anchor, FOLLOW_MONTHS)]
                out.append({"investor": i, "company": cid, "year": r["date"].year, "followed": bool(later),
                            "new_lead": any(l != i for x in later for l in x["leads"])})
    return out


def first_named(data, view) -> tuple[list, list]:
    """One row per startup: its earliest dated round that names a Texas-based investor, where that date is exact to the day
    or month and leaves 24 months before the Form D extract ends; the flag says a later tracked round came within 24 months.
    Second list: startups with a dated round naming an investor of unknown headquarters and no round naming a Texas-based one."""
    cs, inv = pool(data, view), data.investors
    last_start = months_before(data.cutoff, FOLLOW_MONTHS)
    rounds_of = defaultdict(list)
    for r in data.rounds:
        if r["company"] in cs and r["date"]:
            rounds_of[r["company"]].append(r)
    undated = {r["company"] for r in data.rounds if not r["date"] and any(texan(inv.get(i)) for i in r["investors"])}     # named by a Texas investor, on a day no source gives
    rows, unknown = [], []
    for cid in sorted(rounds_of):
        rs = sorted(rounds_of[cid], key=lambda r: (r["date"], r["id"]))
        r = next((r for r in rs if any(texan(inv.get(i)) for i in r["investors"])), None)
        if r is None:
            if cid not in undated and any(i in inv and not known_hq(inv[i]) for x in rs for i in x["investors"]):
                unknown.append((cid, cid, None, None))
            continue
        anchor = latest_possible(r)
        if r.get("precision", "day") == "year" or anchor > last_start:
            continue
        later = [x for x in rs if x["id"] != r["id"] and x["kind"] in ROUND_KINDS and anchor < x["date"] and latest_possible(x) <= add_months(anchor, FOLLOW_MONTHS)]
        rows.append((r["id"], cid, r["amount"], bool(later)))
    return rows, unknown


def followon_family(data) -> list[Candidate]:
    inv = data.investors
    window = {"months": FOLLOW_MONTHS, "first_cheques_through": months_before(data.cutoff, FOLLOW_MONTHS).isoformat(), "through": data.cutoff.isoformat()}
    q = "What follows a Texas investor's first cheque?"
    row = lambda f: (f["investor"], f["company"], None, f["followed"])  # noqa: E731
    base = first_cheques(data, ins.View())
    n_by = Counter(f["investor"] for f in base if texan(inv.get(f["investor"])))
    common = dict(family="followon", audience=["vc", "founder"], since=SINCE, record_type="investors", question=q, kind="proportion", window=window,
                  sources=["news", "formd", "adv"], alternatives=["first_seen", "later_round_unseen", "news_uneven", "named_share", "mix", "tracked_only"], group=True,
                  uneven=UNEVEN_NEWS, seen=lambda m: named_share(data))
    out = []
    for iid in sorted(k for k, n in n_by.items() if n >= MIN_N):
        def m(view, iid=iid):
            fs = [f for f in first_cheques(data, view) if texan(inv.get(f["investor"]))]
            years = {f["year"] for f in fs if f["investor"] == iid}
            return Measure(Side(inv[iid]["name"], [row(f) for f in fs if f["investor"] == iid]),
                           Side("other Texas-based investors of the same type", [row(f) for f in fs if f["investor"] != iid and inv[f["investor"]]["type"] == inv[iid]["type"] and f["year"] in years]))
        out.append(Candidate(id=f"followon.share.investor.{iid}", template="followon.investor", scope={"type": "investor", "key": iid, "name": inv[iid]["name"]}, measure=m, **common))

    def m_vs(view):
        fs = first_cheques(data, view)
        return Measure(Side("Texas-based investors", [row(f) for f in fs if texan(inv.get(f["investor"]))]),
                       Side("investors based elsewhere", [row(f) for f in fs if known_hq(inv.get(f["investor"])) and not texan(inv.get(f["investor"]))]))
    out.append(Candidate(id="followon.share.texas_vs_elsewhere", template="followon.texas_vs", scope=TEXAS, measure=m_vs, **{**common, "alternatives": common["alternatives"] + ["hq_known"]}))

    def m_fact(view):
        rows, unknown = first_named(data, view)
        return Measure(Side("startups", rows), extra={"lists": {"not_counted_only_an_investor_of_unknown_headquarters": unknown}})

    def describe(m, s, d):
        rows = m.a.rows
        x = sum(1 for r in rows if r[3])
        return {"n": num(len(rows)), "x": num(x), "p": pct(x / len(rows)), "u": num(len(m.extra["lists"]["not_counted_only_an_investor_of_unknown_headquarters"]))}
    out.append(Candidate(id="followon.texas", kind="fact", family="followon", audience=["vc", "founder"], since=SINCE, scope=TEXAS, template="followon.fact", question=q,
                         window=window, measure=m_fact, sources=["news", "formd", "adv"],
                         alternatives=["first_seen", "later_round_unseen", "hq_known", "news_uneven", "named_share", "tracked_only"], describe=describe,
                         fact_gates=fact_gates(said_named(data), (PASS, f"Every starting round is at least {FOLLOW_MONTHS} months before {day(data.cutoff)} and is watched for the same {FOLLOW_MONTHS} months.")),
                         seen=lambda m: named_share(data)))
    return out


def families(data) -> list[Candidate]:
    return [*again_family(data), *gaps_family(data), *awardraise_family(data), *programs_family(data), *quietmoney_family(data), *notexas_family(data),
            *beside_family(data), *followon_family(data)]
