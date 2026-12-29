#!/usr/bin/env python3
"""An independent recount of the findings and of 30 random site numbers.

    python3 ops/truth/recount.py            prints the tables
    python3 ops/truth/recount.py --json     prints every check as JSON

Reads data/wildcatter.duckdb (read only), site/data/insights.json and site/data/core.json.
It imports nothing from the pipeline, on purpose: the point is to get the numbers another way.

For each number there are up to two values of ours:
  mine  what a reader gets from the finding's own words and METHODOLOGY.md
  rule  what we get after adding a rule that is written in neither (see `why`)
Verdicts:
  match          mine equals the printed number
  unstated rule  only `rule` equals it: the arithmetic holds, but a reader could not repeat it
  SITE WRONG     only `rule` equals it, and the rule contradicts the site's own records or its own words
  MISMATCH       neither of ours equals the printed number
  not in text    the wording changed and the number is no longer there; update the pattern
Digits in a sentence that no check covers are listed too, so a new number cannot slip past.
"""
import json
import math
import random
import re
import statistics
import sys
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
SEED = 20261229
DAYS_A_MONTH = 30.4375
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


def nearest_rank(values, p):
    values = sorted(values)
    return values[max(0, math.ceil(p * len(values)) - 1)]


# ---------------------------------------------------------------- the tables, read once

# "Tracked": every label but Unconfirmed, which METHODOLOGY keeps out of headline numbers.
con.execute("create temp view co as select * from analytics.company where tracked and label <> 'UNCONFIRMED'")
CO = q("select * from co").set_index("company_id")
MAIN = CO.industries.apply(lambda x: x[0] if len(x) else None)
GONE = set(CO.index[CO.status != "active"])                     # moved, sold, public, closed, "exited"
ROUND = q("select r.* from analytics.round r join co using (company_id)")
BY_ID = ROUND.set_index("round_id")
EQUITY = ROUND[ROUND.amount_kind == "equity"]
RAISE_KINDS = ["equity", "mixed", "undisclosed"]                # not loans, not grants
INVESTOR = q("select * from analytics.investor").set_index("investor_id")
TEXAS = set(INVESTOR.index[INVESTOR.tx_based])
UNPLACED = set(INVESTOR.index[(INVESTOR.region == "Unknown") & ~INVESTOR.tx_based])
LINK = q("""select p.investor_id, p.company_id, p.relation, p.round_id, p.date link_date, r.date round_date
            from analytics.participation p join co using (company_id) left join analytics.round r using (round_id)""")
NAMED = LINK[LINK.round_id.notna()]
LEADS = NAMED[NAMED.relation == "round_lead"].groupby("round_id").investor_id.apply(set).to_dict()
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

# An announcement dated the 1st is usually "that month": take the last day it could mean.
MONTH_ONLY = {r.round_id: bool(r.has_announcement and pd.notna(r.date) and r.date.day == 1) for r in ROUND.itertuples()}
latest_day = lambda rid: BY_ID.date[rid] + pd.offsets.MonthEnd(0) if MONTH_ONLY[rid] else BY_ID.date[rid]

# Rounds with at least one source whose note says it gives only a year (the round itself may still have an exact date).
_notes = q("select event_id from clean.event where type = 'round' and detail ilike '%year only%'")
YEAR_ONLY = {r.round_id for r in ROUND.itertuples() if set(json.loads(r.event_ids) if isinstance(r.event_ids, str) else r.event_ids)
             & set(_notes.event_id)}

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
    total = q("select company_id, sum(amount) a from analytics.grant join co using (company_id) group by 1 having sum(amount) >= 1e6")
    won = total.set_index("company_id").a
    has_equity = set(EQUITY.company_id)
    unclear = set(ROUND[ROUND.amount_kind.isin(["mixed", "undisclosed"])].company_id)
    none = [c for c in won.index if c not in has_equity]
    return won, none, [c for c in none if c not in unclear]


UNCLEAR = "the site also takes out startups with a round of mixed or unstated kind; the sentence does not say so"


def awards_sector(sector):
    def run(f):
        won, none, strict = award_groups()
        A = [c for c in won.index if MAIN[c] == sector]
        B = [c for c in won.index if MAIN[c] != sector]
        a, b, a2, b2 = ([c for c in g if c in set(s)] for s in (none, strict) for g in (A, B))
        f.n("startups in the sector", len(A), r"F:\(\d+ of (\d+)\), against")
        f.n("all others", len(B), r"F:\(\d+ of (\d+)\)\.")
        f.n("sector, no equity", len(a), r"F:\((\d+) of \d+\), against", rule=len(a2), why=UNCLEAR)
        f.n("others, no equity", len(b), r"F:\((\d+) of \d+\)\.", rule=len(b2), why=UNCLEAR)
        f.n("sector share", pct(len(a), len(A)), r"F:: (\d+)%", r"H:: (\d+)%", rule=pct(len(a2), len(A)), why=UNCLEAR)
        f.n("other share", pct(len(b), len(B)), r"F:against (\d+)%", r"H:; (\d+)%", rule=pct(len(b2), len(B)), why=UNCLEAR)
        f.n("threshold, $M", 1, r"F:\$(\d+)M", r"H:\$(\d+)M")
        f.records("sector", A, "a", 1)
        f.records("others", B, "b", 1)
        site = {r[1] for s in "ab" for r in f.f["sides"][s]["rows"] if r[3]}
        LISTS.append(dict(finding=f.key, what="no equity, both sides", printed=len(site), mine=len(none),
                          only_mine=sorted(set(none) - site), only_site=sorted(site - set(none)),
                          verdict="match" if set(none) == site else "unstated rule" if set(strict) == site else "MISMATCH", why=UNCLEAR))
        anytag = [c for c in won.index if sector in list(CO.industries[c])]
        f.fact(f"counts only startups whose main tag is the sector ({len(A)}); {len(anytag)} carry the tag at all, "
               f"and {pct(len(set(anytag) & set(strict)), len(anytag))}% of those show no equity")
    return run


def awards_list(f):
    won, none, strict = award_groups()
    stay, left = ([c for c in none if c not in GONE], [c for c in none if c in GONE])
    stay2, left2 = ([c for c in strict if c not in GONE], [c for c in strict if c in GONE])
    top = max(stay2, key=won.get)
    f.n("startups", len(stay), r"F:^(\d+)", r"H:^(\d+)", rule=len(stay2), why=UNCLEAR)
    f.n("left out", len(left), r"F:list: (\d+)", rule=len(left2), why=UNCLEAR)
    f.n("threshold, $M", 1, r"F:\$(\d+)M or more", r"H:\$(\d+)M")
    f.n("largest", CO.name[top], r"F:largest is ((?:(?!, with).)+)")
    f.n("largest amount", money(won[top]), r"F:with (\$\d+M)")
    f.records("startups", stay, "a", 1, rule=stay2, why=UNCLEAR)
    f.records("left out", left, "left_out_moved_sold_public_or_closed", 1, rule=left2, why=UNCLEAR)
    backed = set(LINK[LINK.relation.isin(["portfolio", "round_participant", "round_lead"])].company_id) & set(stay2)
    f.fact(f"{len(backed)} of the {len(stay2)} are on an investor's portfolio page or in a round, so equity is likely but unseen")


def quietmoney(f):
    start = months(FORM_D_END, -24)
    raises = EQUITY[EQUITY.has_formd & ~EQUITY.has_announcement & (EQUITY.date > start) & (EQUITY.date <= FORM_D_END)]
    announced = set(ROUND[ROUND.has_announcement].company_id)
    rest = raises[~raises.company_id.isin(announced)]
    quiet, left = rest[~rest.company_id.isin(GONE)], rest[rest.company_id.isin(GONE)]
    top = quiet.loc[quiet.amount.idxmax()]
    total = quiet.amount.sum()
    f.n("startups", quiet.company_id.nunique(), r"F:^(\d+)", r"H:^(\d+)")
    f.n("raises", len(quiet), r"F:reported (\d+) equity")
    f.n("reported sold", money(total), r"F:report (\$[\d.]+B) sold", r"H:(\$[\d.]+B)")
    f.n("largest", CO.name[top.company_id], r"F:largest is (.+?)'s \$")
    f.n("largest amount", money(top.amount), r"F:'s (\$\d+M)")
    f.n("total without it", money(total - top.amount), r"F:total is (\$[\d.]+B)")
    f.n("raises left out, announced at another time", len(raises) - len(rest), r"F:Left out: (\d+)")
    f.n("raises left out, gone", len(left), r"F:and (\d+) by startups")
    f.n("window", f"24 months to {day(FORM_D_END)}", r"F:(24 months to \w+ \d+, \d+)")
    f.records("raises", quiet.round_id, "a")
    f.records("left out, announced", raises[raises.company_id.isin(announced)].round_id, "left_out_startup_has_an_announced_round")
    f.records("left out, gone", left.round_id, "left_out_moved_sold_public_or_closed")
    raw = q(f"""select f.total_offering::bigint o, f.total_sold s from raw.formd f join co on co.name = '{CO.name[top.company_id].replace("'", "''")}'
                where lower(f.name) like lower(co.name) || '%' order by f.filing_date""")
    before = raw.o.iloc[:-1].max()
    f.fact(f"the largest raise is one filing: ${int(raw.s.iloc[-1]):,} sold of ${int(raw.o.iloc[-1]):,} offered. The most it had ever offered "
           f"before is ${int(before):,}. With two decimals the figures read ${raw.s.iloc[-1] / 100:,.2f} and ${raw.o.iloc[-1] / 100:,.2f}, so a lost "
           "decimal point must be ruled out before it is named")
    backed = set(LINK[LINK.relation == "portfolio"].company_id) & set(quiet.company_id)
    f.fact(f"{len(backed)} of {quiet.company_id.nunique()} are listed on an investor's own portfolio page, so they are not unknown")


def leads(f):
    start = months(AS_OF, -24)
    dated = [r for r in LEADS if pd.notna(BY_ID.date[r])]
    inside = [r for r in dated if start < BY_ID.date[r] <= AS_OF]
    unclear = [r for r in LEADS if pd.isna(BY_ID.date[r])] + [r for r in dated if BY_ID.date[r] <= start < latest_day(r)]
    n = Counter(i for r in inside for i in LEADS[r])
    (top, k), (_, second) = n.most_common(2)
    mine = [r for r in inside if top in LEADS[r]]
    f.n("lead", INVESTOR.name[top], r"F:^(.+?) is named", r"H:^(.+?) is named")
    f.n("rounds led", k, r"F:lead in (\d+)", r"H:lead in (\d+)")
    f.n("startups", len({BY_ID.company_id[r] for r in mine}), r"F:rounds of (\d+)")
    f.n("rounds naming a lead", len(inside), r"F:(\d+) tracked rounds in that time")
    f.n("could not be placed", len(unclear), r"F:; (\d+) more")
    f.n("window", f"24 months to {day(AS_OF)}", r"F:(24 months to \w+ \d+, \d+)")
    f.n("window", "24 months", r"H:(24 months)")
    f.records("led", mine, "led_by:" + top)
    f.records("rounds naming a lead", inside, "rounds_naming_a_lead")
    f.records("could not be placed", unclear, "lead_rounds_with_no_usable_date")
    f.fact(f"the next investor leads {second}; only {len(inside)} of {((ROUND.date > start) & (ROUND.date <= AS_OF)).sum()} "
           "tracked rounds in the window name a lead at all")


def named_share():
    return pct(ROUND.round_id.isin(NAMED_IN).sum(), len(ROUND))


def pairs(f):
    together = defaultdict(set)
    for r, inv in NAMED_IN.items():
        for p in combinations(sorted(inv), 2):
            together[p].add(BY_ID.company_id[r])
    most = max(map(len, together.values()))
    best = {p: c for p, c in together.items() if len(c) == most}
    f.n("pairs", len(best), r"F:^(\d+)", r"H:^(\d+)")
    f.n("startups each", most, r"F:rounds of (\d+)", r"H:rounds of (\d+)")
    names = "; ".join(sorted(" and ".join(INVESTOR.name[i] for i in p) for p in best))
    f.n("names", names, r"F:has more: (.+?)\. Only")
    f.n("rounds that name an investor, %", named_share(), r"F:Only (\d+)%")
    f.records("pairs", {("|".join(p), c) for p, cs in best.items() for c in cs}, "a", (0, 1))


def again(f):
    lo, hi = months(FORM_D_END, -84), months(FORM_D_END, -24)

    def run(floor):
        out = {}
        for c, g in RAISE_DATES.groupby("company_id"):
            first = g.date.iloc[0]
            if lo < first <= hi:
                nxt = [d for d in g.date if (d - first).days > floor and d <= months(first, 24)]
                out[c] = (min(nxt) - first).days if nxt else None
        return out, [v for v in out.values() if v is not None]
    mine, w = run(0)
    rule, w2 = run(30)
    why = "the site treats a second raise within 30 days of the first as the same raise; the sentence does not say so"
    f.n("startups", len(mine), r"F:of (\d+) tracked", r"H:of (\d+)")
    f.n("raised again", len(w), r"F:^(\d+)", r"H:^(\d+)", rule=len(w2), why=why)
    f.n("share", pct(len(w), len(mine)), r"F:\((\d+)%\)", rule=pct(len(w2), len(rule)), why=why)
    f.n("median wait, months", in_months(statistics.median(w)), r"F:was (\d+) months", rule=in_months(statistics.median(w2)), why=why)
    f.n("first raises from", day(lo + pd.Timedelta(days=1)), r"F:sold from (\w+ \d+, \d+)")
    f.n("first raises to", day(hi), r"F:\d{4} to (\w+ \d+, \d+)")
    f.n("follow-up, months", 24, r"F:within (\d+) months", r"H:within (\d+) months")
    f.records("startups", mine, "a", 1)
    f.records("raised again", [c for c, v in mine.items() if v is not None], "a", 1, keep=lambda r: r[3],
              rule=[c for c, v in rule.items() if v is not None], why=why)


def awardraise(f):
    g = q("""select company_id, min(year(date)) y, count(*) - count(date) undated from analytics.grant join co using (company_id) group by 1""")
    base, hit, before, same = [], [], [], []
    for r in g.dropna(subset=["y"]).itertuples():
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


DATED = ("the site dates an investor by the news item that names it, not by the round: a round of {d} is counted in "
         f"{YEAR} because a later item repeated it")


def newcomers_set():
    """Investors whose every tracked Texas link is a round dated this year, by the round's own date."""
    ok = LINK.round_date.dt.year.eq(YEAR)
    ok2 = LINK.link_date.fillna(LINK.round_date).dt.year.eq(YEAR) & LINK.round_id.notna()
    out = []
    for flag in (ok, ok2):
        first = flag.groupby(LINK.investor_id).all()
        first = set(first.index[first]) - TEXAS
        rows = LINK[LINK.investor_id.isin(first)].drop_duplicates(["investor_id", "company_id"])
        out.append((rows[~rows.investor_id.isin(UNPLACED)], rows[rows.investor_id.isin(UNPLACED)], first))
    return out


def beside(f):
    vals = []
    for placed, _, _ in newcomers_set():
        new = set(placed.investor_id)
        rounds = [r for r, inv in NAMED_IN.items() if inv & new]
        withtx = [r for r in rounds if NAMED_IN[r] & TEXAS]
        vals.append((rounds, withtx, max(Counter(i for r in rounds for i in NAMED_IN[r] & TEXAS).values(), default=0)))
    (rounds, withtx, most), (r2, t2, _) = vals
    old = [r for r in r2 if BY_ID.date[r].year != YEAR]
    why = DATED.format(d=", ".join(f"{BY_ID.date[r]:%B %Y} ({r})" for r in old))
    f.n("rounds", len(rounds), r"F:^(\d+)", r"H:of (\d+)", rule=len(r2), why=why, wrong=True)
    f.n("also name a Texas investor", len(withtx), r"F:(\d+) of them", r"H:^(\d+)", rule=len(t2), why=why, wrong=True)
    f.n("share", pct(len(withtx), len(rounds)), r"F:\((\d+)%\)", rule=pct(len(t2), len(r2)), why=why, wrong=True)
    f.n("year", YEAR, r"F:rounds in (\d{4})")
    f.n("no Texas investor in three or more", "No" if most < 3 else "One or more", r"F:(No) Texas-based investor is in three or more")
    f.n("rounds that name an investor, %", named_share(), r"F:only (\d+)%")
    f.records("rounds", rounds, "a", rule=r2, why=why, wrong=True)
    f.records("with a Texas investor", withtx, "a", keep=lambda r: r[3], rule=t2, why=why, wrong=True)
    open_ = [r for r in rounds if r not in withtx and NAMED_IN[r] & UNPLACED]
    f.fact(f"{len(open_)} of the {len(rounds) - len(withtx)} rounds with no Texas investor name one whose headquarters is unknown, so the "
           f"true share lies anywhere from {pct(len(withtx), len(rounds))}% to {pct(len(withtx) + len(open_), len(rounds))}%")


def newcomers(f):
    (p, u, _), (p2, u2, _) = newcomers_set()
    old = p2[p2.round_date.dt.year != YEAR]
    why = DATED.format(d=", ".join(f"{r.round_date:%B %Y} ({r.investor_id} in {r.round_id})" for r in old.itertuples()))
    tag = lambda x: Counter(MAIN[c] for c in x.company_id)
    named = lambda x: Counter({k: v for k, v in tag(x).items() if k not in (None, "other")})
    label = {i["key"]: i["label"] for i in CORE["industries"]}
    f.n("investors", p.investor_id.nunique(), r"F:^(\d+)", r"H:^(\d+)", rule=p2.investor_id.nunique(), why=why, wrong=True)
    f.n("pairings", len(p), r"F:: (\d+) pairings", rule=len(p2), why=why, wrong=True)
    f.n("startups", p.company_id.nunique(), r"F:with (\d+) startups", rule=p2.company_id.nunique(), why=why, wrong=True)
    most = max(named(p).values())
    tied = [label[k] for k, v in named(p).items() if v == most]
    tied2 = sorted(label[k] for k, v in named(p2).items() if v == max(named(p2).values()))
    f.n("most common named sector", " and ".join(sorted(tied)), r"F:named sector is (.+?) \(", rule=" and ".join(tied2),
        why=f"by the site's own rows {' and '.join(tied2)} tie at {max(named(p2).values())}, and the sentence names one of them; "
            "without the misdated pairing the tie breaks the other way")
    f.n("its pairings", most, r"F:\((\d+) pairings\)", rule=max(named(p2).values()), why=why, wrong=True)
    f.n("no named sector", tag(p)["other"], r"F:; (\d+) pairings are", rule=tag(p2)["other"], why=why, wrong=True)
    f.n("no known headquarters", u.investor_id.nunique(), r"F:Not counted: (\d+)", rule=u2.investor_id.nunique(), why=why, wrong=True)
    f.n("year", YEAR, r"F:time in (\d{4})", r"H:in (\d{4})")
    f.n("rounds that name an investor, %", named_share(), r"F:only (\d+)%")
    key = lambda x: set(zip(x.investor_id, x.company_id))
    f.records("pairings", key(p), "a", (0, 1), rule=key(p2), why=why, wrong=True)
    by_year = EQUITY.assign(y=EQUITY.date.dt.year, named=EQUITY.round_id.isin(NAMED_IN)).groupby("y").named.mean()
    f.fact(f"{pct(by_year[YEAR] * 100, 100)}% of {YEAR} equity rounds name an investor against {pct(by_year[YEAR - 1] * 100, 100)}% in {YEAR - 1}: "
           "'first' partly counts how much was read")


def followon(f):
    later = {c: g for c, g in ROUND[ROUND.amount_kind.isin(RAISE_KINDS) & ROUND.date.notna()].groupby("company_id")}
    cheque, followed, newlead, dropped = [], [], [], []
    tx = LINK[LINK.investor_id.isin(TEXAS)]
    for (i, c), g in tx.groupby(["investor_id", "company_id"]):
        rounds = g[g.round_date.notna()].sort_values("round_date")
        if rounds.empty:
            continue
        rid = rounds.round_id.iloc[0]
        end = latest_day(rid)
        if end > months(FORM_D_END, -24):
            continue
        cheque.append((i, c))
        if rid in YEAR_ONLY:
            dropped.append((i, c))
        nxt = [r.round_id for r in later.get(c, ROUND.iloc[:0]).itertuples() if r.date > end and latest_day(r.round_id) <= months(end, 24)]
        if nxt:
            followed.append((i, c))
            if any(LEADS.get(r, set()) - {i} for r in nxt):
                newlead.append((i, c))
    cut = lambda x: [p for p in x if p not in dropped]
    why = ("the site drops a round as 'known only to the year' when any one of its sources gives only a year, even if another gives "
           f"the exact day: {', '.join('/'.join(p) for p in dropped)}")
    who = lambda x, k: len({p[k] for p in x})
    f.n("first cheques", len(cheque), r"F:^(\d+)", r"H:of (\d+)", rule=len(cut(cheque)), why=why, wrong=True)
    f.n("investors", who(cheque, 0), r"F:by (\d+) Texas", rule=who(cut(cheque), 0), why=why, wrong=True)
    f.n("startups", who(cheque, 1), r"F:into (\d+)", rule=who(cut(cheque), 1), why=why, wrong=True)
    f.n("followed", len(followed), r"F:months\. (\d+) were", r"H:^(\d+)", rule=len(cut(followed)), why=why, wrong=True)
    f.n("share", pct(len(followed), len(cheque)), r"F:\((\d+)%\)", rule=pct(len(cut(followed)), len(cut(cheque))), why=why, wrong=True)
    f.n("later round led by another", len(newlead), r"F:in (\d+) of those", rule=len(cut(newlead)), why=why, wrong=True)
    f.n("follow-up, months", 24, r"F:for (\d+) months", r"F:within (\d+) months", r"H:in (\d+) months")
    f.n("rounds that name an investor, %", named_share(), r"F:only (\d+)%")
    f.records("first cheques", cheque, "a", (0, 1), rule=cut(cheque), why=why, wrong=True)
    f.records("followed", followed, "a", (0, 1), keep=lambda r: r[3], rule=cut(followed), why=why, wrong=True)
    f.fact(f"one follow-on round counts once for each investor before it: by startup it is {who(followed, 1)} of {who(cheque, 1)} "
           f"({pct(who(followed, 1), who(cheque, 1))}%)")


def raise_gaps(floor=30, span=60, cut=None):
    cut = cut or months(FORM_D_END, -60)
    out = []
    for c, g in OFFER.groupby("company_id"):
        rows = list(zip(g.date, g.round_id))
        for (a, ra), (b, rb) in zip(rows, rows[1:]):
            if a < cut and (b - a).days >= max(1, floor) and b <= months(a, span):
                out.append((ra, c, (b - a).days, ra == rb))
    return out


def waiting(one_filing):
    """Startups past the median and past the nine-in-ten mark of their sector; `one_filing`: $1M in one filing, not in all."""
    gaps = raise_gaps()
    days = [g[2] for g in gaps]
    sector = defaultdict(list)
    for g in gaps:
        sector[MAIN[g[1]]].append(g[2])
    allm = (nearest_rank(days, .5), nearest_rank(days, .9))
    mark = {s: (nearest_rank(v, .5), nearest_rank(v, .9)) for s, v in sector.items() if len(v) >= 20 and s not in (None, "other")}
    others = {c: g for c, g in ROUND.groupby("company_id")}
    out = defaultdict(list)
    for c, g in OFFER.groupby("company_id"):
        if c in GONE or not (g.amount.max() if one_filing else g.amount.sum()) >= 1e6:
            continue
        last, rid = g.date.iloc[-1], g.round_id.iloc[-1]
        mid, far = mark.get(MAIN[c], allm)
        o = others[c]
        seen = o.date.isna().any() or any(latest_day(r.round_id) > last for r in o.itertuples() if r.round_id != rid)
        n = (FORM_D_END - last).days
        if mid <= n <= far:
            out["between, seen" if seen else "between"].append(rid)
        elif n > far and FORM_D_END <= months(last, 60):
            out["past, seen" if seen else "past"].append(rid)
    return out, allm


ONE = "the site needs one filing of $1M or more; 'raised $1M or more on Form D' reads as the total of all of them"


def gaps(f):
    got, plain = raise_gaps(), raise_gaps(floor=1)
    days, pdays = [g[2] for g in got], [g[2] for g in plain]
    why = "the site leaves out gaps under 30 days; the sentence does not say so"
    mine, _ = waiting(False)
    rule, _ = waiting(True)
    f.n("gaps", num(len(plain)), r"F:Among ([\d,]+) gaps", rule=num(len(got)), why=why)
    f.n("startups", len({g[1] for g in plain}), r"F:raises by (\d+)", rule=len({g[1] for g in got}), why=why)
    f.n("median, months", in_months(nearest_rank(pdays, .5)), r"F:half closed within (\d+)", r"H:came within (\d+)",
        rule=in_months(nearest_rank(days, .5)), why=why)
    f.n("nine in ten, months", in_months(nearest_rank(pdays, .9)), r"F:9 in 10 within (\d+)", r"H:9 in 10 within (\d+)",
        rule=in_months(nearest_rank(days, .9)), why=why)
    f.n("nine in ten", "9 in 10", r"F:(9 in 10)", r"H:(9 in 10)")
    f.n("raises before", day(months(FORM_D_END, -60)), r"F:starting before (\w+ \d+, \d+)")
    f.n("longest gap, months", 60, r"F:closing within (\d+)")
    f.n("threshold, $M", 1, r"F:\$(\d+)M")
    f.n("as of", day(FORM_D_END), r"F:as of (\w+ \d+, \d+)")
    f.n("startups between the marks", len(mine["between"]), r"F:(\d+) startups that raised", rule=len(rule["between"]), why=ONE)
    f.n("left out", len(mine["between, seen"]), r"F:Left out: (\d+)", rule=len(rule["between, seen"]), why=ONE)
    f.records("between the marks", mine["between"], "a", rule=rule["between"], why=ONE)
    f.records("left out", mine["between, seen"], "left_out_later_or_undated_round", rule=rule["between, seen"], why=ONE)
    key = lambda g: Counter((c, d) for _, c, d, _ in g)
    site = Counter((r[1], r[2]) for r in f.f["sides"]["also"]["gaps_measured"]["rows"])
    LISTS.append(dict(finding=f.key, what="gaps measured", printed=sum(site.values()), mine=len(plain),
                      only_mine=[], only_site=[str(k) for k in site - key(plain)],
                      verdict="match" if key(plain) == site else "unstated rule" if key(got) == site else "MISMATCH", why=why))
    long_cut = months(FORM_D_END, -120)
    wide = [g[2] for g in raise_gaps(span=120, cut=long_cut)]
    f.fact(f"the five-year cap makes the mark: allow ten years (raises before {day(long_cut)}) and 9 in 10 take up to "
           f"{in_months(nearest_rank(wide, .9))} months, not {in_months(nearest_rank(days, .9))}")
    f.fact(f"{sum(g[3] for g in got)} of the gaps lie between two filings the site itself shows as one round")


def quiet(f):
    mine, allm = waiting(False)
    rule, _ = waiting(True)
    f.n("startups", len(mine["past"]), r"F:^(\d+)", r"H:^(\d+)", rule=len(rule["past"]), why=ONE)
    f.n("left out", len(mine["past, seen"]), r"F:Left out: (\d+)", rule=len(rule["past, seen"]), why=ONE)
    f.n("statewide mark, months", in_months(allm[1]), r"F:no more than (\d+) months\. Left")
    f.n("longest wait, months", 60, r"F:no more than (\d+) months, as of")
    f.n("nine in ten", "9 in 10", r"F:than (9 in 10)", r"F:Statewide, (9 in 10)", r"H:(9 in 10)")
    f.n("threshold, $M", 1, r"F:\$(\d+)M")
    f.n("as of", day(FORM_D_END), r"F:as of (\w+ \d+, \d+)")
    f.records("startups", mine["past"], "a", rule=rule["past"], why=ONE)
    f.records("left out", mine["past, seen"], "left_out_later_or_undated_round", rule=rule["past, seen"], why=ONE)


def programs(f):
    here = set(q("select slug from raw.program_index where hq_state = 'TX'").slug)
    names = q("select slug, name, hq_state from raw.program_index").set_index("slug")
    m = q("select distinct company_id, program, year from analytics.program_membership join co using (company_id) where year is not null")
    m = m[m.year.isin(COHORT_YEARS)]

    def run(x):
        first = x.groupby("company_id").year.min().astype(int)
        return list(first.index), [c for c, y in first.items() if RAISE_YEARS.get(c, set()) & {y + 1, y + 2}], x.program.nunique()
    (base, hit, n), (base2, hit2, n2) = run(m[m.program.isin(here)]), run(m)
    away = sorted(set(m.program) - here)
    why = "not all are Texas programs: " + ", ".join(
        f"{names.name[s]}" + (f" [{names.hq_state[s]}]" if pd.notna(names.hq_state[s]) and names.hq_state[s] else "") for s in away)
    f.n("startups", len(base), r"F:of (\d+) tracked", r"H:of (\d+)", rule=len(base2), why=why, wrong=True)
    f.n("raised in the two years after", len(hit), r"F:^(\d+)", r"H:^(\d+)", rule=len(hit2), why=why, wrong=True)
    f.n("share", pct(len(hit), len(base)), r"F:\((\d+)%\)", rule=pct(len(hit2), len(base2)), why=why, wrong=True)
    f.n("programs", n, r"F:cohort of (\d+)", rule=n2, why=why, wrong=True)
    f.n("cohort years", f"{min(COHORT_YEARS)} to {max(COHORT_YEARS)}", r"F:from (\d+ to \d+)")
    f.records("startups", base, "a", 1, rule=base2, why=why, wrong=True)
    f.records("raised", hit, "a", 1, keep=lambda r: r[3], rule=hit2, why=why, wrong=True)


def funds(f):
    start = months(FORM_D_END, -12)
    x = q("""select cik, min(filing_date) d, max(coalesce(total_sold, 0)) sold from raw.formd
             where fund_type = 'Venture Capital Fund' and state = 'TX' group by 1""")
    x = x[(x.d > start) & (x.d <= FORM_D_END)]
    f.n("funds", len(x), r"F:^(\d+)", r"H:^(\d+)")
    f.n("reported $0", (x.sold == 0).sum(), r"F:(\d+) of them")
    f.n("nothing sold", "$0", r"F:reported (\$0)")
    f.n("reported sold", money(x.sold.sum()), r"F:reported (\$[\d.]+B)")
    f.n("window", f"12 months to {day(FORM_D_END)}", r"F:(12 months to \w+ \d+, \d+)")
    f.n("window", "12 months", r"H:(12 months)")
    f.records("funds", x.cik.astype(str), "a")
    older = q("select cik, min(filing_date) d from raw.formd group by 1").set_index("cik").d
    f.fact(f"{(older[x.cik] <= start).sum()} of the {len(x)} had already filed a Form D without that tick, so 'first filed a Form D' "
           "is true only as a venture capital fund")


RUN = {
    "awards.no_equity.sector.health-bio": awards_sector("health-bio"), "awards.no_equity.sector.defense": awards_sector("defense"),
    "quietmoney.texas": quietmoney, "syndicates.leads.texas": leads, "syndicates.pairs.texas": pairs, "again.texas": again,
    "awards.list.texas": awards_list, "awardraise.texas": awardraise, f"beside.texas.{YEAR}": beside, "followon.texas": followon,
    "gaps.texas": gaps, "programs.texas": programs, "funds.filed.texas.12m": funds, f"newcomers.{YEAR}.texas": newcomers,
    "quiet.texas": quiet,
}


# ---------------------------------------------------------------- thirty random numbers from core.json

def random_thirty():
    rnd, out = random.Random(SEED), []
    frame = lambda k: pd.DataFrame(CORE[k]["rows"], columns=CORE[k]["cols"])
    C, I, R, L, G = map(frame, ("companies", "investors", "rounds", "links", "grants"))
    R["id"], G["id"], L["co"], L["inv"] = R.c.map(C.id), G.c.map(C.id), L.c.map(C.id), L.i.map(I.id)
    sure = set(C.id[C.label < 2])                               # 0 verified, 1 likely, 2 unconfirmed
    rel = CORE["meta"]["vocab"]["relations"]
    iso = lambda d: "" if d is None or pd.isna(d) else str(d)[:10]

    def add(kind, who, what, printed, mine, why=""):
        ok = abs(printed - mine) < 1 if isinstance(printed, (int, float)) and isinstance(mine, (int, float)) else printed == mine
        out.append(dict(kind=kind, who=who, what=what, printed=printed, mine=mine, verdict="match" if ok else "MISMATCH", why="" if ok else why))

    # METHODOLOGY: "Rounds with no date are listed on profiles and left out of totals."
    db = q("""select company_id, coalesce(sum(amount) filter (amount_kind = 'equity' and date is not null), 0)::double eq,
                     coalesce(sum(amount) filter (amount_kind = 'equity' and date is null), 0)::double undated,
                     count(*) filter (amount_kind in ('equity', 'mixed', 'undisclosed')) n, max(date) d from analytics.round group by 1""").set_index("company_id")
    undated_why = "the profile total includes equity rounds with no date, which METHODOLOGY says are left out of totals"
    pool = sorted(c for c in sure if c in db.index)
    card = C.set_index("id")
    last = R.dropna(subset=["date"]).groupby("id").date.max()
    for c in rnd.sample(pool, 10):
        add("startup", c, "equity total", float(card.equity[c]), float(db.loc[c, "eq"]), undated_why)
        add("startup", c, "rounds", int(card.n_rounds[c]), int(db.loc[c, "n"]))
        add("startup", c, "latest round", iso(last.get(c)), iso(db.loc[c, "d"]))
    off = [c for c in db.index if c in card.index and abs(card.equity[c] - db.loc[c, "eq"]) >= 1]
    NOTES.append(f"startup equity totals, all {len(card):,} checked: {len(off)} differ, all because undated rounds are included "
                 f"(${sum(db.loc[c, 'undated'] for c in off) / 1e9:.2f}B)" if off else f"startup equity totals: all {len(card):,} agree")

    mine = q("""select investor_id, count(distinct company_id) startups,
                       count(distinct round_id) filter (relation in ('round_participant', 'round_lead')) rounds,
                       count(distinct round_id) filter (relation = 'round_lead') leads
                from analytics.participation join co using (company_id) where metro is not null group by 1""").set_index("investor_id")
    s = L[L.co.isin(sure)]
    site_r = s[s.rel.isin([rel.index("round_participant"), rel.index("round_lead")])].groupby("inv")["round"].nunique()
    site_l = s[s.rel == rel.index("round_lead")].groupby("inv")["round"].nunique()
    icard = I.set_index("id")
    for i in rnd.sample(sorted(set(mine.index[mine.rounds > 0]) & set(icard.index)), 10):
        add("investor", i, "tracked Texas startups", int(icard.n_tx[i]), int(mine.startups[i]))
        add("investor", i, "rounds named in", int(site_r.get(i, 0)), int(mine.rounds[i]))
        add("investor", i, "rounds led", int(site_l.get(i, 0)), int(mine.loc[i, "leads"]))

    # Totals: the page adds these up from core.json, so "printed" is the same sum over its rows.
    metros, inds = [m["key"] for m in CORE["metros"]], [i["key"] for i in CORE["industries"]]
    y0 = CORE["meta"]["start_year"]
    eq = R[(R.kind == "equity") & R.id.isin(sure) & R.date.notna()]
    eq = eq[eq.date.str[:4].astype(int) >= y0]
    has = {**{("metro", m): set(C.id[C.metro == k]) for k, m in enumerate(metros)},
           **{("industry", m): set(C.id[C.inds.apply(lambda v, k=k: k in v)]) for k, m in enumerate(inds)}}
    where = {"metro": lambda k: f"metro = '{k}'", "industry": lambda k: f"list_contains(industries, '{k}') and metro is not null",
             "year": lambda k: f"year(r.date) = {k} and metro is not null"}
    choices = [(g, k, w) for g, k in [*has, *(("year", y) for y in range(y0, YEAR + 1))]
               for w in ("equity raised", "equity rounds", "startups" if g != "year" else "awards")]
    for g, k, w in rnd.sample(choices, 10):
        rows = eq[eq.id.isin(has[g, k])] if g != "year" else eq[eq.date.str[:4] == str(k)]
        if w == "startups":
            printed = len(has[g, k] & sure)
            m = q(f"select count(*) n from co where {where[g](k)}").n[0]
        elif w == "awards":
            printed = int((G.id.isin(sure) & (G.date.str[:4] == str(k))).sum())
            m = q(f"select count(*) n from analytics.grant r join co using (company_id) where {where[g](k)}").n[0]
        else:
            printed = float(rows.amount.sum()) if w == "equity raised" else len(rows)
            x = q(f"""select coalesce(sum(r.amount), 0) a, count(*) n from analytics.round r join co using (company_id)
                      where amount_kind = 'equity' and r.date >= '{y0}-01-01' and {where[g](k)}""")
            m = float(x.a[0]) if w == "equity raised" else int(x.n[0])
        add("total", f"{g} {k}", w, printed, m if isinstance(m, float) else int(m))
    return out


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
                 + (f"; not {len(off)}, such as {', '.join(off[:6])}" if off else ""))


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
    thirty = random_thirty()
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
    print("\nThirty random site numbers, seed", SEED)
    for r in thirty:
        print(f"  {r['verdict']:9} {r['kind']:9} {r['who']:45} {r['what']:23} printed {r['printed']!s:>14}  mine {r['mine']!s:>14}  {r['why']}")
    print("\nNotes")
    for n in NOTES:
        print(" -", n)


if __name__ == "__main__":
    main()
