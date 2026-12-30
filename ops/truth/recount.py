#!/usr/bin/env python3
"""An independent recount of the findings and of 30 random numbers as the site's pages display them.

    python3 ops/truth/recount.py                 prints the tables
    python3 ops/truth/recount.py --json          prints every check as JSON
    python3 ops/truth/recount.py --no-browser    leaves out the 30 numbers read from pages

Reads data/wildcatter.duckdb (read only), site/data/insights.json and site/data/core.json, and opens the built site in
Chromium from a local server. It imports nothing from the pipeline, on purpose: the point is to get the numbers another way.
Definitions are taken as written: the finding's own words first, then METHODOLOGY.md, then ops/insights/SCHEMA.md and
DECISIONS.md 121 onward.

Verdicts:
  match          mine equals the printed number
  unstated rule  only `rule` equals it: the arithmetic holds, but the rule is written nowhere a reader would look
  SITE WRONG     only `rule` equals it, and the rule contradicts the site's own records or its own words
  MISMATCH       neither of ours equals the printed number
  not in text    the wording changed and the number is no longer there; update the pattern
Digits in a sentence that no check covers are listed too, so a new number cannot slip past.
"""
import functools
import http.server
import json
import random
import re
import statistics
import sys
import threading
from collections import Counter, defaultdict
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
SEED = 20261230
DAYS_A_MONTH = 30.44
T = pd.Timestamp

con = duckdb.connect(str(ROOT / "data/wildcatter.duckdb"), read_only=True)
q = lambda sql: con.execute(sql).df()
INSIGHTS = json.loads((ROOT / "site/data/insights.json").read_text())
CORE = json.loads((ROOT / "site/data/core.json").read_text())
FINDINGS = {f["id"]: f for f in INSIGHTS["insights"]}
AS_OF, FORM_D_END = T(INSIGHTS["as_of"]), T(INSIGHTS["form_d_through"])
YEAR = AS_OF.year
COHORT_YEARS = range(2015, FORM_D_END.year - 2)      # two full calendar years must follow

months = lambda d, n: d + pd.DateOffset(months=n)
day = lambda d: f"{d:%B} {d.day}, {d.year}"
pct = lambda a, b: f"{100 * a / b:.0f}"
num = lambda n: f"{n:,}"
money = lambda x: f"${x / 1e9:.1f}B" if x >= 1e9 else f"${x / 1e6:.0f}M"
in_months = lambda d: f"{d / DAYS_A_MONTH:.0f}"


def mark(values, p):
    """SCHEMA: the value at position floor(p * n) of the sorted list, counting from 0."""
    values = sorted(values)
    return values[int(p * len(values))]


# ---------------------------------------------------------------- the tables, read once

# "Tracked": the labels Verified and Likely; METHODOLOGY keeps Unconfirmed and Left Texas out of headline numbers.
con.execute("create temp view co as select * from analytics.company where tracked and label IN ('VERIFIED', 'LIKELY')")
CO = q("select * from co").set_index("company_id")
MAIN = CO.industries.apply(lambda x: x[0] if len(x) else None)
GONE = set(CO.index[CO.status != "active"])                     # moved, sold, public, closed, "exited"
ROUND = q("select r.* from analytics.round r join co using (company_id)")
BY_ID = ROUND.set_index("round_id")
EQUITY = ROUND[ROUND.amount_kind == "equity"]
UNCLEAR = ["mixed", "undisclosed"]                              # part debt, or no source says what kind
RAISE_KINDS = ["equity", *UNCLEAR]                              # not loans, grants or the kinds that are no raise
INVESTOR = q("select * from analytics.investor").set_index("investor_id")
TEXAS = set(INVESTOR.index[INVESTOR.tx_based | (INVESTOR.region == "Texas")])
UNPLACED = set(INVESTOR.index[INVESTOR.region.isna() | (INVESTOR.region == "Unknown")]) - TEXAS
LINK = q("""select p.investor_id, p.company_id, p.relation, p.round_id, p.date link_date, r.date round_date
            from analytics.participation p join co using (company_id) left join analytics.round r using (round_id)""")
NAMED = LINK[LINK.round_id.notna()]
NAMED_IN = NAMED.groupby("round_id").investor_id.apply(set).to_dict()

# Each Form D equity offering, with its own first-sale date, taken from the offering and not from the round
# (a round shows the announcement's date when it has one).
_offer = q("""select source_url, event_date, amount from clean.event
              where type = 'formd' and amount_kind = 'equity'""").drop_duplicates("source_url").set_index("source_url")
_rows = [(r.company_id, r.round_id, _offer.event_date[s["source_url"]], _offer.amount[s["source_url"]])
         for r in EQUITY.itertuples() for s in json.loads(r.sources)
         if s["type"] == "formd" and s["source_url"] in _offer.index]
OFFER = pd.DataFrame(_rows, columns=["company_id", "round_id", "date", "amount"])
OFFER["date"] = pd.to_datetime(OFFER.date)
OFFER = OFFER.sort_values(["company_id", "date", "round_id"])
RAISE_DATES = OFFER.groupby(["company_id", "round_id"]).date.min().reset_index().sort_values(["company_id", "date"])
RAISE_YEARS = RAISE_DATES.groupby("company_id").date.apply(lambda s: set(s.dt.year)).to_dict()

# How exact a round's date is (DECISIONS 144a). Only a source that carries the round's own date can say; the note of a source
# with no date or another date is ignored; a Form D first sale is exact; the most exact source wins.
_detail = q("select event_id, event_date, coalesce(detail, '') note from clean.event where type in ('round', 'formd')").set_index("event_id")
_detail["event_date"] = pd.to_datetime(_detail.event_date)
events_of = lambda r: [e for e in (json.loads(r.event_ids) if isinstance(r.event_ids, str) else r.event_ids) if e in _detail.index]


def exactness(r):
    said = []
    for e in events_of(r):
        if _detail.event_date[e] == r.date:
            note = "" if e.startswith("formd:") else _detail.note[e].lower()
            said.append("year" if "year only" in note else "month" if "month only" in note or "month precision" in note else "day")
    return min(said, key=["day", "month", "year"].index) if said else "day"


EXACT = {r.round_id: exactness(r) for r in ROUND.itertuples() if pd.notna(r.date)}


def latest_day(rid):
    d = BY_ID.date[rid]
    return {"day": d, "month": d + pd.offsets.MonthEnd(0), "year": T(d.year, 12, 31)}[EXACT[rid]]


CHECKS, LISTS, NOTES = [], [], []


class Finding:
    def __init__(self, key):
        self.f = FINDINGS[key]
        self.key, self.text = key, {"H": self.f["headline"], "F": self.f["finding"]}
        self.covered = {"H": set(), "F": set()}

    def n(self, what, mine, *patterns, rule=None, why="", wrong=False):
        """Compare one number with every place it is printed. A pattern is 'H:regex' or 'F:regex', one group."""
        mine, rule = str(mine), None if rule is None else str(rule)
        for p in patterns:
            where, rx = p.split(":", 1)
            m = re.search(rx, self.text[where])
            if m:
                self.covered[where].update(range(*m.span(1)))
            printed = m.group(1) if m else ""
            verdict = ("not in text" if not m else "match" if printed == mine else
                       "MISMATCH" if printed != rule else "SITE WRONG" if wrong else "unstated rule")
            CHECKS.append(dict(finding=self.key, where="headline" if where == "H" else "sentence", what=what, printed=printed,
                               mine=mine, rule=rule or "", verdict=verdict, why="" if verdict == "match" else why))

    def records(self, what, mine, side, col=0, rule=None, why="", keep=None, wrong=False):
        """Compare a set of records with the finding's own list. `side` is 'a', 'b' or a key under 'also'."""
        s = self.f["sides"][side] if side in ("a", "b") else self.f["sides"]["also"][side]
        key = (lambda r: r[col]) if isinstance(col, int) else (lambda r: tuple(r[c] for c in col))
        site = {key(r) for r in s["rows"] if keep is None or keep(r)}
        mine = set(mine)
        verdict = "match" if mine == site else "MISMATCH" if rule is None or set(rule) != site else "SITE WRONG" if wrong else "unstated rule"
        LISTS.append(dict(finding=self.key, what=what, printed=len(site), mine=len(mine),
                          only_mine=sorted(map(str, mine - site)), only_site=sorted(map(str, site - mine)),
                          verdict=verdict, why="" if verdict == "match" else why))

    def done(self):
        for w, t in self.text.items():
            for m in re.finditer(r"\d[\d,.]*\d|\d", t):
                if not set(range(*m.span())) & self.covered[w]:
                    NOTES.append(f"{self.key}: no check covers '{m.group()}' in the {'headline' if w == 'H' else 'sentence'}")

    def fact(self, text):
        NOTES.append(f"{self.key}: {text}")


# ---------------------------------------------------------------- the findings

def award_groups():
    """Startups with $1M or more in awards, split by what is known of their rounds (DECISIONS 122 and 141)."""
    total = q("select company_id, sum(amount) a from analytics.grant join co using (company_id) group by 1 having sum(amount) >= 1e6")
    won = total.set_index("company_id").a
    has = lambda kinds: set(ROUND[ROUND.amount_kind.isin(kinds)].company_id)
    equity, sold = has(["equity"]), has(["listed_sale", "outside_texas", "unconfirmed_amount"])
    unknown = [c for c in won.index if c in has(UNCLEAR) and c not in equity | sold]
    none = [c for c in won.index if c not in equity | sold | set(unknown)]
    return won, none, unknown, sorted(set(won.index) & sold - equity)


def awards_sector(sector):
    def run(f):
        won, none, unknown, sold = award_groups()
        known = [c for c in won.index if c not in unknown]
        A, B = [c for c in known if MAIN[c] == sector], [c for c in known if MAIN[c] != sector]
        a, b = [c for c in A if c in set(none)], [c for c in B if c in set(none)]
        f.n("startups in the sector", len(A), r"F:\(\d+ of (\d+)\), against")
        f.n("all others", len(B), r"F:\(\d+ of (\d+)\)\. Each")
        f.n("sector, no equity", len(a), r"F:\((\d+) of \d+\), against")
        f.n("others, no equity", len(b), r"F:\((\d+) of \d+\)\. Each")
        f.n("sector share", pct(len(a), len(A)), r"F:: (\d+)% of", r"H:seen for (\d+)%")
        f.n("other share", pct(len(b), len(B)), r"F:against (\d+)%", r"H:; (\d+)%")
        f.n("left out as unknown", len(unknown), r"F:unknown: (\d+)")
        f.n("threshold, $M", 1, r"F:\$(\d+)M", r"H:\$(\d+)M")
        f.records("sector", A, "a", 1)
        f.records("others", B, "b", 1)
        f.records("sector, no equity", a, "a", 1, keep=lambda r: r[3])
        f.records("others, no equity", b, "b", 1, keep=lambda r: r[3])
        f.records("left out as unknown", unknown, "left_out_only_rounds_of_mixed_or_unstated_kind", 1)
        if sold:
            f.fact(f"{len(sold)} on the base with no equity round but shares sold after listing or outside Texas, counted as not 'no equity': {', '.join(sold)}")
    return run


def awards_list(f):
    won, none, unknown, sold = award_groups()
    here = lambda x: [c for c in x if c not in GONE]
    tied = set(LINK[LINK.relation.isin(["portfolio", "round_participant", "round_lead"])].company_id)
    stay, backed = [c for c in here(none) if c not in tied], [c for c in here(none) if c in tied]
    gone = [c for c in [*none, *unknown] if c in GONE]          # decision 156: gone comes before a round of unknown kind
    top = max(stay, key=won.get)
    f.n("startups", len(stay), r"F:^(\d+)", r"H:^(\d+)")
    f.n("left out, unknown kind", len(unknown), r"F:Left out: (\d+)", rule=len(here(unknown)),
        why=f"{len(unknown) - len(here(unknown))} startups are left out for both reasons (round of unknown kind, and moved, sold or closed: "
            f"{', '.join(c for c in unknown if c in GONE)}) and the sentence counts them under neither")
    f.n("left out, tied to an investor", len(backed), r"F:, (\d+) that an investor")
    f.n("left out, gone", len(gone), r"F:and (\d+) that a source")
    f.n("threshold, $M", 1, r"F:\$(\d+)M or more", r"H:\$(\d+)M")
    f.n("largest", CO.name[top], r"F:largest is ((?:(?!, with).)+)")
    f.n("largest amount", money(won[top]), r"F:with (\$\d+M)")
    f.records("startups", stay, "a", 1)
    f.records("left out, unknown kind", here(unknown), "left_out_only_rounds_of_mixed_or_unstated_kind", 1)
    f.records("left out, tied to an investor", backed, "left_out_an_investor_is_tied_to_it", 1)
    f.records("left out, gone", gone, "left_out_moved_sold_public_or_closed", 1)
    cohort = set(LINK[LINK.relation == "cohort"].company_id) & set(stay)
    f.fact(f"{len(cohort)} of the {len(stay)} are in a program run by an investor on record (relation 'cohort')")


def quietmoney(f):
    start = months(FORM_D_END, -24)
    raises = EQUITY[EQUITY.has_formd & ~EQUITY.has_announcement & (EQUITY.date > start) & (EQUITY.date <= FORM_D_END)]
    announced = set(ROUND[ROUND.has_announcement].company_id)
    rest = raises[~raises.company_id.isin(announced)]
    quiet, left = rest[~rest.company_id.isin(GONE)], rest[rest.company_id.isin(GONE)]
    listed = set(LINK[LINK.relation == "portfolio"].company_id) & set(quiet.company_id)
    f.n("startups", quiet.company_id.nunique(), r"F:^(\d+)", r"H:^(\d+)")
    f.n("raises", len(quiet), r"F:reported (\d+) equity")
    f.n("on a portfolio page", len(listed), r"F:read\. (\d+) of the startups")
    f.n("raises left out, announced at another time", len(raises) - len(rest), r"F:Left out: (\d+)")
    f.n("raises left out, gone", len(left), r"F:and (\d+) by startups")
    f.n("window", f"24 months to {day(FORM_D_END)}", r"F:(24 months to \w+ \d+, \d+)")
    f.records("raises", quiet.round_id, "a")
    f.records("on a portfolio page", listed, "on_an_investors_portfolio_page", 1)
    f.records("left out, announced", raises[raises.company_id.isin(announced)].round_id, "left_out_startup_has_an_announced_round")
    f.records("left out, gone", left.round_id, "left_out_moved_sold_public_or_closed")
    ever = EQUITY[EQUITY.has_formd & ~EQUITY.has_announcement & ~EQUITY.company_id.isin(announced | GONE)]
    f.fact(f"without the 24 months, the same rule gives {ever.company_id.nunique():,} startups; the headline does not state the window")


def again(f):
    lo, hi = months(FORM_D_END, -84), months(FORM_D_END, -24)
    wait = {}
    for c, g in RAISE_DATES.groupby("company_id"):
        first = g.date.iloc[0]
        if lo < first <= hi:
            nxt = [d for d in g.date if (d - first).days > 30 and d <= months(first, 24)]
            wait[c] = (min(nxt) - first).days if nxt else None
    w = [v for v in wait.values() if v is not None]
    f.n("startups", len(wait), r"F:of (\d+) tracked", r"H:of (\d+)")
    f.n("raised again", len(w), r"F:^(\d+)", r"H:^(\d+)")
    f.n("share", pct(len(w), len(wait)), r"F:\((\d+)%\)")
    f.n("median wait, months", in_months(statistics.median(w)), r"F:was (\d+) months")
    f.n("first raises from", day(lo + pd.Timedelta(days=1)), r"F:sold from (\w+ \d+, \d+)")
    f.n("first raises to", day(hi), r"F:\d{4} to (\w+ \d+, \d+)")
    f.n("follow-up, months", 24, r"F:within (\d+) months", r"H:to (\d+) months")
    f.n("shortest wait, months", 1, r"H:raise (\d+) to")
    f.n("same raise, days", 30, r"F:within (\d+) days")
    f.records("startups", wait, "a", 1)
    f.records("raised again", [c for c, v in wait.items() if v is not None], "a", 1, keep=lambda r: r[3])


def awardraise(f):
    g = q("""select company_id, min(year(date)) y, count(*) - count(date) undated from analytics.grant join co using (company_id) group by 1""")
    base, hit, before, same = [], [], [], []
    for r in g[g.undated == 0].itertuples():
        y, raised = int(r.y), RAISE_YEARS.get(r.company_id, set())
        if y not in COHORT_YEARS:
            continue
        if any(z < y for z in raised):
            before.append(r.company_id)
        elif y in raised:
            same.append(r.company_id)
        else:
            base.append(r.company_id)
            hit += [r.company_id] if raised & {y + 1, y + 2} else []
    f.n("startups", len(base), r"F:of (\d+) tracked", r"H:of (\d+)")
    f.n("raised in the two years after", len(hit), r"F:^(\d+)", r"H:^(\d+)")
    f.n("share", pct(len(hit), len(base)), r"F:\((\d+)%\)")
    f.n("left out, before", len(before), r"F:Left out: (\d+)")
    f.n("left out, same year", len(same), r"F:and (\d+) that raised in it")
    f.n("award years", f"{min(COHORT_YEARS)} to {max(COHORT_YEARS)}", r"F:came in (\d+ to \d+)")
    f.records("startups", base, "a", 1)
    f.records("raised", hit, "a", 1, keep=lambda r: r[3])
    f.records("left out, before", before, "left_out_raised_before_the_award_year", 1)
    f.records("left out, same year", same, "left_out_raised_in_the_award_year", 1)
    later = [c for c in base if RAISE_YEARS.get(c)]
    f.fact(f"{len(later)} of the {len(base)} ever reported a Form D equity raise; {len(same)} more raised in the award year itself")


def named_share(f, pattern):
    """'Only n% of tracked rounds name an investor.'"""
    share = lambda x: pct(x.round_id.isin(NAMED_IN).sum(), len(x))
    f.n("rounds that name an investor, %", share(ROUND), pattern, rule=share(ROUND[ROUND.amount_kind.isin(RAISE_KINDS)]),
        why=f"the site's base is equity, mixed and unstated rounds only; over all tracked rounds it is {share(ROUND)}%, over equity {share(EQUITY)}%")


def newcomers(f):
    """DECISIONS 144b: every link is to a round, and the link, the round and each dated source of it all fall in the year."""
    inside = lambda d: pd.isna(d) or d.year == YEAR
    clean = {r.round_id for r in ROUND.itertuples() if pd.notna(r.date) and r.date.year == YEAR
             and all(inside(_detail.event_date[e]) for e in events_of(r))}
    ok = LINK.round_id.isin(clean) & LINK.link_date.apply(inside)
    first = ok.groupby(LINK.investor_id).all()
    first = set(first.index[first]) - TEXAS
    rows = LINK[LINK.investor_id.isin(first)].drop_duplicates(["investor_id", "company_id"])
    p, u = rows[~rows.investor_id.isin(UNPLACED)], rows[rows.investor_id.isin(UNPLACED)]
    label = {i["key"]: i["label"] for i in CORE["industries"]}
    tag = Counter(MAIN[c] for c in p.company_id)
    named = {k: v for k, v in tag.items() if k not in (None, "other")}
    most = max(named.values())
    f.n("investors", p.investor_id.nunique(), r"F:At least (\d+)", r"H:At least (\d+)")
    f.n("pairings", len(p), r"F:: (\d+) pairings")
    f.n("startups", p.company_id.nunique(), r"F:with (\d+) startups")
    f.n("most common named sector", " and ".join(sorted(label[k] for k, v in named.items() if v == most)), r"F:named sector is (.+?) \(")
    f.n("its pairings", most, r"F:\((\d+) pairings")
    f.n("no named sector", tag["other"] + tag[None], r"F:; (\d+) pairings are")
    f.n("no known headquarters", u.investor_id.nunique(), r"F:Not counted: (\d+)")
    f.n("year", YEAR, r"F:time in (\d{4})", r"H:in (\d{4})", r"F:before (\d{4})")
    named_share(f, r"F:only (\d+)%")
    key = lambda x: set(zip(x.investor_id, x.company_id))
    f.records("pairings", key(p), "a", (0, 1))
    f.records("no known headquarters", key(u), "pairings_with_a_first_time_investor_of_no_known_headquarters", (0, 1))
    by_year = EQUITY.assign(y=EQUITY.date.dt.year, named=EQUITY.round_id.isin(NAMED_IN)).groupby("y").named.mean()
    f.fact(f"{pct(by_year[YEAR] * 100, 100)}% of {YEAR} equity rounds name an investor against {pct(by_year[YEAR - 1] * 100, 100)}% in {YEAR - 1}")


def followon(f):
    """One startup once, from its earliest dated round that names a Texas-based investor (DECISIONS 145, SCHEMA)."""
    base, hit, unplaced, undated = {}, [], [], []
    for c, g in ROUND[ROUND.date.notna()].sort_values(["date", "round_id"]).groupby("company_id"):
        texas = [r for r in g.round_id if NAMED_IN.get(r, set()) & TEXAS]
        if not texas:
            continue
        rid = texas[0]
        end = latest_day(rid)
        if EXACT[rid] == "year" or end > months(FORM_D_END, -24):
            continue
        base[c] = rid
        if any(r.date > end and latest_day(r.round_id) <= months(end, 24) for r in g[g.amount_kind.isin(RAISE_KINDS)].itertuples()):
            hit.append(c)
    for c, g in ROUND.groupby("company_id"):
        named = [NAMED_IN.get(r, set()) for r in g.round_id]
        dated = [NAMED_IN.get(r, set()) for r in g[g.date.notna()].round_id]
        if any(x & UNPLACED for x in dated) and not any(x & TEXAS for x in dated):
            (undated if any(x & TEXAS for x in named) else unplaced).append(c)
    f.n("startups", len(base), r"F:^(\d+)", r"H:of (\d+)")
    f.n("had another round", len(hit), r"F:months\. (\d+) of them", r"H:, (\d+) of")
    f.n("share", pct(len(hit), len(base)), r"F:\((\d+)%\)")
    why = (f"{', '.join(undated)}: an undated round names a Texas-based investor, so 'none naming a Texas-based one' is untrue of them")
    f.n("not counted, headquarters unknown", len(unplaced), r"F:Not counted: (\d+)", rule=len(unplaced + undated), why=why, wrong=True)
    f.n("follow-up, months", 24, r"F:for (\d+) months", r"F:within (\d+) months", r"H:in (\d+) months")
    named_share(f, r"F:Only (\d+)%")
    f.records("startups and rounds", base.items(), "a", (1, 0))
    f.records("had another round", hit, "a", 1, keep=lambda r: r[3])
    f.records("not counted, headquarters unknown", unplaced, "not_counted_only_an_investor_of_unknown_headquarters", 1,
              rule=unplaced + undated, why=why, wrong=True)


def raise_gaps(span=60):
    """Neighbouring Form D equity offerings 30 days to `span` months apart, the earlier at least that long before the end."""
    cut = months(FORM_D_END, -span)
    longest = (FORM_D_END - cut).days
    out = []
    for c, g in OFFER.groupby("company_id"):
        rows = list(zip(g.date, g.round_id))
        out += [(ra, c, (b - a).days, ra == rb) for (a, ra), (b, rb) in zip(rows, rows[1:]) if a <= cut and 30 <= (b - a).days <= longest]
    return out


def waiting():
    """Startups between their sector's median and nine-in-ten marks, and past the second."""
    gaps, cap = raise_gaps(), (FORM_D_END - months(FORM_D_END, -60)).days
    sector = defaultdict(list)
    for g in gaps:
        sector[MAIN[g[1]]].append(g[2])
    both = lambda v: (mark(v, .5), mark(v, .9))
    everyone = both([g[2] for g in gaps])
    marks = {s: both(v) for s, v in sector.items() if len(v) >= 20 and s not in (None, "other")}
    others, out = {c: g for c, g in ROUND.groupby("company_id")}, defaultdict(list)
    for c, g in OFFER.groupby("company_id"):
        if c in GONE or not g.amount.max() >= 1e6:
            continue
        last, rid = g.date.iloc[-1], g.round_id.iloc[-1]
        mid, far = marks.get(MAIN[c], everyone)
        seen = any(pd.isna(r.date) or latest_day(r.round_id) > last for r in others[c].itertuples() if r.round_id != rid)
        n = (FORM_D_END - last).days
        if n > cap and not seen:
            out["longer than the cap"].append(rid)
        if mid < n <= cap:
            out[("between" if n <= far else "past") + (", seen" if seen else "")].append(rid)
    return out, everyone


def gaps(f):
    got, (out, (mid, far)) = raise_gaps(), waiting()
    f.n("gaps", num(len(got)), r"F:Among ([\d,]+) gaps")
    f.n("startups", len({g[1] for g in got}), r"F:raises by (\d+)")
    f.n("median, months", in_months(mid), r"F:half closed within (\d+)")
    f.n("nine in ten, months", in_months(far), r"F:9 in 10 within (\d+)", r"H:came within (\d+)")
    f.n("nine in ten", "9 in 10", r"F:(9 in 10)", r"H:(9 in 10)")
    f.n("longest gap, years", 5, r"H:within (\d+) years")
    f.n("raises before", day(months(FORM_D_END, -60)), r"F:starting before (\w+ \d+, \d+)")
    f.n("longest gap, months", 60, r"F:closing within (\d+)")
    f.n("one raise, days", 30, r"F:less than (\d+) days")
    f.n("threshold, $M", 1, r"F:\$(\d+)M")
    f.n("as of", day(FORM_D_END), r"F:as of (\w+ \d+, \d+)")
    f.n("startups between the marks", len(out["between"]), r"F:(\d+) startups that raised")
    f.n("left out", len(out["between, seen"]), r"F:Left out: (\d+)")
    f.records("between the marks", out["between"], "a")
    f.records("left out", out["between, seen"], "left_out_later_or_undated_round")
    count = lambda x: {(k, i) for k, n in Counter(x).items() for i in range(n)}      # a startup can have two gaps of one length
    site = count((r[1], r[2]) for r in f.f["sides"]["also"]["gaps_measured"]["rows"])
    mine = count((g[1], g[2]) for g in got)
    LISTS.append(dict(finding=f.key, what="gaps measured", printed=len(site), mine=len(mine), only_mine=sorted(map(str, mine - site)),
                      only_site=sorted(map(str, site - mine)), verdict="match" if mine == site else "MISMATCH", why=""))
    wide = [g[2] for g in raise_gaps(120)]
    f.fact(f"allowing ten years, 9 in 10 take up to {in_months(mark(wide, .9))} months")
    f.fact(f"{sum(g[3] for g in got)} of the gaps lie between two filings the site itself shows as one round")


def quiet(f):
    out, (_, far) = waiting()
    f.n("startups", len(out["past"]), r"F:^(\d+)", r"H:^(\d+)")
    f.n("left out", len(out["past, seen"]), r"F:Left out: (\d+)")
    f.n("statewide mark, months", in_months(far), r"F:lasted no more than (\d+) months;")
    f.n("longest wait, months", 60, r"F:no more than (\d+) months, as of")
    f.n("nine in ten", "9 in 10", r"F:than (9 in 10)", r"F:Statewide, (9 in 10)")
    f.n("one raise, days", 30, r"F:less than (\d+) days")
    f.n("threshold, $M", 1, r"F:\$(\d+)M")
    f.n("as of", day(FORM_D_END), r"F:as of (\w+ \d+, \d+)")
    f.records("startups", out["past"], "a")
    f.records("left out", out["past, seen"], "left_out_later_or_undated_round")
    f.fact(f"{len(out['longer than the cap'])} more startups, by the same rule, have waited longer than 60 months and are not in the count; the headline does not say so")


def programs(f):
    base_of = q("select slug, hq_state from raw.program_index").set_index("slug").hq_state
    base_of = base_of.where(base_of.notna(), "").to_dict()
    m = q("select distinct company_id, program, year from analytics.program_membership join co using (company_id) where year is not null")
    m = m.groupby(["company_id", "program"]).year.min().reset_index()      # the earliest year in that program, then the window
    m = m[m.year.isin(COHORT_YEARS)]
    where = m.program.map(lambda p: "TX" if base_of.get(p, "") == "TX" else "none" if not base_of.get(p, "") else "away")
    first = m[where == "TX"].groupby("company_id").year.min().astype(int)
    hit = [c for c, y in first.items() if RAISE_YEARS.get(c, set()) & {y + 1, y + 2}]
    n = lambda w: m[where == w].program.nunique()
    f.n("startups", len(first), r"F:of (\d+) tracked", r"H:of (\d+)")
    f.n("raised in the two years after", len(hit), r"F:^(\d+)", r"H:^(\d+)")
    f.n("share", pct(len(hit), len(first)), r"F:\((\d+)%\)")
    f.n("programs", n("TX"), r"F:cohort of (\d+)")
    f.n("programs in another state", n("away"), r"F:Left out: (\d+)")
    f.n("programs with no recorded base", n("none"), r"F:and (\d+) with no recorded base")
    f.n("cohort years", f"{min(COHORT_YEARS)} to {max(COHORT_YEARS)}", r"F:from (\d+ to \d+)")
    f.n("follow-up, years", 2, r"H:within (\d+) years")
    pairs = lambda w: set(zip(m[where == w].program, m[where == w].company_id))
    f.records("startups", first.index, "a", 1)
    f.records("raised", hit, "a", 1, keep=lambda r: r[3])
    f.records("places counted", pairs("TX"), "programs_with_a_dated_cohort", (0, 1))
    f.records("places left out, another state", pairs("away"), "left_out_program_recorded_in_another_state", (0, 1))
    f.records("places left out, no base", pairs("none"), "left_out_program_with_no_recorded_base", (0, 1))
    same = [c for c, y in first.items() if y in RAISE_YEARS.get(c, set()) and c not in hit]
    f.fact(f"{len(same)} more raised in the cohort year itself, which the sentence's words leave out and 'within 2 years' does not")


def funds(f):
    start = months(FORM_D_END, -12)
    x = q("""select cik, min(filing_date) d, max(coalesce(total_sold, 0)) sold from raw.formd
             where fund_type = 'Venture Capital Fund' and state = 'TX' group by 1""")
    x = x[(x.d > start) & (x.d <= FORM_D_END)]
    first = q("select cik, min(filing_date) d from raw.formd where fund_type is distinct from 'Venture Capital Fund' group by 1").set_index("cik").d
    tick = q("select cik, min(filing_date) d from raw.formd where fund_type = 'Venture Capital Fund' group by 1").set_index("cik").d
    older = x[[c in first.index and first[c] < tick[c] for c in x.cik]]
    f.n("funds", len(x), r"F:^(\d+)", r"H:^(\d+)")
    f.n("nothing sold", (x.sold == 0).sum(), r"F:(\d+) of them", r"H:; (\d+) sold")
    f.n("nothing sold, $", "$0", r"H:sold (\$0)")
    f.n("reported sold", money(x.sold.sum()), r"F:reported (\$[\d.]+B)")
    f.n("had filed before without the tick", len(older), r"F:all\. (\d+) had filed")
    f.n("window", f"12 months to {day(FORM_D_END)}", r"F:(12 months to \w+ \d+, \d+)")
    f.n("window", "12 months", r"H:(12 months)")
    f.records("funds", x.cik.astype(str), "a")
    f.records("had filed before without the tick", older.cik.astype(str), "had_filed_a_form_d_before_without_the_venture_capital_tick")
    f.fact(f"{(older.cik.map(first) <= start).sum()} of those had filed before the 12 months began")


RUN = {
    "awards.no_equity.sector.health-bio": awards_sector("health-bio"), "awards.no_equity.sector.defense": awards_sector("defense"),
    "awards.list.texas": awards_list, "quietmoney.texas": quietmoney, "again.texas": again, "awardraise.texas": awardraise,
    "followon.texas": followon, "gaps.texas": gaps, "quiet.texas": quiet, "programs.texas": programs,
    "funds.filed.texas.12m": funds, f"newcomers.{YEAR}.texas": newcomers,
}


# ---------------------------------------------------------------- thirty random records, as the pages show them

def shown(text):
    """'$1.3M' -> (1300000.0, the most that rounding can hide)."""
    m = re.search(r"\$([\d.,]+)([KMB]?)", text or "")
    if not m:
        return 0.0, 0.5
    n, unit = float(m.group(1).replace(",", "")), {"": 1, "K": 1e3, "M": 1e6, "B": 1e9}[m.group(2)]
    fine = unit in (1e6, 1e9) and n < 100                        # one decimal is shown below 100, and dropped when it is 0
    return n * unit, (0.05 if fine else 0.5) * unit * 1.001


def pages():
    """10 startup pages, 10 investor pages, 10 Explore answers: read in Chromium, compared with the database."""
    from playwright.sync_api import sync_playwright

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *_):
            pass
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ROOT / "site")))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    rnd, out = random.Random(SEED), []

    def add(kind, who, what, printed, mine, ok=None):
        out.append(dict(kind=kind, who=who, what=what, printed=printed, mine=mine, verdict="match" if (printed == mine if ok is None else ok) else "MISMATCH"))

    def add_money(kind, who, what, printed, mine):
        value, slack = shown(printed)
        add(kind, who, what, printed or "nothing", f"${mine:,.0f}", abs(value - mine) <= slack)

    placed = CO[CO.metro.notna()]                                # a startup with no known place has no page
    rounds = ROUND[ROUND.company_id.isin(placed.index)]
    eq = rounds[rounds.amount_kind == "equity"]
    sampled = rnd.sample(sorted(set(eq.company_id)), 10)
    part = NAMED[NAMED.company_id.isin(placed.index) & NAMED.relation.isin(["round_participant", "round_lead"])]
    investors = rnd.sample(sorted(set(part.investor_id)), 10)
    has_lead = set(NAMED[NAMED.relation == "round_lead"].round_id)
    topics = [*(("metro", m["key"]) for m in CORE["metros"] if (placed.metro == m["key"]).any()), *(("industry", i["key"]) for i in CORE["industries"]),
              *(("year", y) for y in range(CORE["meta"]["start_year"], YEAR + 1))]

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1400, "height": 1000})

        def read(address, ready):
            page.goto("about:blank")
            page.goto(f"http://127.0.0.1:{server.server_port}/#/{address}")
            page.wait_for_function("rx => new RegExp(rx).test(document.body.innerText)", arg=ready, timeout=20000)
            page.wait_for_timeout(300)
            return page.inner_text("body")

        for c in sampled:
            text = read(f"startup/{c}", "Equity raised\\n")
            facts = dict(page.evaluate("() => [...document.querySelectorAll('dt')].map(d => [d.innerText.trim(), d.nextElementSibling.innerText.trim()])"))
            line = page.evaluate("""() => [...document.querySelectorAll('ol.tl li')].filter(l => l.querySelector('.mk.equity'))
                                          .map(l => l.querySelector('.when').innerText.trim())""")
            mine = eq[eq.company_id == c]
            dated = mine[mine.date.notna()]
            add_money("startup", c, "equity raised", facts.get("Equity raised", ""), dated.amount.sum())
            add_money("startup", c, "equity with no date", facts.get("Equity with no date, not in the total", ""), mine[mine.date.isna()].amount.sum())
            m = re.search(r"(\d+) dated equity rounds? from", text)
            if m:                                                # the page says it only when there is more than one
                add("startup", c, "dated equity rounds", int(m.group(1)), len(dated))
            every = rounds[rounds.company_id == c]               # the timeline shows loans, grants and listed sales too
            add("startup", c, "rounds in the timeline, any kind", len(line), len(every))
            days = [T(d) for d in line if d != "no date"]
            add("startup", c, "latest round, any kind", f"{max(days):%Y-%m-%d}" if days else "none", f"{every.date.max():%Y-%m-%d}" if every.date.notna().any() else "none")
        for i in investors:
            text = read(f"investor/{i}", "tracked Texas startups?\\.")
            mine = part[part.investor_id == i]
            led = set(mine[mine.relation == "round_lead"].round_id)
            every = set(mine.round_id)
            m = re.search(r"([\d,]+) tracked Texas startups?\.(?: Named in ([\d,]+) rounds?)?", text)
            number = lambda x: int(x.replace(",", "")) if x else 0
            add("investor", i, "tracked Texas startups", number(m.group(1)), int(LINK[(LINK.investor_id == i) & LINK.company_id.isin(placed.index)].company_id.nunique()))
            add("investor", i, "rounds named in", number(m.group(2)), len(every))
            m = re.search(r"([\d,]+) of the ([\d,]+) rounds? that names? a lead", text)
            unled = re.search(r"none of them says? who led|does not say who led", text)
            add("investor", i, "led, of those naming a lead", f"{m.group(1)} of {m.group(2)}" if m else "no lead named" if unled else "not shown",
                f"{len(led)} of {len(every & has_lead)}" if every & has_lead else "no lead named")
        for g, k in rnd.sample(topics, 10):
            if g == "year":
                text = read(f"explore?a.subject=rounds&a.date={k}-01-01..{k}-12-31", r"[\d,]+ rounds? at")
                mine = rounds[(rounds.date.dt.year == k) & rounds.amount_kind.isin(RAISE_KINDS)]      # no loans, grants or listed sales
                m = re.search(r"([\d,]+) rounds? at ([\d,]+) startups?(?:, (\$[\d.,]+[KMB]?) in equity)?", text)
                add("total", f"year {k}", "rounds", number(m.group(1)), len(mine))
                add("total", f"year {k}", "startups", number(m.group(2)), mine.company_id.nunique())
                add_money("total", f"year {k}", "equity", m.group(3), mine[mine.amount_kind == "equity"].amount.sum())
            else:
                text = read(f"explore?a.{g}={k}", r"\n[\d,]+ startups?(, \$|\n|\.)")
                group = placed[placed.metro == k] if g == "metro" else placed[placed.industries.apply(lambda v, k=k: k in list(v))]
                m = re.search(r"\n([\d,]+) startups?(?:, (\$[\d.,]+[KMB]?) in equity)?", text)
                add("total", f"{g} {k}", "startups", number(m.group(1)), len(group))
                add_money("total", f"{g} {k}", "equity", m.group(2), eq[eq.company_id.isin(group.index) & eq.date.notna()].amount.sum())
        browser.close()
    server.shutdown()
    return out


def profile_totals():
    """The equity total core.json holds for every startup, against dated equity rounds."""
    cols = CORE["companies"]["cols"]
    printed = {r[cols.index("id")]: r[cols.index("equity")] or 0 for r in CORE["companies"]["rows"]}
    mine = q("select company_id, sum(amount) a from analytics.round where amount_kind = 'equity' and date is not null group by 1").set_index("company_id").a
    off = [c for c, v in printed.items() if abs(v - mine.fillna(0).get(c, 0)) >= 1]
    NOTES.append(f"equity totals in core.json: {len(printed) - len(off):,} of {len(printed):,} startups agree" + (f"; not {', '.join(off[:8])}" if off else ""))


def form_d_against_raw():
    """Every equity round known only from Form D: is its amount the latest total sold in the raw filings of that offering?"""
    raw = q("select accession, cik, trim(file_num) file, filing_date, total_sold from raw.formd").sort_values(["filing_date", "accession"])
    offering = raw.set_index("accession")[["cik", "file"]].apply(tuple, axis=1).to_dict()
    latest = raw.groupby(["cik", "file"]).total_sold.last().to_dict()
    n, off = 0, []
    for r in EQUITY[~EQUITY.has_announcement].itertuples():
        src = json.loads(r.sources)
        acc = re.search(r"/(\d{10}-\d\d-\d{6})-index", src[0]["source_url"])
        if len(src) == 1 and acc and acc.group(1) in offering:
            n += 1
            if abs((r.amount if pd.notna(r.amount) else 0) - (latest[offering[acc.group(1)]] or 0)) >= 1:
                off.append(r.round_id)
    NOTES.append(f"{n:,} equity rounds known from one Form D offering: {n - len(off):,} show the latest total sold in the raw filings"
                 + (f"; the other {len(off)} are explained in DECISIONS 134 and 135 (an old file number reused for a new raise)" if off else ""))


# ---------------------------------------------------------------- output

def main():
    for key in FINDINGS:
        if key not in RUN:
            NOTES.append(f"{key}: NO CHECKER for this finding")
            continue
        f = Finding(key)
        RUN[key](f)
        f.done()
    NOTES.extend(f"{k}: no longer shown on the site" for k in RUN if k not in FINDINGS)
    thirty = [] if "--no-browser" in sys.argv else pages()
    profile_totals()
    form_d_against_raw()
    if "--json" in sys.argv:
        print(json.dumps(dict(findings=CHECKS, records=LISTS, thirty=thirty, notes=NOTES), indent=1, default=str))
        return
    rank = ["MISMATCH", "SITE WRONG", "not in text", "unstated rule", "match"]
    for key in FINDINGS:
        rows = [c for c in CHECKS + LISTS if c["finding"] == key]
        if not rows:
            continue
        worst = min((c["verdict"] for c in rows), key=rank.index)
        print(f"\n{key}: {worst} ({sum(c['verdict'] == 'match' for c in rows)} of {len(rows)} checks match)")
        for c in rows:
            if c["verdict"] == "match":
                continue
            if "where" in c:
                print(f"  {c['verdict']:13} {c['where']} {c['what']}: printed {c['printed'] or '-'}, mine {c['mine']}" + (f", with the rule {c['rule']}" if c["rule"] else ""))
            else:
                print(f"  {c['verdict']:13} list {c['what']}: site {c['printed']}, mine {c['mine']}; only mine {c['only_mine'][:10]}, only site {c['only_site'][:10]}")
        for why in dict.fromkeys(c["why"] for c in rows if c["why"]):
            print("    why:", why)
    if thirty:
        bad = {(r["kind"], r["who"]) for r in thirty if r["verdict"] != "match"}
        print(f"\nThirty random records as the pages show them, seed {SEED}: {30 - len(bad)} match on every value "
              f"({sum(r['verdict'] == 'match' for r in thirty)} of {len(thirty)} values)")
    for r in thirty:
        print(f"  {r['verdict']:9} {r['kind']:9} {r['who']:45} {r['what']:23} printed {r['printed']!s:>14}  mine {r['mine']!s:>16}")
    print("\nNotes")
    for n in NOTES:
        print(" -", n)


if __name__ == "__main__":
    main()
