"""The insight engine: statements the tracked records support, each with the tests it passed.

Every candidate is computed by code from the analytics tables, turned into a sentence by a fixed template,
and shipped only if it clears every gate below. Candidates that fail are written to ops/insights/rejected.csv
with the gate that stopped them. Nothing here predicts, explains a cause or advises, and no model writes a
number, a reason or an alternative explanation.

Gates (ops/insights/SCHEMA.md has the exact rules)
  1 size          at least 1.5 times, or 10 percentage points, away from its comparison
  2 evidence      at least 20 records on each side, or a plainly labelled single-fact item
  3 noise         survives Benjamini-Hochberg across every comparison tried in the run, and its interval,
                  widened for that selection, excludes no difference
  4 collecting    holds on SEC Form D alone (or is computed on it); if that cannot be tested, a comparison
                  does not ship and a single fact says so in its own sentence
  5 one_company   holds without the largest round
  6 time          a recent period is compared with the earlier one as it stood at the same point after its end
  7 corrections   does not flip if up to $400M of equity moves (double counts are being corrected elsewhere)
"""
from __future__ import annotations

import csv
import json
import math
import random
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from statistics import median
from typing import Callable

import numpy as np

from . import config, geo
from . import insight_stats as st
from .build import _js, _records
from .classify import TAXONOMY
from .export import stage_bucket
from .rounds import date_precision

METHOD_VERSION = "2.1"
SECOND_SET = "2.0"                # the method version that added the second set of questions; its families rank as new
MIN_N = 20                      # gate 2
RATIO, POINTS = 1.5, 10.0       # gate 1
Q = 0.05                        # gate 3: false-discovery rate across everything tried
CORRECTION_BUDGET = 400e6       # gate 7
WINDOWS = (12, 24)              # months, each compared with the same length before it
PRESENT_MONTHS = 24             # "now" for comparisons between groups
PAIR_MIN = 3                    # co-investor pairs need this many startups in common
SHARED_FILER_CAP = 10           # a person signing for funds under more than this many names is an administrator, not a manager
OUT_DIR = config.ROOT / "ops" / "insights"
SKIP_SCOPES = {"other", "rest-of-texas", None}

PASS, FAIL, NA, SAID = "pass", "fail", "not_applicable", "disclosed"

# What else could explain a finding. Chosen by rule from this list; never written per finding.
ALTERNATIVES = {
    "late_filings": "Some recent raises are not filed yet. The earlier period is counted as it stood at the same point, which allows for this only if filing habits did not change.",
    "who_files": "Form D shows only raises whose issuer filed one. Startups that raise without filing are not seen, and the share that files may differ between the groups or periods compared.",
    "national": "Nothing here compares Texas with other states, so the same thing may be true everywhere.",
    "mix": "The kinds of startups raising may differ between the two sides (age, sector, size), rather than like-for-like startups behaving differently.",
    "address": "A filing address can be a lawyer's or agent's office, so a few startups sit in the wrong metro.",
    "classification": "Sectors come from keyword rules; the main tag was reasonable for 84 of 100 checked, so some startups sit in the wrong sector.",
    "few_large": "Dollar totals move with a handful of very large rounds; counts and medians are steadier.",
    "tracked_only": "Only startups that meet the tracked definition are counted, and the list is known to be incomplete.",
    "untracked_equity": "No tracked equity means none in Form D or in the news we collected. Some of these startups have raised money that no public source here shows.",
    "award_types": "Research awards favour some sectors (health, defence, space), so a sector's share reflects where agencies spend as well as how startups fund themselves.",
    "news_uneven": "Rounds that name investors come from news collected unevenly across metros and years, so who appears depends partly on what was read.",
    "named_share": "Most tracked rounds name no investor at all, so this describes the minority that do.",
    "first_seen": "First means first in these records. An earlier Texas deal may exist that no collected source names.",
    "exit_unseen": "A startup that was acquired or closed without a public report still counts here as not having raised.",
    "spv_series": "Many fund filings are single-deal vehicles or series of one manager, so a count of funds says little about the number of investors.",
    "manager_key": "Managers are told apart by the officers and directors their filings share. Two firms that share a person count as one, and one firm that changes all its signers counts as two.",
    "fund_label": "A fund is counted when its filing ticks Venture Capital Fund, which filers apply loosely.",
    "stage_wording": "Stage is as worded in the announcement and is never inferred from the amount; most rounds state none.",
    "amount_reported": "A Form D reports the amount sold when it was filed; later sales appear only if the issuer amends.",
}
SOURCES = {"formd": "SEC Form D data sets", "awards": "SBIR.gov, NIH RePORTER, NSF, USAspending and State of Texas award records",
           "news": "News and press releases", "programs": "Accelerator, incubator and competition lists", "portfolio": "Investors' own portfolio pages", "adv": "SEC Form ADV", "census": "U.S. Census Bureau"}


# ---- small helpers -----------------------------------------------------------------------------------
def months_before(d: date, n: int) -> date:
    y, m = divmod(d.year * 12 + d.month - 1 - n, 12)
    last = [31, 29 if y % 4 == 0 and (y % 100 or y % 400 == 0) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m]
    return date(y, m + 1, min(d.day, last))


def usd(x: float) -> str:
    if x >= 1e9:
        return f"${x / 1e9:.1f}B".replace(".0B", "B")
    if x >= 1e6:
        return f"${x / 1e6:.1f}M".replace(".0M", "M") if x < 1e7 else f"${x / 1e6:.0f}M"
    return f"${x / 1e3:.0f}K"


def day(d: date) -> str:
    return f"{d.strftime('%B')} {d.day}, {d.year}"


def num(n: int) -> str:
    return f"{n:,}"


def pct(x: float) -> str:
    return f"{100 * x:.0f}%"


def times(x: float) -> str:
    return f"{x:.1f} times"


def size_ok(kind: str, effect: float, shares: tuple[float, float] | None = None) -> bool:
    """Gate 1. Ratios need 1.5 times either way; shares need 10 points, or one share 1.5 times the other."""
    if effect is None or (isinstance(effect, float) and math.isnan(effect)):
        return False
    if kind == "proportion":
        if abs(effect) >= POINTS:
            return True
        if shares and min(shares) > 0:
            return max(shares) / min(shares) >= RATIO
        return bool(shares) and max(shares) > 0 and min(shares) == 0
    return effect >= RATIO or effect <= 1 / RATIO


def direction(kind: str, effect: float) -> int:
    null = 0.0 if kind == "proportion" else 1.0
    return (effect > null) - (effect < null)


# ---- data ----------------------------------------------------------------------------------------------
@dataclass
class Data:
    as_of: date                 # newest retrieval date in the build
    cutoff: date                # last filing date in the Form D extract
    companies: dict             # company_id -> dict (tracked startups only)
    offerings: list             # Form D equity offerings of tracked startups, one per offering
    rounds: list                # reconciled equity rounds from every source
    grants: list
    links: list                 # investor <-> startup statements
    investors: dict
    funds: list
    metro_names: dict = field(default_factory=dict)
    sector_names: dict = field(default_factory=dict)
    programs: list = field(default_factory=list)      # one row per startup and program with a cohort year: company, program, name, type, year

    def __post_init__(self):
        """Mark each startup's first Form D raise and each fund manager's first filing, once, from the real dates.
        'First' is then a fact about the record, and stays with it when the shuffle test moves dates around."""
        seen = set()
        for o in sorted(self.offerings, key=lambda o: (o["date"], o["event"])):
            if "first" not in o:
                o["first"] = o["company"] not in seen
            seen.add(o["company"])
        if any("manager" not in f for f in self.funds):
            key, shared = fund_managers(self.funds)
            top = max(shared.values(), default=0)
            biggest = {p for p, n in shared.items() if n == top}
            for f in self.funds:
                f.setdefault("manager", key[f["cik"]])
                f.setdefault("shared_filer", bool(biggest & set(f.get("people", ()))))
        for flag, keep in (("first", lambda f: True), ("first_without_filer", lambda f: not f["shared_filer"])):
            seen = set()
            for f in sorted(self.funds, key=lambda f: (f["date"], str(f["cik"]))):
                if keep(f):
                    if flag not in f:
                        f[flag] = f["manager"] not in seen
                    seen.add(f["manager"])
                else:
                    f.setdefault(flag, False)


@dataclass(frozen=True)
class View:
    """Which records a measurement may use. Gates recompute a candidate under a different view."""
    formd_only: bool = False        # ignore everything that is not an SEC Form D
    same_point: bool = True         # count an earlier period only from filings that existed at the same lag
    with_unconfirmed: bool = False  # add startups labelled UNCONFIRMED
    without_shared_filer: bool = False  # drop every fund signed by the largest shared filer (an administrator)
    blind_sector: bool = False      # sectors as the rules give them without the Form D industry group


@dataclass
class Side:
    label: str
    rows: list                      # (record_id, company_id, amount or None, flag or None)

    @property
    def n(self) -> int:
        return len(self.rows)

    @property
    def x(self) -> int:
        return sum(1 for r in self.rows if r[3])

    @property
    def amounts(self) -> list:
        return [r[2] for r in self.rows if r[2]]


@dataclass
class Measure:
    a: Side
    b: Side | None = None
    extra: dict = field(default_factory=dict)


@dataclass
class Candidate:
    id: str
    family: str
    audience: list
    question: str
    template: str
    kind: str                        # count_ratio | proportion | median_ratio | sum_ratio | fact
    scope: dict
    window: dict
    measure: Callable[[View], Measure | None]
    sources: list
    alternatives: list
    record_type: str = "rounds"      # what the row ids are: rounds | companies | funds | investors | grants
    period: bool = False             # compares two periods
    group: bool = False              # compares two groups
    native_formd: bool = False       # computed on Form D alone
    formd_testable: bool = False     # measure() honours View.formd_only
    correction: str = "none"         # how $400M could move it: dollars | median | flagged | none
    concentration: bool = False      # the finding is itself about one record
    startups: bool = True            # rows are startups or their rounds (so the unconfirmed check applies)
    shared_filer: bool = False       # fund findings: must also hold without the largest shared filer's funds
    fact_gates: Callable | None = None   # single facts: measure -> {gate: (status, detail)}
    describe: Callable | None = None     # measure, stat -> dict of template values
    seen: Callable | None = None         # measure -> coverage dict
    since: str = "1.1"               # the method version in which this family was first tried
    even_source: str | None = None   # gate 4: what evenly collected source the measure is computed on, when not Form D alone
    uneven: str | None = None        # gate 4: why the measure rests on unevenly collected sources, when the usual sentence does not fit
    blind_sector: bool = False       # gate 4: one side counts whether a startup has a Form D at all, so a sector scope is also tested on tags made without Form D


def load(con) -> Data:
    metros = geo.metros()
    comps = {}
    for c in _records(con, """SELECT company_id, name, metro, industries, label, status, equity_total, grant_total, n_rounds, n_grants, moved_out,
                                     lat IS NOT NULL AS on_map
                              FROM analytics.company WHERE tracked"""):
        comps[c["company_id"]] = {"id": c["company_id"], "name": c["name"], "metro": c["metro"], "sector": (c["industries"] or [None])[0],
                                  "headline": c["label"] in ("VERIFIED", "LIKELY"), "status": c["status"], "equity": c["equity_total"] or 0,
                                  "grants": c["grant_total"] or 0, "moved_out": bool(c["moved_out"]), "on_map": bool(c["on_map"])}
    for cid, tag in blind_sectors(con, comps).items():
        comps[cid]["sector_blind"] = tag
    rounds, round_of_event = [], {}
    # every source event of a round: its date (a Form D's is the day of first sale) and, for a collected announcement, the collector's note
    events = {e: (d, (_js(x).get("notes") or "") if t == "round" else "") for e, t, d, x in
              con.execute("SELECT event_id, type, event_date, detail FROM clean.event WHERE type IN ('round', 'formd')").fetchall()}
    names = defaultdict(list)
    for p in _records(con, "SELECT investor_id, round_id, relation FROM analytics.participation WHERE round_id IS NOT NULL"):
        names[p["round_id"]].append((p["investor_id"], p["relation"] == "round_lead"))
    for r in _records(con, "SELECT * FROM analytics.round ORDER BY date NULLS FIRST, round_id"):
        if r["company_id"] not in comps:
            continue
        srcs = json.loads(r["sources"])
        said, dated_by = [], []
        for e in json.loads(r["event_ids"]):
            round_of_event[e] = (r["round_id"], r["amount_kind"])
            if e in events:
                said.append(events[e])
        rounds.append({"precision": round_precision(r["date"], said), "dates": sorted({d for d, _ in said if d}),
                       "secondary": any(re.search(r"\bsecondar", n, re.I) for _, n in said), "formd_amount": None,
                       "id": r["round_id"], "company": r["company_id"], "date": r["date"], "amount": r["amount"], "kind": r["amount_kind"],
                       "stage": stage_bucket(r["stage"]), "formd": bool(r["has_formd"]), "announced": bool(r["has_announcement"]),
                       "investors": sorted({i for i, _ in names[r["round_id"]]}), "leads": sorted({i for i, lead in names[r["round_id"]] if lead}),
                       "url": next((s["source_url"] for s in srcs if s["type"] == "round"), srcs[0]["source_url"] if srcs else None)})
    offerings = []
    for e in _records(con, """SELECT e.event_id, m.entity_id AS company_id, e.event_date, e.amount, e.detail, e.source_url
                              FROM clean.event e JOIN analytics.entity_map m ON m.mention_id = e.mention_id
                              WHERE e.type = 'formd' AND e.amount_kind = 'equity' AND e.event_date IS NOT NULL ORDER BY e.event_id"""):
        rid, kind = round_of_event.get(e["event_id"], (None, None))
        if e["company_id"] not in comps or kind != "equity":
            continue
        d = _js(e["detail"])
        hist = sorted((date.fromisoformat(f), a or 0) for f, a in d.get("history", []))
        filed = date.fromisoformat(d["filed"]) if d.get("filed") else (hist[0][0] if hist else e["event_date"])
        offerings.append({"id": rid, "event": e["event_id"], "company": e["company_id"], "date": e["event_date"], "filed": filed,
                          "history": hist or [(filed, e["amount"] or 0)], "amount": e["amount"] or 0, "url": e["source_url"]})
    by_id = {r["id"]: r for r in rounds}
    for o in offerings:                       # what the issuer itself reported selling: primary money by definition
        r = by_id[o["id"]]
        if o["amount"] and o["amount"] > (r["formd_amount"] or 0):
            r["formd_amount"], r["formd_date"] = o["amount"], o["date"]
    grants = [g for g in _records(con, "SELECT grant_id AS id, company_id AS company, date, amount, source, subtype, source_url AS url FROM analytics.grant")
              if g["company"] in comps]
    links = [l for l in _records(con, "SELECT investor_id AS investor, company_id AS company, relation, round_id, date FROM analytics.participation")
             if l["company"] in comps]
    investors = {i["investor_id"]: {"id": i["investor_id"], "name": i["name"], "region": i["region"], "tx": bool(i["tx_based"]), "type": i["type"]}
                 for i in _records(con, "SELECT investor_id, name, region, tx_based, type FROM analytics.investor")}
    signers = defaultdict(set)
    for cik, people in con.execute("SELECT cik, people FROM raw.formd WHERE fund_type = 'Venture Capital Fund' AND state = 'TX' AND people IS NOT NULL").fetchall():
        signers[cik] |= {re.sub(r"\s+", " ", x).strip().lower() for x in people.split("|") if x.strip()}
    funds = funds_once(_records(con, "SELECT cik, name, city, metro, date, amount, target, source_url AS url FROM analytics.fund WHERE date IS NOT NULL ORDER BY date, cik"), signers)
    # a fund whose first Form D of any kind is older than its first one ticking Venture Capital Fund
    older = {c for (c,) in con.execute("""SELECT cik FROM raw.formd GROUP BY 1
                                          HAVING min(filing_date) < min(filing_date) FILTER (WHERE fund_type = 'Venture Capital Fund')""").fetchall()}
    for f in funds:
        f["filed_before"] = f["cik"] in older
    cutoff = con.execute("SELECT max(filing_date) FROM raw.formd").fetchone()[0]
    as_of = con.execute("SELECT max(retrieved_at) FROM clean.mention").fetchone()[0]
    programs = []
    if _has(con, "analytics", "program_membership"):
        programs = [p for p in _records(con, """SELECT m.company_id AS company, m.program, min(CAST(m.year AS INTEGER)) AS year, any_value(p.type) AS type, any_value(p.name) AS name,
                                                       any_value(p.hq_state) AS state
                                                FROM analytics.program_membership m LEFT JOIN raw.program_index p ON p.slug = m.program
                                                WHERE m.year IS NOT NULL GROUP BY m.company_id, m.program ORDER BY m.program, m.company_id""") if p["company"] in comps]
    return Data(as_of=as_of, cutoff=cutoff, companies=comps, offerings=offerings, rounds=rounds, grants=grants, links=links, programs=programs,
                investors=investors, funds=funds, metro_names={k: v["name"] for k, v in metros.items()}, sector_names=dict(TAXONOMY))


def _has(con, schema: str, table: str, column: str | None = None) -> bool:
    q = "SELECT count(*) FROM information_schema.columns WHERE table_schema = ? AND table_name = ?" + (" AND column_name = ?" if column else "")
    return bool(con.execute(q, [schema, table] + ([column] if column else [])).fetchone()[0])


def blind_sectors(con, comps: dict) -> dict:
    """Each tracked startup's main sector as the keyword rules give it without the SEC Form D industry group.
    The published tag is rebuilt first, from the same stored records and by the same call as the build makes; if that does
    not reproduce it, the blind tag could not be trusted either, so the run stops."""
    if not _has(con, "clean", "mention", "sector_hint"):
        return {}
    import csv as _csv
    from .classify import classify
    from .names import normalize_name
    path = config.CURATED / "industry_overrides.csv"
    overrides, read = {}, set()
    if path.exists():
        with path.open(newline="", encoding="utf-8") as fh:
            rows = list(_csv.DictReader(fh))
            overrides = {normalize_name(r["name"]): r["tags"].split("|") for r in rows}
            read = {normalize_name(r["name"]) for r in rows if r["basis"].startswith("Read on ")}
    mentions = {m["mention_id"]: m for m in _records(con, "SELECT mention_id, family, description, sector_hint FROM clean.mention")}
    members, shown = defaultdict(list), {}
    for mid, cid, name in con.execute("SELECT mention_id, entity_id, display_name FROM analytics.entity_map WHERE kind = 'company'").fetchall():
        if cid in comps:
            members[cid].append(mid)
            shown[cid] = name
    events = defaultdict(list)
    for e in _records(con, "SELECT mention_id, type, detail FROM clean.event WHERE type IN ('grant', 'formd')"):
        events[e["mention_id"]].append((e["type"], _js(e["detail"])))
    out, wrong = {}, []
    for cid, mids in members.items():
        ms = [mentions[i] for i in sorted(mids)]
        evs = [e for m in ms for e in events[m["mention_id"]]]
        grants = [d for t, d in evs if t == "grant"]
        text = " ".join([m["description"] or "" for m in ms]) + " " + " ".join(f"{d.get('title') or ''}. {(d.get('abstract') or '')[:400]}" for d in grants[-6:])
        hints = [m["sector_hint"] for m in ms if m["sector_hint"] and m["family"] != "federal_awards"]
        agencies = Counter(d.get("agency") for d in grants if d.get("agency"))
        groups = sorted({d.get("industry_group") for t, d in evs if t == "formd" and d.get("industry_group")})

        def tag(formd_groups):
            tags = classify(text, hints, agencies, formd_groups, name=shown[cid])
            named = normalize_name(shown[cid])
            return (overrides.get(named, tags) if tags == ["other"] or named in read else tags)[0]
        if tag(groups) != comps[cid]["sector"]:
            wrong.append(cid)
        out[cid] = tag([])
    if wrong:
        raise ValueError(f"{len(wrong)} published sector tags could not be rebuilt from the stored records, for example {wrong[:3]}")
    return out


def filing_lag(data: Data) -> dict:
    """Days from a Form D's date of first sale to its first filing, over offerings whose sale date the pipeline accepted.
    Measured on first sales at least a year before the extract ends, so slow filers are not cut off."""
    lags = sorted((o["filed"] - o["date"]).days for o in data.offerings
                  if o["date"] <= months_before(data.cutoff, 12) and o["date"].year >= config.START_YEAR)
    if not lags:
        return {"n": 0}
    q = lambda p: lags[min(len(lags) - 1, int(p * len(lags)))]  # noqa: E731
    within = lambda d: sum(1 for x in lags if x <= d) / len(lags)  # noqa: E731
    return {"n": len(lags), "median_days": q(0.5), "p90_days": q(0.9), "p95_days": q(0.95), "within_15_days": round(within(15), 3),
            "within_90_days": round(within(90), 3), "within_180_days": round(within(180), 3),
            "basis": "SEC Form D date of first sale against the date of the first filing, tracked equity offerings first sold "
                     f"from {config.START_YEAR} to {months_before(data.cutoff, 12).isoformat()}",
            "note": "The pipeline uses the sale date only when it is 0 to 365 days before the filing; otherwise the filing date stands in, with a lag of zero."}


# ---- measuring -----------------------------------------------------------------------------------------
def evaluate(c: Candidate, m: Measure, level: float = 0.95, with_p: bool = True) -> dict:
    """The statistic for a measurement: effect, interval, p-value, and the two values compared."""
    a, b = m.a, m.b
    if c.kind == "count_ratio":
        s = st.count_ratio(a.n, b.n, level)
        s.update(value_a=a.n, value_b=b.n)
    elif c.kind == "proportion":
        s = st.proportion_diff(a.x, a.n, b.x, b.n, level, salt=c.id)
        s.update(value_a=a.x / a.n if a.n else None, value_b=b.x / b.n if b.n else None)
    elif c.kind == "median_ratio":
        s = st.median_ratio(a.amounts, b.amounts, level, salt=c.id, with_p=with_p)
        s.update(value_a=median(a.amounts) if a.amounts else None, value_b=median(b.amounts) if b.amounts else None)
    elif c.kind == "sum_ratio":
        s = st.sum_ratio(a.amounts, b.amounts, level, salt=c.id, with_p=with_p)
        s.update(value_a=sum(a.amounts), value_b=sum(b.amounts))
    else:
        raise ValueError(c.kind)
    s["n_a"], s["n_b"] = (len(a.amounts), len(b.amounts)) if c.kind in ("median_ratio", "sum_ratio") else (a.n, b.n)
    s["level"] = level
    return s


def point(c: Candidate, m: Measure) -> tuple[float, tuple | None]:
    """Just the effect, for recomputation inside a gate."""
    a, b = m.a, m.b
    if c.kind == "count_ratio":
        return (a.n / b.n if b.n else math.inf), None
    if c.kind == "proportion":
        if not a.n or not b.n:
            return float("nan"), None
        return 100 * (a.x / a.n - b.x / b.n), (a.x / a.n, b.x / b.n)
    if not a.amounts or not b.amounts:
        return float("nan"), None
    if c.kind == "median_ratio":
        return median(a.amounts) / median(b.amounts), None
    return sum(a.amounts) / sum(b.amounts), None


def holds(c: Candidate, m: Measure, want: int) -> tuple[bool, float]:
    """Same direction as the finding and still big enough for gate 1."""
    e, shares = point(c, m)
    return (not (isinstance(e, float) and math.isnan(e)) and direction(c.kind, e) == want and size_ok(c.kind, e, shares)), e


def favoured(c: Candidate, m: Measure, want: int) -> Side:
    """The side whose records make the effect: the larger count, total, median or share."""
    return m.a if want > 0 else m.b


def without_largest(c: Candidate, m: Measure, want: int) -> Measure:
    side = favoured(c, m, want)
    pool = [r for r in side.rows if r[3]] if c.kind == "proportion" else side.rows
    if not pool:
        return m
    top = max(pool, key=lambda r: (r[2] or 0, str(r[0])))
    rest = Side(side.label, [r for r in side.rows if r is not top])
    return Measure(rest, m.b, m.extra) if side is m.a else Measure(m.a, rest, m.extra)


def after_corrections(c: Candidate, m: Measure, want: int) -> tuple[bool | None, float | None, str]:
    """Worst case if up to $400M of equity on the favoured side turned out to be double counted."""
    side, other = favoured(c, m, want), (m.b if want > 0 else m.a)
    if c.correction == "none":
        return None, None, "Counts distinct startups or records with no dollar amount, so merging duplicate rounds cannot change it."
    if c.correction == "dollars":
        big, small = sum(side.amounts) - CORRECTION_BUDGET, sum(other.amounts) + CORRECTION_BUDGET
        e = (big / small if want > 0 else small / big) if big > 0 and small > 0 else float("nan")
        ok = not math.isnan(e) and direction(c.kind, e) == want and size_ok(c.kind, e)
        return ok, e, f"Moving {usd(CORRECTION_BUDGET)} from the larger side to the smaller leaves a ratio of {e:.2f}."
    budget, drop = CORRECTION_BUDGET, set()
    if c.correction == "median":
        mid = median(side.amounts) if side.amounts else 0
        pool = sorted((r for r in side.rows if r[2] and r[2] >= mid), key=lambda r: r[2])     # the rounds holding the median up, cheapest first
    else:                                   # flagged: rows that carry the share, smallest first
        pool = sorted((r for r in side.rows if r[3] and r[2]), key=lambda r: r[2])
    for r in pool:
        if r[2] > budget:
            break
        budget -= r[2]
        drop.add(id(r))
    rest = Side(side.label, [r for r in side.rows if id(r) not in drop])
    m2 = Measure(rest, m.b, m.extra) if side is m.a else Measure(m.a, rest, m.extra)
    ok, e = holds(c, m2, want)
    return ok, e, f"Removing the {len(drop)} rounds that would hurt it most (up to {usd(CORRECTION_BUDGET)} in all) leaves {e:.2f}."


def gate(status: str, detail: str, **numbers) -> dict:
    return {"status": status, "detail": detail, **({"numbers": numbers} if numbers else {})}


def run_gates(c: Candidate, m: Measure, s: dict) -> dict:
    """Gates 1, 2, 4, 5, 6 and 7 for a tested comparison. Gate 3 needs every candidate's p-value and is added later."""
    shares = (s["value_a"], s["value_b"]) if c.kind == "proportion" else None
    want = direction(c.kind, s["effect"]) if not (isinstance(s["effect"], float) and math.isnan(s["effect"])) else 0
    unit = "points" if c.kind == "proportion" else "times"
    g = {}
    ok = size_ok(c.kind, s["effect"], shares)
    g["size"] = gate(PASS if ok else FAIL, f"Effect {s['effect']:.2f} {unit}; needs {RATIO} times or {POINTS:.0f} points.", effect=s["effect"])
    if c.shared_filer and m.extra.get("shared_filer_funds") and not ok:      # logged even when size has already failed, so the log shows what the administrator adds
        e6, _ = point(c, c.measure(View(without_shared_filer=True)))
        g["size"]["detail"] += f" Without the {m.extra['shared_filer_funds']} funds signed by the largest shared filer (an administrator) it is {e6:.2f} {unit}."
        g["size"]["numbers"]["effect_without_shared_filer"] = e6
    ok2 = s["n_a"] >= MIN_N and s["n_b"] >= MIN_N
    g["evidence"] = gate(PASS if ok2 else FAIL, f"{s['n_a']} and {s['n_b']} records; needs {MIN_N} on each side.", n_a=s["n_a"], n_b=s["n_b"])
    if not want or not ok or not ok2:
        for k in ("collecting", "one_company", "time", "corrections"):
            g[k] = gate(NA, "Not run: the candidate had already failed size or evidence.")
        return g
    # 4 collecting
    if c.native_formd:
        g["collecting"] = gate(PASS, c.even_source or "Computed on SEC Form D alone, a bulk source collected the same way for every period and place.")
    elif c.formd_testable:
        m4 = c.measure(View(formd_only=True))
        if m4 is None or min(m4.a.n, m4.b.n) < MIN_N:
            g["collecting"] = gate(FAIL, "Too few records on Form D alone to test it.")
        else:
            s4 = evaluate(c, m4, 0.95, with_p=False)
            h, e4 = holds(c, m4, want)
            h = h and st.excludes(s4["low"], s4["high"], s4["null"])
            g["collecting"] = gate(PASS if h else FAIL, f"On Form D alone the effect is {e4:.2f} {unit} (95% interval {s4['low']:.2f} to {s4['high']:.2f}).",
                                   effect=e4, low=s4["low"], high=s4["high"], n_a=s4["n_a"], n_b=s4["n_b"])
    else:
        g["collecting"] = gate(FAIL, c.uneven or "Rests on sources collected unevenly (news, portfolio pages) and cannot be recomputed on Form D or another evenly collected source. A comparison in that position does not ship.")
    if g["collecting"]["status"] == PASS and c.blind_sector and c.scope["type"] == "sector":
        # the sector rules read the Form D industry group, so a startup with a Form D is likelier to have a named sector at all
        mb = c.measure(View(blind_sector=True))
        if mb is None or min(mb.a.n, mb.b.n) < MIN_N:
            g["collecting"] = gate(FAIL, g["collecting"]["detail"] + " With sectors worked out without the Form D industry group there are too few records to test it.")
        else:
            sb = evaluate(c, mb, 0.95, with_p=False)
            h, eb = holds(c, mb, want)
            h = h and st.excludes(sb["low"], sb["high"], sb["null"])
            g["collecting"] = gate(PASS if h else FAIL, g["collecting"]["detail"] + f" With sectors worked out without the Form D industry group the effect is {eb:.2f} {unit} "
                                   f"(95% interval {sb['low']:.2f} to {sb['high']:.2f}; {sb['n_a']} and {sb['n_b']} records).",
                                   **{**g["collecting"].get("numbers", {}), "effect_blind_sector": eb, "low_blind_sector": sb["low"], "high_blind_sector": sb["high"]})
    # 5 one company
    if c.concentration:
        g["one_company"] = gate(SAID, "The finding is about concentration in one record and says so.")
    else:
        h, e5 = holds(c, without_largest(c, m, want), want)
        why, more = f"Without the largest record on the stronger side the effect is {e5:.2f} {unit}.", {}
        if c.shared_filer and m.extra.get("shared_filer_funds"):
            h6, e6 = holds(c, c.measure(View(without_shared_filer=True)), want)
            h, more = h and h6, {"effect_without_shared_filer": e6, "shared_filer_funds": m.extra["shared_filer_funds"]}
            why += f" Without the {m.extra['shared_filer_funds']} funds signed by the largest shared filer (an administrator, not a manager) it is {e6:.2f} {unit}."
        g["one_company"] = gate(PASS if h else FAIL, why, effect=e5, **more)
    # 6 time
    if c.period:
        if not c.native_formd:
            g["time"] = gate(FAIL, "Compares periods on records that cannot be rewound to what was known at the same point.")
        else:
            naive = c.measure(View(same_point=False))
            en, _ = point(c, naive)
            if c.startups:
                h, ew = holds(c, c.measure(View(with_unconfirmed=True)), want)
                g["time"] = gate(PASS if h else FAIL, f"The earlier period is counted from filings that existed {c.window['months']} months ago. Counting everything filed since "
                                 f"would give {en:.2f} {unit}. With unconfirmed startups added the effect is {ew:.2f} {unit}.",
                                 effect_all_filings=en, effect_with_unconfirmed=ew)
            else:
                g["time"] = gate(PASS, "Each fund is dated by its first filing, so nothing can arrive late; the recent window ends where the Form D extract ends.")
    else:
        g["time"] = gate(NA, "Both sides cover the same window, so late filings touch them equally.")
    # 7 corrections
    okc, e7, why = after_corrections(c, m, want)
    g["corrections"] = gate(PASS if okc is None or okc else FAIL, why, **({"effect": e7} if e7 is not None else {}))
    return g


# ---- candidate families -----------------------------------------------------------------------------
def scopes(data: Data, headline_only: bool = True) -> list[dict]:
    """Texas, then every metro and sector with at least 20 tracked startups. 'Other' and 'rest of Texas' are not places or sectors."""
    out = [{"type": "texas", "key": "texas", "name": "Texas"}]
    cs = [c for c in data.companies.values() if c["headline"]]
    for typ, names in (("metro", data.metro_names), ("sector", data.sector_names)):
        n = Counter(c[typ] for c in cs)
        out += [{"type": typ, "key": k, "name": names.get(k, k)} for k in sorted(n, key=str) if k not in SKIP_SCOPES and n[k] >= MIN_N]
    return out


def rest_of(scope: dict) -> str:
    """What the other side of a comparison is called: for a sector it is other sectors, not another place."""
    return "other sectors" if scope["type"] == "sector" else "the rest of Texas"


def in_scope(co: dict, scope: dict, view: View | None = None) -> bool:
    if scope["type"] == "sector" and view is not None and view.blind_sector:
        return co.get("sector_blind", co["sector"]) == scope["key"]
    return scope["type"] == "texas" or co[scope["type"]] == scope["key"]


def pool(data: Data, view: View) -> dict:
    return data.companies if view.with_unconfirmed else {k: c for k, c in data.companies.items() if c["headline"]}


def formd_window(data: Data, view: View, start: date, end: date, vintage: date) -> list:
    """Form D equity offerings first sold in (start, end], as the filings stood on `vintage`."""
    cs = pool(data, view)
    out = []
    for o in data.offerings:
        if o["company"] in cs and start < o["date"] <= end and o["filed"] <= vintage:
            seen = [a for f, a in o["history"] if f <= vintage]
            out.append({**o, "amount_then": seen[-1] if seen else 0})
    return out


def _alts(scope: dict, *keys: str) -> list:
    extra = {"metro": ["address"], "sector": ["classification"]}.get(scope["type"], [])
    return list(dict.fromkeys([*keys, *extra, "tracked_only"]))


def _formd_seen(data: Data, start: date, end: date, scope: dict) -> dict:
    rs = [r for r in data.rounds if r["kind"] == "equity" and r["date"] and start < r["date"] <= end
          and data.companies[r["company"]]["headline"] and in_scope(data.companies[r["company"]], scope)]
    fd = sum(1 for r in rs if r["formd"])
    return {"share": fd / len(rs) if rs else None, "numerator": fd, "denominator": len(rs),
            "what": "tracked equity rounds in the recent window that have a Form D; the rest are known only from news and are left out of this comparison"}


def change_family(data: Data) -> list[Candidate]:
    """What changed against the same window before, on Form D, each period counted as it stood at its own end."""
    C, out = data.cutoff, []
    for sc in scopes(data):
        for L in WINDOWS:
            mid, start = months_before(C, L), months_before(C, 2 * L)
            win = {"months": L, "recent": [mid.isoformat(), C.isoformat()], "earlier": [start.isoformat(), mid.isoformat()],
                   "earlier_counted_as_of": mid.isoformat(), "recent_counted_as_of": C.isoformat()}
            la, lb = f"the {L} months to {day(C)}", f"the {L} months before"

            def sides(view, sc=sc, mid=mid, start=start, statewide=False):
                keep = (lambda o: True) if statewide else (lambda o: in_scope(data.companies[o["company"]], sc))
                a = [o for o in formd_window(data, view, mid, C, C) if keep(o)]
                b = [o for o in formd_window(data, view, start, mid, mid if view.same_point else C) if keep(o)]
                return a, b

            def per_company(os_, flag=None):
                seen = {}
                for o in sorted(os_, key=lambda o: (-o["amount_then"], o["event"])):
                    seen.setdefault(o["company"], (o["id"], o["company"], o["amount_then"] or None, flag(o) if flag else None))
                return list(seen.values())

            def m_raises(view, sides=sides, la=la, lb=lb):
                a, b = sides(view)
                return Measure(Side(la, per_company(a)), Side(lb, per_company(b)))

            def m_first(view, sides=sides, la=la, lb=lb):
                a, b = sides(view)
                f = lambda os_: per_company([o for o in os_ if o["first"]])  # noqa: E731
                return Measure(Side(la, f(a)), Side(lb, f(b)))

            def m_amounts(view, sides=sides, la=la, lb=lb):
                a, b = sides(view)
                row = lambda o: (o["id"], o["company"], o["amount_then"], None)  # noqa: E731
                return Measure(Side(la, [row(o) for o in a if o["amount_then"] > 0]), Side(lb, [row(o) for o in b if o["amount_then"] > 0]))

            def m_big(view, sides=sides, la=la, lb=lb):
                a, b = sides(view)
                row = lambda o: (o["id"], o["company"], o["amount_then"], o["amount_then"] >= 10e6)  # noqa: E731
                return Measure(Side(la, [row(o) for o in a if o["amount_then"] > 0]), Side(lb, [row(o) for o in b if o["amount_then"] > 0]))

            def m_share(view, sides=sides, la=la, lb=lb, sc=sc):
                a, b = sides(view, statewide=True)
                fl = lambda o: in_scope(data.companies[o["company"]], sc)  # noqa: E731
                return Measure(Side(la, per_company(a, fl)), Side(lb, per_company(b, fl)))

            base = dict(family="change", audience=["vc", "reporter"], scope=sc, window=win, sources=["formd"], period=True, native_formd=True,
                        seen=lambda m, sc=sc, mid=mid: _formd_seen(data, mid, C, sc))
            q = "What changed against the same window before?"
            specs = [("raises", "count_ratio", m_raises, "change.raises", "none", ["late_filings", "who_files", "national"]),
                     ("first_raises", "count_ratio", m_first, "change.first_raises", "none", ["late_filings", "who_files", "national"]),
                     ("median", "median_ratio", m_amounts, "change.median", "median", ["mix", "amount_reported", "who_files", "national"]),
                     ("dollars", "sum_ratio", m_amounts, "change.dollars", "dollars", ["few_large", "amount_reported", "late_filings", "who_files"]),
                     ("share_10m", "proportion", m_big, "change.share_10m", "flagged", ["mix", "amount_reported", "who_files"])]
            if sc["type"] != "texas":
                specs.append(("share_of_texas", "proportion", m_share, "change.share_of_texas", "none", ["who_files", "mix"]))
            for key, kind, fn, tpl, corr, alts in specs:
                out.append(Candidate(id=f"change.{key}.{sc['type']}.{sc['key']}.{L}m", question=q, template=tpl, kind=kind, measure=fn,
                                     correction=corr, alternatives=_alts(sc, *alts), **base))
    return out


def present(data: Data) -> tuple[date, date]:
    return months_before(data.cutoff, PRESENT_MONTHS), data.cutoff


def size_family(data: Data) -> list[Candidate]:
    """For founders: how raises in one metro or sector compare in size with the rest of Texas, on Form D."""
    start, C = present(data)
    out = []
    for sc in scopes(data)[1:]:
        def m(view, sc=sc):
            os_ = [o for o in formd_window(data, view, start, C, C) if o["amount_then"] > 0]
            row = lambda o: (o["id"], o["company"], o["amount_then"], None)  # noqa: E731
            return Measure(Side(sc["name"], [row(o) for o in os_ if in_scope(data.companies[o["company"]], sc)]),
                           Side(rest_of(sc), [row(o) for o in os_ if not in_scope(data.companies[o["company"]], sc)]))
        out.append(Candidate(id=f"size.median.{sc['type']}.{sc['key']}.{PRESENT_MONTHS}m", family="size", audience=["founder", "vc"],
                             question="What do tracked rounds like mine look like?", template="size.median", kind="median_ratio", scope=sc,
                             window={"months": PRESENT_MONTHS, "recent": [start.isoformat(), C.isoformat()]}, measure=m, sources=["formd"],
                             alternatives=_alts(sc, "mix", "amount_reported", "who_files"), group=True, native_formd=True, correction="median",
                             seen=lambda m, sc=sc: _formd_seen(data, start, C, sc)))
    return out


def awards_family(data: Data) -> list[Candidate]:
    """Startups with $1M or more in public awards and no tracked equity: where that is more common than elsewhere."""
    has_eq, unknown = equity_seen(data)
    has_fd = {o["company"] for o in data.offerings}
    out = []
    for sc in scopes(data)[1:]:
        def m(view, sc=sc):
            # on Form D alone a startup has an equity raise or has none; with every source, one whose only rounds are of mixed
            # or unstated kind is unknown and is left out of both sides (DECISIONS.md 141)
            raised, apart = (has_fd, set()) if view.formd_only else (has_eq, unknown)
            won = [c for c in pool(data, view).values() if c["grants"] >= 1e6]
            rows = [(c["id"], c["id"], c["grants"], c["id"] not in raised) for c in won if c["id"] not in apart]
            return Measure(Side(sc["name"], [r for r in rows if in_scope(data.companies[r[1]], sc, view)]),
                           Side(rest_of(sc), [r for r in rows if not in_scope(data.companies[r[1]], sc, view)]),
                           extra={"lists": {"left_out_only_rounds_of_mixed_or_unstated_kind": sorted((c["id"], c["id"], c["grants"], None) for c in won if c["id"] in apart)}})
        out.append(Candidate(id=f"awards.no_equity.{sc['type']}.{sc['key']}", family="awards", audience=["vc"], blind_sector=True,
                             question="Which startups have $1M or more in public awards and no tracked equity?", template="awards.no_equity",
                             kind="proportion", scope=sc, window={"through": data.as_of.isoformat()}, measure=m, sources=["awards", "formd", "news"],
                             alternatives=_alts(sc, "untracked_equity", "award_types"), record_type="companies", group=True, formd_testable=True,
                             seen=lambda m: {"share": None, "numerator": m.a.n + m.b.n, "denominator": None,
                                             "what": "tracked startups with $1M or more in public awards; equity is seen only where a Form D or a collected news item shows it"}))
    return out


def round_precision(when, said: list) -> str:
    """How exact a round's date is: as exact as the most exact source that carries that date. A note on a source with no
    date, or with another date, says nothing about this one (DECISIONS.md 144)."""
    return min((date_precision(n) for d, n in said if d == when), key=["day", "month", "year"].index, default="day")


def equity_seen(data: Data) -> tuple[set, set]:
    """Startups with a tracked equity round, and startups whose only tracked rounds are of mixed or unstated kind: for those
    it is not known whether equity was sold."""
    has_eq = {r["company"] for r in data.rounds if r["kind"] in ("equity", "listed_sale", "outside_texas", "unconfirmed_amount")}
    return has_eq, {r["company"] for r in data.rounds if r["kind"] in ("undisclosed", "mixed")} - has_eq


def latest_possible(r: dict) -> date | None:
    """The last day a round could have happened, given how exact its date is."""
    d = r["date"]
    if d is None or r.get("precision", "day") == "day":
        return d
    return date(d.year, 12, 31) if r["precision"] == "year" else months_before(date(d.year + (d.month == 12), d.month % 12 + 1, 1), 0) - timedelta(days=1)


def new_in_year(links: list, round_by_id: dict, year: int) -> bool:
    """An investor is new in a year only if every statement about it is a round, and the round's date, every dated source
    of that round and the statement's own date all fall in that year (DECISIONS.md 144)."""
    for l in links:
        r = round_by_id.get(l["round_id"])
        if r is None or not l["date"] or not r["date"] or any(d.year != year for d in [l["date"], r["date"], *r.get("dates", [])]):
            return False
    return True


def placed(r: dict, boundary: date) -> str | None:
    """'before' or 'after' a boundary date (after means later than it), or None when the round's date is not exact enough to say."""
    if r["date"] is None:
        return None
    if r["date"] > boundary:
        return "after"
    return "before" if latest_possible(r) <= boundary else None


def funds_once(filings: list, signers: dict) -> list:
    """One row per fund (SEC CIK): its first filing, with the largest amount any of its filings reports sold. Later filings
    by the same fund restate the running total, so adding them up would count the same money twice."""
    funds = {}
    for f in sorted(filings, key=lambda f: (f["date"], str(f["cik"]))):
        if f["cik"] in funds:
            funds[f["cik"]]["amount"] = max(funds[f["cik"]]["amount"] or 0, f["amount"] or 0)
        else:
            funds[f["cik"]] = {**f, "people": frozenset(signers.get(f["cik"], ()))}     # names link filings and are never published
    return list(funds.values())


def fund_managers(funds: list) -> tuple[dict, dict]:
    """Which fund filings belong to one manager: funds that share an officer or director on their Form D are joined, and
    so on along the chain. A person who signs for funds under more than SHARED_FILER_CAP different names (the first word
    of the fund's or its master's name) is a shared filer, such as a fund administrator, and joins nothing.
    Returns {cik: manager id} and {shared filer: number of funds signed}. Manager ids are made from a CIK, never a name."""
    words, signs = defaultdict(set), defaultdict(set)
    for f in funds:
        for person in f.get("people", ()):
            words[person].add(fund_family_key(f["name"]))
            signs[person].add(f["cik"])
    shared = {person for person, w in words.items() if len(w) > SHARED_FILER_CAP}
    parent = {f["cik"]: f["cik"] for f in funds}

    def root(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for person, ciks in signs.items():
        if person not in shared:
            ciks = sorted(ciks, key=str)
            for other in ciks[1:]:
                a, b = sorted((root(ciks[0]), root(other)), key=str)
                parent[b] = a
    return {cik: f"m{root(cik)}" for cik in parent}, {person: len(signs[person]) for person in shared}


def fund_family_key(name: str) -> str:
    """The first word of a fund's name, or of its master's name for a series. Not a manager: used only to count how many
    differently named funds one person signs for."""
    t = name.lower()
    t = re.split(r"\ba series of\b", t)[-1] if "a series of" in t else t
    return (re.findall(r"[a-z0-9]+", t) or ["?"])[0]


def funds_family(data: Data) -> list[Candidate]:
    """Texas venture funds that filed to raise: the count against the window before, and where they sit against startups."""
    C, out = data.cutoff, []
    n_filer = sum(1 for f in data.funds if f["shared_filer"])

    def usable(view):
        return [f for f in data.funds if not (view.without_shared_filer and f["shared_filer"])]
    for L in WINDOWS:
        mid, start = months_before(C, L), months_before(C, 2 * L)

        def m(view, mid=mid, start=start, L=L):
            flag = "first_without_filer" if view.without_shared_filer else "first"
            firsts = [f for f in usable(view) if f[flag]]                       # each manager's first filing
            row = lambda f: (f["cik"], f["manager"], None, None)  # noqa: E731
            return Measure(Side(f"the {L} months to {day(C)}", [row(f) for f in firsts if mid < f["date"] <= C]),
                           Side(f"the {L} months before", [row(f) for f in firsts if start < f["date"] <= mid]), extra={"shared_filer_funds": n_filer})
        out.append(Candidate(id=f"funds.new_managers.texas.texas.{L}m", family="funds", audience=["vc", "founder"],
                             question="Which Texas funds filed to raise recently?", template="funds.new_managers", kind="count_ratio",
                             scope={"type": "texas", "key": "texas", "name": "Texas"},
                             window={"months": L, "recent": [mid.isoformat(), C.isoformat()], "earlier": [start.isoformat(), mid.isoformat()]},
                             measure=m, sources=["formd"], alternatives=["spv_series", "manager_key", "fund_label", "national"], record_type="funds", period=True,
                             native_formd=True, startups=False, shared_filer=True,
                             seen=lambda m: {"share": None, "numerator": m.a.n, "denominator": None,
                                             "what": "fund managers whose first Form D ticking Venture Capital Fund falls in the window; funds that never file are not seen"}))
    start60 = months_before(C, 60)
    for sc in [s for s in scopes(data) if s["type"] == "metro"]:
        def m2(view, sc=sc):
            managers = {}                                                       # each manager's first filing inside the window
            for f in sorted(usable(view), key=lambda f: (f["date"], str(f["cik"]))):
                if start60 < f["date"] <= C and f["metro"]:
                    managers.setdefault(f["manager"], f)
            cos = {o["company"] for o in formd_window(data, view, start60, C, C)}
            return Measure(Side("venture fund managers", [(f["cik"], k, None, f["metro"] == sc["key"]) for k, f in managers.items()]),
                           Side("startups", [(c, c, None, data.companies[c]["metro"] == sc["key"]) for c in sorted(cos) if data.companies[c]["metro"]]),
                           extra={"shared_filer_funds": n_filer})
        out.append(Candidate(id=f"funds.presence.metro.{sc['key']}.60m", family="funds", audience=["vc", "founder"],
                             question="Which metros have startups but few tracked investors?", template="funds.presence", kind="proportion",
                             scope=sc, window={"months": 60, "recent": [start60.isoformat(), C.isoformat()]}, measure=m2, sources=["formd"],
                             alternatives=_alts(sc, "spv_series", "manager_key", "fund_label", "who_files"), record_type="funds", group=True,
                             native_formd=True, startups=False, shared_filer=True,
                             seen=lambda m: {"share": None, "numerator": m.a.n, "denominator": None,
                                             "what": "Texas fund managers with a Form D ticking Venture Capital Fund in the window; out-of-state investors are not in this comparison"}))
    return out


def backers_family(data: Data) -> list[Candidate]:
    """Sectors and metros with startups but few tracked investors, measured by investor links. These rest on
    portfolio pages and news, which are read unevenly, so the engine tries them and gate 4 decides."""
    linked = {l["company"] for l in data.links}
    out = []
    for sc in scopes(data)[1:]:
        def m(view, sc=sc):
            rows = [(c["id"], c["id"], None, c["id"] in linked) for c in pool(data, view).values()]
            return Measure(Side(sc["name"], [r for r in rows if in_scope(data.companies[r[1]], sc)]),
                           Side(rest_of(sc), [r for r in rows if not in_scope(data.companies[r[1]], sc)]))
        out.append(Candidate(id=f"backers.linked.{sc['type']}.{sc['key']}", family="backers", audience=["vc"],
                             question="Which sectors and metros have startups but few tracked investors?", template="backers.linked",
                             kind="proportion", scope=sc, window={"through": data.as_of.isoformat()}, measure=m, sources=["portfolio", "news"],
                             alternatives=_alts(sc, "news_uneven"), record_type="companies", group=True))
    return out


def stage_family(data: Data) -> list[Candidate]:
    """For founders: does a stated stage raise more in one metro than elsewhere? Stage comes only from news, so gate 4 decides."""
    start, end = months_before(data.as_of, 60), data.as_of
    out = []
    for stage in ("seed", "series-a", "series-b"):
        rs = [r for r in data.rounds if r["stage"] == stage and r["kind"] == "equity" and r["amount"] and r["date"] and start < r["date"] <= end
              and data.companies[r["company"]]["headline"]]
        for sc in [s for s in scopes(data) if s["type"] == "metro"]:
            def m(view, sc=sc, rs=rs):
                if view.formd_only:
                    return None
                row = lambda r: (r["id"], r["company"], r["amount"], None)  # noqa: E731
                return Measure(Side(sc["name"], [row(r) for r in rs if in_scope(data.companies[r["company"]], sc)]),
                               Side(rest_of(sc), [row(r) for r in rs if not in_scope(data.companies[r["company"]], sc)]))
            out.append(Candidate(id=f"stage.median.{stage}.metro.{sc['key']}.60m", family="stage", audience=["founder"],
                                 question="What do tracked rounds like mine look like?", template="stage.median", kind="median_ratio",
                                 scope={**sc, "stage": stage}, window={"months": 60, "recent": [start.isoformat(), end.isoformat()]}, measure=m,
                                 sources=["news"], alternatives=_alts(sc, "stage_wording", "news_uneven"), group=True, correction="median"))
    return out


# ---- single facts -------------------------------------------------------------------------------------
def _fact(data: Data, **kw) -> Candidate:
    kw.setdefault("scope", {"type": "texas", "key": "texas", "name": "Texas"})
    return Candidate(kind="fact", **kw)


def named_share(data: Data) -> dict:
    rs = [r for r in data.rounds if r["kind"] in ("equity", "undisclosed", "mixed") and data.companies[r["company"]]["headline"]]
    n = sum(1 for r in rs if r["investors"])
    return {"share": n / len(rs) if rs else None, "numerator": n, "denominator": len(rs), "what": "tracked equity rounds that name at least one investor"}


def fact_families(data: Data) -> list[Candidate]:
    out, C, comps = [], data.cutoff, data.companies
    head = {k for k, c in comps.items() if c["headline"]}
    ns = named_share(data)
    said_named = (SAID, f"Rests on the {pct(ns['share'] or 0)} of tracked rounds that name an investor, from news and portfolio pages read unevenly. The sentence says so.")
    enumerated = (NA, "A count of records, not an estimate from a sample, so there is no interval.")
    no_compare = (NA, "States a fact and claims no comparison.")
    gone = lambda c: c["status"] != "active" or c["moved_out"]  # noqa: E731

    # -- $1M or more in public awards and no tracked equity. A list for investors, so startups a source shows have left,
    #    been sold, gone public or closed are counted apart.
    has_eq, unknown_kind = equity_seen(data)
    # an investor's portfolio page lists it, or a round names an investor for it (not a program it went through)
    backed = {l["company"] for l in data.links if l["relation"] in ("portfolio", "round_participant", "round_lead")}

    def m_awards(view):
        won = [c for c in comps.values() if c["headline"] and c["grants"] >= 1e6 and c["id"] not in has_eq and not gone(c)]
        hits = [c for c in won if c["id"] not in unknown_kind]
        row = lambda c: (c["id"], c["id"], c["grants"], None)  # noqa: E731
        rows = sorted((row(c) for c in hits if c["id"] not in backed), key=lambda r: (-r[2], r[0]))
        return Measure(Side("startups", rows), extra={"with_awards": sum(1 for c in comps.values() if c["headline"] and c["grants"] >= 1e6 and not gone(c)),
                                                      "lists": {"left_out_only_rounds_of_mixed_or_unstated_kind": sorted(row(c) for c in won if c["id"] in unknown_kind),
                                                                "left_out_an_investor_is_tied_to_it": sorted(row(c) for c in hits if c["id"] in backed),
                                                                "left_out_moved_sold_public_or_closed": sorted(row(c) for c in comps.values() if c["headline"] and c["grants"] >= 1e6
                                                                                                               and c["id"] not in has_eq and gone(c))}})
    out.append(_fact(data, id="awards.list.texas", family="awards", audience=["vc"], question="Which startups have $1M or more in public awards and no tracked equity?",
                     template="awards.list", window={"through": data.as_of.isoformat()}, measure=m_awards, sources=["awards", "formd", "news"],
                     alternatives=["untracked_equity", "award_types", "exit_unseen", "tracked_only"], record_type="companies",
                     fact_gates=lambda m: {"size": no_compare, "noise": enumerated, "one_company": (NA, "A list of startups; no total depends on one of them."),
                                           "collecting": (SAID, "Awards come from bulk federal and state records. Equity is absent only as far as Form D and collected news show, and the sentence says what we found. Startups tied to an investor, or with a round of unknown kind, are left out and counted."),
                                           "time": (NA, "No periods are compared."), "corrections": (PASS, "Merging duplicate rounds cannot give a startup equity it lacks or take all of it away.")},
                     seen=lambda m: {"share": m.a.n / m.extra["with_awards"] if m.extra["with_awards"] else None, "numerator": m.a.n, "denominator": m.extra["with_awards"],
                                     "what": "tracked startups with $1M or more in public awards and no exit found that show no equity round"}))

    # -- startups that have gone longer without a reported raise than gaps between raises usually last
    by_co = defaultdict(list)
    for o in data.offerings:
        if o["company"] in head:
            by_co[o["company"]].append(o)
    horizon = months_before(C, QUIET_CAP_MONTHS)
    rounds_of = defaultdict(list)
    for r in data.rounds:
        rounds_of[r["company"]].append(r)

    def m_quiet(view):
        cap = (C - horizon).days                       # every starting raise is watched for the same 60 months
        gaps = defaultdict(list)
        for cid, os_ in by_co.items():
            ds = sorted(o["date"] for o in os_)
            for a, b in zip(ds, ds[1:]):
                if a <= horizon and 30 <= (b - a).days <= cap:
                    gaps[comps[cid]["sector"]].append((b - a).days)
        every = sorted(g for gs in gaps.values() for g in gs)
        if len(every) < MIN_N:
            return Measure(Side("startups", []), extra={"gaps": len(every)})
        p90 = lambda gs: sorted(gs)[int(0.9 * len(gs))]  # noqa: E731
        limit = {k: p90(gs) for k, gs in gaps.items() if len(gs) >= MIN_N and k not in SKIP_SCOPES}
        rows, since = [], []
        for cid, os_ in by_co.items():
            last = max(os_, key=lambda o: (o["date"], o["event"]))
            quiet = (C - last["date"]).days
            if gone(comps[cid]) or not (limit.get(comps[cid]["sector"], p90(every)) < quiet <= cap) or max(o["amount"] for o in os_) < 1e6:
                continue
            # a later round in any source, of any kind, or one with no date at all, means the Form D is not the last raise
            later = [r for r in rounds_of[cid] if r["id"] != last["id"] and (r["date"] is None or latest_possible(r) > last["date"])]
            (since if later else rows).append((last["id"], cid, last["amount"] or None, None))
        key = lambda r: (-(r[2] or 0), r[1])  # noqa: E731
        return Measure(Side("startups", sorted(rows, key=key)),
                       extra={"gaps": len(every), "p90_days": p90(every), "median_days": every[len(every) // 2], "p90_days_by_sector": dict(sorted(limit.items())),
                              "lists": {"left_out_later_or_undated_round": sorted(since, key=key)}})
    out.append(_fact(data, id="quiet.texas", family="quiet", audience=["vc"], question="Whose last raise is longer ago than is typical for their peers?",
                     template="quiet.list", window={"through": C.isoformat(), "gaps_from_raises_before": horizon.isoformat()}, measure=m_quiet,
                     sources=["formd", "news"], alternatives=["exit_unseen", "who_files", "late_filings", "tracked_only"],
                     fact_gates=lambda m: {"size": no_compare, "noise": enumerated, "one_company": (NA, "A list of startups; no total depends on one of them."),
                                           "collecting": (PASS, "Gaps and quiet time are computed on SEC Form D alone. Other sources are used only to take a startup off the list."),
                                           "time": (PASS, f"Every gap starts at a raise at least {QUIET_CAP_MONTHS} months before {day(C)} and is watched for {QUIET_CAP_MONTHS} months, so early and late raises are treated alike; quiet time ends where Form D ends."),
                                           "corrections": (PASS, "Uses dates of filings, not dollar totals.")},
                     seen=lambda m: {"share": None, "numerator": m.extra.get("gaps", 0), "denominator": None, "what": "gaps between two Form D raises by the same tracked startup"}))

    # -- out-of-state firms whose first tracked Texas deal is this year
    year = data.as_of.year
    by_inv = defaultdict(list)
    for l in data.links:
        if l["company"] in head:
            by_inv[l["investor"]].append(l)

    round_by_id = {r["id"]: r for r in data.rounds}

    def m_first(view):
        known, unknown = [], []
        for iid, ls in by_inv.items():
            inv = data.investors.get(iid)
            if not inv or inv["tx"] or inv["region"] == "Texas":
                continue
            if new_in_year(ls, round_by_id, year):
                (unknown if inv["region"] in (None, "Unknown") else known).extend((iid, cid) for cid in sorted({l["company"] for l in ls}))
        tags = Counter(comps[cid]["sector"] for _, cid in known if comps[cid]["sector"] not in SKIP_SCOPES)
        top = sorted(k for k in tags if tags[k] == max(tags.values()))          # every sector tied for the most pairings
        lists = {f"pairings_in_sector:{k}": sorted((i, c, None, None) for i, c in known if comps[c]["sector"] == k) for k in top}
        return Measure(Side("investor and startup pairings", sorted((i, c, None, None) for i, c in known)),
                       extra={"year": year, "top_sectors": top,
                              "lists": {**lists, "pairings_with_no_named_sector": sorted((i, c, None, None) for i, c in known if comps[c]["sector"] in SKIP_SCOPES),
                                        "first_time_investors_with_no_known_headquarters": sorted((i, c, None, None) for i, c in unknown)}})
    out.append(_fact(data, id=f"newcomers.{year}.texas", family="newcomers", audience=["vc", "founder"],
                     question="Which out-of-state firms made their first tracked Texas deal this year, and in what?", template="newcomers.list",
                     window={"year": year, "through": data.as_of.isoformat()}, measure=m_first, sources=["news", "portfolio", "adv"],
                     alternatives=["first_seen", "news_uneven", "named_share", "classification", "tracked_only"], record_type="investors",
                     fact_gates=lambda m: {"size": no_compare, "noise": enumerated, "one_company": (NA, "A list of investors; no total depends on one of them."),
                                           "collecting": said_named, "time": (SAID, "First means first in these records, and the sentence says so; news for earlier years was not collected evenly."),
                                           "corrections": (PASS, "Counts investors and startups, not dollars.")},
                     seen=lambda m: ns))

    # -- who invests alongside whom, who leads, which pairs are new
    named = [r for r in data.rounds if r["company"] in head and r["investors"]]          # dated or not
    recent_start, lead_start = months_before(data.as_of, 12), months_before(data.as_of, 24)

    def pairs(rs):
        d = defaultdict(set)
        for r in rs:
            iv = r["investors"]
            for i in range(len(iv)):
                for j in range(i + 1, len(iv)):
                    d[(iv[i], iv[j])].add(r["company"])
        return d
    rrow = lambda r: (r["id"], r["company"], r["amount"], None)  # noqa: E731

    def m_pairs(view):
        d = pairs(named)                               # every round that names investors, with or without a date
        most = max((len(cs) for cs in d.values()), default=0)
        if most < PAIR_MIN:
            return Measure(Side("pairs", []), extra={"none": f"No pair of investors is named together in {PAIR_MIN} or more tracked startups."})
        tied = sorted(k for k, cs in d.items() if len(cs) == most)
        ranked = sorted(((len(cs), k) for k, cs in d.items() if len(cs) >= PAIR_MIN), key=lambda t: (-t[0], t[1]))[:10]
        return Measure(Side("pairs", [(f"{a}|{b}", c, None, None) for a, b in tied for c in sorted(d[(a, b)])]),
                       extra={"tied": tied, "each": most, "ranking": [([a, b], n, sorted(d[(a, b)])) for n, (a, b) in ranked]})

    def m_new_pairs(view):
        where = {r["id"]: placed(r, recent_start) for r in named}
        old, new = pairs([r for r in named if where[r["id"]] == "before"]), pairs([r for r in named if where[r["id"]] == "after"])
        unsure = pairs([r for r in named if where[r["id"]] is None])                    # could be old or new: never called new
        before = {i for r in named if where[r["id"]] == "before" for i in r["investors"]}
        fresh = sorted(k for k in new if k not in old and k not in unsure and k[0] in before and k[1] in before)
        if not fresh:
            return Measure(Side("pairs", []))
        is_fresh = set(fresh)
        from_rounds = [r for r in named if where[r["id"]] == "after" and any((a, b) in is_fresh for n, a in enumerate(r["investors"]) for b in r["investors"][n + 1:])]
        return Measure(Side("pairs", [(f"{a}|{b}", c, None, None) for a, b in fresh for c in sorted(new[(a, b)])]),
                       extra={"lists": {"rounds_the_pairs_come_from": sorted(rrow(r) for r in from_rounds),
                                        "named_rounds_with_no_usable_date": sorted(rrow(r) for r in named if where[r["id"]] is None)}})

    def m_leads(view):
        where = {r["id"]: placed(r, lead_start) for r in named}
        led = [r for r in named if r["leads"]]
        d = defaultdict(list)
        for r in led:
            if where[r["id"]] == "after":
                for i in r["leads"]:
                    d[i].append(r)
        most = max((len(v) for v in d.values()), default=0)
        if most < PAIR_MIN:
            return Measure(Side("rounds", []), extra={"none": f"No investor is named as lead in {PAIR_MIN} or more tracked rounds in the window."})
        tied = sorted(k for k, v in d.items() if len(v) == most)
        maybe = Counter(i for r in led if where[r["id"]] is None for i in r["leads"])      # lead rounds that may or may not be in the window
        if any(k not in tied and len(d.get(k, ())) + n >= most for k, n in maybe.items()):
            return Measure(Side("rounds", []), extra={"none": "Lead rounds with no usable date could put another investor level with the one that leads the most, so none is named."})
        ranked = sorted(((len(v), k) for k, v in d.items() if len(v) >= PAIR_MIN), key=lambda t: (-t[0], t[1]))[:10]
        lists = {f"led_by:{k}": sorted(rrow(r) for r in d[k]) for k in tied}
        lists["rounds_naming_a_lead"] = sorted(rrow(r) for r in led if where[r["id"]] == "after")
        lists["lead_rounds_with_no_usable_date"] = sorted(rrow(r) for r in led if where[r["id"]] is None)
        lists["tracked_rounds_in_the_window"] = sorted(rrow(r) for r in data.rounds if r["company"] in head and placed(r, lead_start) == "after")
        return Measure(Side("rounds", sorted({rrow(r) for k in tied for r in d[k]})),
                       extra={"tied": tied, "each": most, "lists": lists, "ranking": [([k], n, sorted({r["company"] for r in d[k]})) for n, k in ranked]})
    synd = dict(family="syndicates", audience=["vc", "founder"], sources=["news", "portfolio"], alternatives=["named_share", "news_uneven", "first_seen", "tracked_only"],
                fact_gates=lambda m: {"size": no_compare, "noise": enumerated, "one_company": (NA, "Counts startups in common; no dollar total is involved."),
                                      "collecting": said_named, "time": (NA, "No periods are compared."), "corrections": (PASS, "Counts startups and rounds, not dollars.")},
                seen=lambda m: ns)
    timed = lambda why: lambda m: {"size": no_compare, "noise": enumerated, "one_company": (NA, "Counts rounds and startups; no dollar total is involved."),  # noqa: E731
                                   "collecting": said_named, "time": (SAID, why), "corrections": (PASS, "Counts startups and rounds, not dollars.")}
    out.append(_fact(data, id="syndicates.pairs.texas", question="Who invests alongside whom?", template="syndicates.pairs",
                     window={"through": data.as_of.isoformat()}, measure=m_pairs, record_type="pairs", **synd))
    out.append(_fact(data, id="syndicates.new_pairs.texas", question="Which co-investor pairs are new?", template="syndicates.new_pairs",
                     window={"months": 12, "recent": [recent_start.isoformat(), data.as_of.isoformat()]}, measure=m_new_pairs, record_type="pairs",
                     **{**synd, "fact_gates": lambda m: {**timed("New means not seen together before in these records.")(m), "collecting": (
                         FAIL, "The count follows how many pages were read, not the market: one newly read round with ten names adds up to 45 pairs. Reading 179 more rounds moved it from 131 to 216.")}}))
    out.append(_fact(data, id="syndicates.leads.texas", question="Who leads?", template="syndicates.leads",
                     window={"months": 24, "recent": [lead_start.isoformat(), data.as_of.isoformat()]}, measure=m_leads,
                     **{**synd, "fact_gates": timed("A round whose date is not exact enough to fall clearly inside the 24 months is left out, and the sentence gives the count.")}))

    # -- Texas funds that filed to raise recently
    def m_funds(view):
        start = months_before(C, 12)
        rows = [(f["cik"], f["manager"], f["amount"] or None, not f["amount"]) for f in data.funds if start < f["date"] <= C]      # one row per fund
        before = sorted((f["cik"], f["manager"], f["amount"] or None, None) for f in data.funds if start < f["date"] <= C and f.get("filed_before"))
        return Measure(Side("funds", sorted(rows, key=lambda r: (-(r[2] or 0), str(r[0])))),
                       extra={"sold": sum(r[2] or 0 for r in rows), "lists": {"had_filed_a_form_d_before_without_the_venture_capital_tick": before}})
    out.append(_fact(data, id="funds.filed.texas.12m", family="funds", audience=["vc", "founder"], question="Which Texas funds filed to raise recently?",
                     template="funds.filed", window={"months": 12, "recent": [months_before(C, 12).isoformat(), C.isoformat()]}, measure=m_funds,
                     sources=["formd"], alternatives=["spv_series", "fund_label", "amount_reported"], record_type="funds",
                     fact_gates=lambda m: {"size": no_compare, "noise": enumerated, "one_company": (NA, "A list of filings; the sentence counts funds and vehicles, not managers, and fund money is shown apart from startup equity."),
                                           "collecting": (PASS, "Computed on SEC Form D alone."), "time": (PASS, f"Dated by filing date, so nothing is late; the window ends where the Form D extract ends, {day(C)}."),
                                           "corrections": (PASS, "Fund raises are kept apart from startup equity, so equity corrections do not touch them.")},
                     seen=lambda m: {"share": None, "numerator": m.a.n, "denominator": None, "what": "first Form D filings by Texas issuers ticking Venture Capital Fund; funds that never file are not seen"}))

    # -- records. Texas and metros only: one wrong sector tag would change a sector's record. The holder's amount is what it
    #    reported selling on Form D (primary money, with a full date). Every other round is compared at the most it could be.
    eq = [r for r in data.rounds if r["kind"] in ("equity", "mixed") and r["date"] and r["company"] in head and (r["amount"] or r["formd_amount"])]
    most = lambda r: max(r["amount"] or 0, r["formd_amount"] or 0)  # noqa: E731
    rec_start = months_before(C, 12)
    for sc in [sc for sc in scopes(data) if sc["type"] != "sector"]:
        def m_rec(view, sc=sc):
            rs = [r for r in eq if in_scope(comps[r["company"]], sc)]
            filed = sorted((r for r in rs if r["formd_amount"]), key=lambda r: (-r["formd_amount"], r["id"]))
            none = lambda why: Measure(Side("round", []), extra={"n": len(rs), "none": why})  # noqa: E731
            if not filed:
                return none("No tracked round here has an amount reported on Form D.")
            top = filed[0]
            others = sorted((r for r in rs if r["company"] != top["company"]), key=lambda r: (-most(r), r["id"]))
            if not others:
                return none("No other startup has a tracked round here to compare with.")
            if most(others[0]) >= top["formd_amount"]:
                return none("The largest raise reported on Form D here is not above every announced round, so no record can be claimed on primary money.")
            if top["formd_date"] <= rec_start:
                return none("The largest raise reported on Form D here is more than 12 months old, so there is no new record.")
            return Measure(Side("round", [(top["id"], top["company"], top["formd_amount"], None)]),
                           Side("next largest", [(others[0]["id"], others[0]["company"], most(others[0]), None)]), extra={"n": len(rs), "top": top, "prev": others[0]})

        def g_rec(m):
            top, prev = m.extra["top"], m.extra["prev"]
            ratio, margin = top["formd_amount"] / most(prev), top["formd_amount"] - most(prev)
            return {"size": (PASS if ratio >= RATIO else FAIL, f"{ratio:.2f} times the next largest tracked round by another startup; needs {RATIO}."),
                    "noise": (NA, "A single record, not an estimate from a sample, so there is no interval."),
                    "one_company": (SAID, "The finding is one round by one startup and says so."),
                    "collecting": (PASS, "The amount and the date are the round's own Form D. Announced rounds by others are compared at their full announced size, secondary sales included, which can only make a record harder to claim."),
                    "time": (SAID, "A record among tracked rounds since 2010, and the sentence says tracked. It is dated by the Form D date of first sale, a full date; month-only announcement dates are not used to order records."),
                    "corrections": (PASS if margin > CORRECTION_BUDGET else FAIL, f"It leads the next largest by {usd(margin)}; a correction of up to {usd(CORRECTION_BUDGET)} must not be able to reverse that.")}
        out.append(_fact(data, id=f"records.largest_round.{sc['type']}.{sc['key']}", family="records", audience=["reporter"], question="What records are in the tracked data?",
                         template="records.largest_round", measure=m_rec, fact_gates=g_rec, scope=sc, sources=["formd", "news"],
                         window={"months": 12, "recent": [rec_start.isoformat(), C.isoformat()], "record_since": "2010-01-01"},
                         alternatives=_alts(sc, "amount_reported", "news_uneven"), concentration=True,
                         seen=lambda m: {"share": None, "numerator": m.extra.get("n", 0), "denominator": None, "what": "tracked equity rounds with a known amount in this scope"}))
    return out


def all_candidates(data: Data) -> list[Candidate]:
    from . import insight_questions as second          # the second set of questions (method version 2.0); it registers its own templates
    return [*change_family(data), *size_family(data), *awards_family(data), *funds_family(data), *backers_family(data), *stage_family(data), *fact_families(data),
            *second.families(data)]


# ---- sentences: fixed templates filled with computed values -----------------------------------------------
TEMPLATES = {
    "change.raises": "{scope}: {a} tracked startups reported an equity raise on SEC Form D in {la}, {dir} from {b} in {lb} as filings stood on {vintage}.",
    "change.first_raises": "{scope}: {a} tracked startups reported their first Form D equity raise in {la}, {dir} from {b} in {lb} as filings stood on {vintage}.",
    "change.median": "{scope}: the median Form D equity raise was {va} in {la} ({na} raises), {dir} from {vb} in {lb} ({nb} raises) as filings stood on {vintage}.",
    "change.dollars": "{scope}: Form D filings show {va} of equity sold in {la}, {dir} from {vb} in {lb} as filings stood on {vintage}.",
    "change.share_10m": "{scope}: {pa} of Form D equity raises in {la} were $10M or more ({xa} of {na}), {dir} from {pb} in {lb} ({xb} of {nb}) as filings stood on {vintage}.",
    "change.share_of_texas": "{scope} had {pa} of the tracked Texas startups that reported a Form D equity raise in {la} ({xa} of {na}), {dir} from {pb} in {lb} ({xb} of {nb}) as filings stood on {vintage}.",
    "size.median": "{scope}: the median Form D equity raise in the {months} months to {end} was {va} ({na} raises), against {vb} in {rest} ({nb} raises).",
    "awards.no_equity": "{scope}: {pa} of tracked startups with $1M or more in public awards show no tracked equity round ({xa} of {na}), against {pb} in {rest} ({xb} of {nb}).{main} Left out as unknown: {unk} whose only tracked rounds are of mixed or unstated kind. Startups that later moved away, were sold or went public are counted here.",
    "funds.new_managers": "{a} Texas fund managers made a first Form D filing as a venture capital fund in {la}, {dir} from {b} in {lb}. Managers are told apart by the officers and directors their filings share.",
    "funds.presence": "{scope} is home to {pa} of Texas venture fund managers that filed a Form D in the {months} months to {end} ({xa} of {na}), and to {pb} of tracked startups that filed one ({xb} of {nb}).",
    "backers.linked": "{scope}: {pa} of tracked startups have at least one tracked investor ({xa} of {na}), against {pb} in {rest} ({xb} of {nb}).",
    "stage.median": "{scope}: the median announced {stage} round in the {months} months to {end} was {va} ({na} rounds), against {vb} in {rest} ({nb} rounds).",
    "awards.list": "{n} tracked Texas startups hold $1M or more in public awards, and we found no equity round and no investor for them. The largest is {top}, with {top_amount} in awards. Left out: {unk} whose only tracked rounds are of mixed or unstated kind, {backed} that an investor's portfolio page or a round ties to an investor, and {out} that a source shows moved away, were sold, went public or closed.",
    "quiet.list": "{n} tracked Texas startups that raised $1M or more in a single Form D filing, with no exit found and no later round in any source, have now gone longer without a new Form D raise than 9 in 10 gaps between Form D raises in their sector lasted, and no more than {cap} months, as of {end}. Statewide, 9 in 10 such gaps lasted no more than {p90} months; gaps of more than five years are not measured, and two filings less than 30 days apart are read as one raise. The records do not say why: a startup can raise without filing a Form D, or need no new money. Left out: {since} more whose tracked records show a later round of some kind, or a round with no date.",
    "newcomers.list": "At least {n} investors based outside Texas appear in a tracked Texas round for the first time in {year}: {k} pairings with {s} startups. The most common named sector is {sector} ({ks} pairings); {ko} pairings are with startups that have no named sector. Not counted: {u} more first-time investors with no known headquarters, and any investor whose round a source dates before {year}. First means first in these records, and only {named} of tracked rounds (equity, mixed or of unstated kind) name an investor.",
    "newcomers.list.tie": "At least {n} investors based outside Texas appear in a tracked Texas round for the first time in {year}: {k} pairings with {s} startups. The most common named sectors are {sector} ({ks} pairings each); {ko} pairings are with startups that have no named sector. Not counted: {u} more first-time investors with no known headquarters, and any investor whose round a source dates before {year}. First means first in these records, and only {named} of tracked rounds (equity, mixed or of unstated kind) name an investor.",
    "newcomers.list.no_sector": "At least {n} investors based outside Texas appear in a tracked Texas round for the first time in {year}: {k} pairings with {s} startups, none of which has a named sector. Not counted: {u} more first-time investors with no known headquarters, and any investor whose round a source dates before {year}. First means first in these records, and only {named} of tracked rounds (equity, mixed or of unstated kind) name an investor.",
    "syndicates.pairs": "{who} are named together in rounds of {each} tracked startups, more than any other pair. Only {named} of tracked rounds (equity, mixed or of unstated kind) name an investor.",
    "syndicates.pairs.tie": "{t} pairs of investors are each named together in rounds of {each} tracked startups, and no pair has more: {who}. Only {named} of tracked rounds (equity, mixed or of unstated kind) name an investor.",
    "syndicates.pairs.many": "{t} pairs of investors are each named together in rounds of {each} tracked startups, and no pair has more. Only {named} of tracked rounds (equity, mixed or of unstated kind) name an investor.",
    "syndicates.new_pairs": "{n} pairs of investors that each had a tracked Texas round before were named together for the first time in the 12 months to {end}, in {r} rounds of {s} startups. Left out for lack of an exact date: {u} rounds that name investors. First means first in these records, and only {named} of tracked rounds (equity, mixed or of unstated kind) name an investor.",
    "syndicates.leads": "{who} is named as lead in {each} tracked Texas rounds of {s} startups in the 24 months to {end}, more than any other investor we found. Of {all} tracked rounds in that time, {with_lead} name a lead; {u} more rounds that name a lead could not be placed for lack of an exact date.",
    "syndicates.leads.tie": "{t} investors are each named as lead in {each} tracked Texas rounds in the 24 months to {end}, and no investor we found has more: {who}. Of {all} tracked rounds in that time, {with_lead} name a lead; {u} more rounds that name a lead could not be placed for lack of an exact date.",
    "funds.filed": "{n} Texas funds and single-deal vehicles made a first Form D filing as a venture capital fund in the 12 months to {end}. {zero} of them had reported nothing sold; the others had reported {sold} in all. {before} had filed a Form D before without ticking venture capital. This is money raised by funds, not by startups.",
    "records.largest_round": "{company}'s {amount} raise, reported on SEC Form D with a first sale on {date}, is the largest tracked equity round {where}, {ratio} the next largest by another startup ({prev_company}, {prev_amount}, {prev_year}). The amount is what the company itself reported selling; other rounds are compared at their full announced size.",
}
QUIET_CAP_MONTHS = 60

# One sentence of at most HEADLINE_MAX characters for each finding, true on its own, with no brackets. Filled with the same
# computed values as the sentence. The first template that fits is used; a later one leaves out a long name.
HEADLINE_MAX = 90
HEADLINES = {
    "change.raises": ["{scope}: {a} startups raised on Form D, {dir} from {b} as first counted.",
                        "{scope}: Form D raisers {dir} from {b} to {a} as first counted."],
    "change.first_raises": ["{scope}: {a} first-time Form D raisers, {dir} from {b} as first counted.",
                        "{scope}: first Form D raises {dir} from {b} to {a} as first counted."],
    "change.median": ["{scope}: median Form D raise {va}, {dir} from {vb} as first counted."],
    "change.dollars": ["{scope}: {va} of equity sold on Form D, {dir} from {vb} as first counted.",
                        "{scope}: Form D equity {dir} from {vb} to {va} as first counted."],
    "change.share_10m": ["{scope}: {pa} of Form D raises were $10M or more, {dir} from {pb}."],
    "change.share_of_texas": ["{scope} had {pa} of Texas startups raising on Form D, {dir} from {pb}."],
    "size.median": ["{scope}: median Form D raise {va}, against {vb} in {rest}.",
                        "{scope}: median Form D raise {va}; {vb} in {rest}."],
    "awards.no_equity": ["$1M+ award winners with no equity round seen: {pa} in {scope}, {pb} in {rest}.",
                         "{scope}: no equity round seen for {pa} of startups with $1M+ in awards; {pb} in {rest}.",
                         "{scope}: no equity round seen for {pa} with $1M+ in awards; {pb} in {rest}.",
                         "{scope}: no equity seen for {pa} with $1M+ in awards; {pb} in {rest}.",
                         "{scope}: no equity seen for {pa} with $1M+ awards; {pb} {else_}."],
    "funds.new_managers": ["{a} new Texas venture fund managers filed a Form D, {dir} from {b} the window before."],
    "funds.presence": ["{scope} has {pa} of Texas venture fund managers and {pb} of startups that filed.",
                       "{scope}: {pa} of Texas fund managers, {pb} of startups that filed."],
    "backers.linked": ["{scope}: {pa} of tracked startups have a tracked investor, against {pb} {else_}.",
                       "{scope}: {pa} have a tracked investor, against {pb} {else_}."],
    "stage.median": ["{scope}: median announced {stage} round {va}, against {vb} in {rest}.",
                     "{scope}: median announced {stage} round {va}, against {vb} {else_}.",
                        "{scope}: median {stage} round {va}; {vb} {else_}."],
    "awards.list": ["{n} Texas startups hold $1M+ in public awards; we found no equity round or investor."],
    "quiet.list": ["{n} Texas startups have gone unusually long, up to 5 years, without a new Form D raise.",
                   "{n} Texas startups have gone unusually long, up to 5 years, with no new Form D raise."],
    "newcomers.list": ["At least {n} out-of-state investors are new to our records of Texas rounds in {year}."],
    "newcomers.list.tie": ["At least {n} out-of-state investors are new to our records of Texas rounds in {year}."],
    "newcomers.list.no_sector": ["At least {n} out-of-state investors are new to our records of Texas rounds in {year}."],
    "syndicates.pairs": ["{who} are named together in rounds of {each} tracked startups.",
                         "One pair of investors is named together in rounds of {each} tracked startups."],
    "syndicates.pairs.tie": ["{t} pairs of investors are each named together in rounds of {each} tracked startups."],
    "syndicates.pairs.many": ["{t} pairs of investors are each named together in rounds of {each} tracked startups."],
    "syndicates.new_pairs": ["{n} pairs of investors with earlier Texas rounds were first named together in 12 months."],
    "syndicates.leads": ["{who} leads {each} of the {with_lead} Texas rounds in 24 months where we found a named lead.",
                         "{who} leads {each} of {with_lead} Texas rounds in 24 months with a named lead.",
                         "One investor leads {each} of the {with_lead} Texas rounds in 24 months where we found a named lead."],
    "syndicates.leads.tie": ["{t} investors each lead {each} of the {with_lead} Texas rounds in 24 months where we found a named lead.",
                             "{t} investors each lead {each} of {with_lead} Texas rounds in 24 months with a named lead."],
    "funds.filed": ["{n} Texas funds and deal vehicles first filed as venture funds in 12 months; {zero} sold $0.",
                    "{n} Texas funds and vehicles first filed as venture funds in 12 months; {zero} sold $0."],
    "records.largest_round": ["{company} reported a {amount} raise on Form D, the largest tracked equity round {where}.",
                              "A {amount} raise reported on Form D is the largest tracked equity round {where}.",
                        "A {amount} Form D raise is the largest tracked equity round {where}.",
                        "{amount} on Form D: the largest tracked equity round {where}."],
}
# Words a single fact's headline may not use: it lists records and has tested no difference.
COMPARISON_WORDS = re.compile(r"\b(than|against|versus|vs|compared|up from|down from|more|fewer|less|higher|lower|most|least|largest|smallest|elsewhere|rest of|other sectors)\b", re.I)
# Plain explanations of specialist words, 15 words at most. A finding carries the entries whose word it uses.
TERMS = {
    "Form D": (r"Form D", "A notice a company files with the SEC after selling securities without registering them."),
    "public awards": (r"public award|award winner", "Government research grants and contracts, such as SBIR and STTR, CPRIT and Texas state funds."),
    "lead": (r"\blead\b|\bled\b", "The investor an announcement names as leading the round, usually the one setting its terms."),
    "first sale": (r"first sale|first sold", "The date a Form D gives for the first sale of securities in the offering."),
    "tracked": (r"\btracked\b", "In the records collected here from public sources; not every startup or round."),
    "median": (r"\bmedian\b", "The middle value: half are above it and half below."),
    "single-deal vehicle": (r"single-deal vehicle", "A fund set up to make one investment, often filed under an administrator's name."),
    "first cheque": (r"first cheque", "The earliest round of a startup in which a source names that investor."),
    "cohort year": (r"cohort year", "The year a program's own list gives for a startup's class."),
    "equity": (r"\bequity\b", "A sale of shares in the company, as opposed to debt, grants or contracts."),
    "fund manager": (r"fund manager", "The firm behind one or more funds, told apart here by shared officers and directors."),
    "out-of-state": (r"out-of-state|outside Texas|based elsewhere", "With a headquarters, as its own site or SEC registration states it, outside Texas."),
}


def headline_for(tpl: str, v: dict) -> str:
    """The first headline template for this sentence that fits. No fit is a fault in the templates, so the build stops."""
    for h in HEADLINES[tpl]:
        try:
            text = h.format(**v)
        except KeyError:
            continue
        if "None" not in text and len(text) <= HEADLINE_MAX and not re.search(r"[()\[\]{}]", text):
            return text
    raise ValueError(f"{tpl}: no headline of {HEADLINE_MAX} characters or fewer can be made from {v}")


def terms_for(*texts: str) -> dict:
    return {term: plain for term, (pattern, plain) in TERMS.items() if any(re.search(pattern, t) for t in texts)}


def ranked(shipped: list, new_families: set) -> list:
    """The order for the page, by a rule fixed in advance: tested comparisons (smallest adjusted p-value first), then single
    facts that name a company or an investor, then findings whose family is new in this method version, then the rest; ties
    by id. Walking that order, a finding is held back from the first RANK_TOP while RANK_PER_FAMILY of its family are there."""
    def tier(r):
        return 0 if r["kind"] == "comparison" else 1 if r["names"] else 2 if r["family"] in new_families else 3
    order = sorted(shipped, key=lambda r: (tier(r), (r["effect"] or {}).get("p_adjusted") or 0, r["id"]))
    top = []
    for r in order:
        if len(top) < RANK_TOP and sum(1 for t in top if t["family"] == r["family"]) < RANK_PER_FAMILY:
            top.append(r)
    rest = [r for r in order if not any(r is t for t in top)]
    out = top + rest
    for n, r in enumerate(out, 1):
        r["rank"] = n
    return out


RANK_TOP, RANK_PER_FAMILY = 6, 2
NAME_UP_TO = 5      # tied pairs are named in the sentence up to this many; beyond it only their number is given


def _shown(kind: str, v) -> str:
    return usd(v) if kind in ("median_ratio", "sum_ratio") else pct(v) if kind == "proportion" else num(v)


def values(c: Candidate, m: Measure, s: dict | None, data: Data) -> tuple[str, dict]:
    """The template to use and the values that fill it. Every value is computed; none is typed in."""
    tpl = c.template
    v = {"scope": c.scope["name"], "end": day(data.cutoff), "months": c.window.get("months"), "rest": rest_of(c.scope),
         "else_": "in other sectors" if c.scope["type"] == "sector" else "elsewhere"}
    if c.kind != "fact":
        up = direction(c.kind, s["effect"]) > 0
        v.update(la=m.a.label, lb=m.b.label, dir="up" if up else "down", a=num(m.a.n), b=num(m.b.n), na=num(s["n_a"]), nb=num(s["n_b"]),
                 xa=num(m.a.x), xb=num(m.b.x), va=_shown(c.kind, s["value_a"]) if s["value_a"] is not None else "unknown",
                 vb=_shown(c.kind, s["value_b"]) if s["value_b"] is not None else "unknown")
        v.update(pa=v["va"], pb=v["vb"])
        if c.window.get("earlier_counted_as_of"):
            v["vintage"] = day(date.fromisoformat(c.window["earlier_counted_as_of"]))
        if tpl == "awards.no_equity":
            v.update(unk=num(len(m.extra.get("lists", {}).get("left_out_only_rounds_of_mixed_or_unstated_kind", []))),
                     main=" Each startup is counted in its main sector only." if c.scope["type"] == "sector" else "")
        if c.family == "stage":
            v.update(stage={"seed": "seed", "series-a": "Series A", "series-b": "Series B"}[c.scope["stage"]], end=day(data.as_of))
        if c.describe:
            more = dict(c.describe(m, s, data))
            tpl = more.pop("_template", tpl)
            v.update(more)
        return tpl, v
    x, rows = m.extra, m.a.rows
    lists = x.get("lists", {})
    name = lambda i: data.investors[i]["name"]  # noqa: E731
    ns = named_share(data)
    v.update(n=num(len(rows)), named=pct(ns["share"] or 0))
    if c.template == "awards.list":
        v.update(top=data.companies[rows[0][1]]["name"], top_amount=usd(rows[0][2]), out=num(len(lists["left_out_moved_sold_public_or_closed"])),
                 unk=num(len(lists.get("left_out_only_rounds_of_mixed_or_unstated_kind", []))), backed=num(len(lists.get("left_out_an_investor_is_tied_to_it", []))))
        v["_names"] = [v["top"]]
    elif c.template == "quiet.list":
        v.update(p90=round(x["p90_days"] / 30.44), cap=QUIET_CAP_MONTHS, since=num(len(lists["left_out_later_or_undated_round"])))
    elif c.template == "newcomers.list":
        top = x["top_sectors"]
        v.update(n=num(len({r[0] for r in rows})), k=num(len(rows)), s=num(len({r[1] for r in rows})), year=x["year"],
                 ks=num(len(lists[f"pairings_in_sector:{top[0]}"])) if top else None,
                 ko=num(len(lists["pairings_with_no_named_sector"])), u=num(len({r[0] for r in lists["first_time_investors_with_no_known_headquarters"]})),
                 sector=" and ".join(sorted(data.sector_names.get(k, k) for k in top)) or None)
        tpl = c.template + (".no_sector" if not top else "" if len(top) == 1 else ".tie")
    elif c.template == "syndicates.pairs":
        tied = x["tied"]
        v.update(each=num(x["each"]), t=num(len(tied)), who="; ".join(f"{name(a)} and {name(b)}" for a, b in tied) if len(tied) <= NAME_UP_TO else None)
        tpl = c.template + ("" if len(tied) == 1 else ".tie" if len(tied) <= NAME_UP_TO else ".many")
        v["_names"] = [name(i) for pair in tied for i in pair] if len(tied) <= NAME_UP_TO else []
    elif c.template == "syndicates.leads":
        tied = x["tied"]
        startups = lambda k: len({r[1] for r in lists[f"led_by:{k}"]})  # noqa: E731
        v.update(each=num(x["each"]), t=num(len(tied)), end=day(data.as_of), with_lead=num(len(lists["rounds_naming_a_lead"])), all=num(len(lists["tracked_rounds_in_the_window"])),
                 u=num(len(lists["lead_rounds_with_no_usable_date"])),
                 s=num(startups(tied[0])),
                 who=name(tied[0]) if len(tied) == 1 else "; ".join(f"{name(k)} ({num(startups(k))} startups)" for k in tied))
        tpl = c.template + ("" if len(tied) == 1 else ".tie")
        v["_names"] = [name(k) for k in tied]
    elif c.template == "syndicates.new_pairs":
        v.update(n=num(len({r[0] for r in rows})), s=num(len({r[1] for r in rows})), r=num(len(lists["rounds_the_pairs_come_from"])),
                 u=num(len(lists["named_rounds_with_no_usable_date"])), end=day(data.as_of))
    elif c.template == "funds.filed":
        v.update(zero=num(sum(1 for r in rows if r[3])), sold=usd(x["sold"]), before=num(len(lists.get("had_filed_a_form_d_before_without_the_venture_capital_tick", []))))
    elif c.family == "records":
        top, prev = x["top"], x["prev"]
        bound = max(prev["amount"] or 0, prev["formd_amount"] or 0)
        v.update(company=data.companies[top["company"]]["name"], amount=usd(top["formd_amount"]), date=day(top["formd_date"]),
                 where="in Texas" if c.scope["type"] == "texas" else f"in the {c.scope['name']} area",
                 ratio=times(top["formd_amount"] / bound), prev_company=data.companies[prev["company"]]["name"], prev_amount=usd(bound), prev_year=prev["date"].year)
        v["_names"] = [v["company"], v["prev_company"]]
    if c.describe:
        more = dict(c.describe(m, s, data))
        tpl = more.pop("_template", tpl)
        v.update(more)
    return tpl, v


# ---- the run -------------------------------------------------------------------------------------------
GATES = ["size", "evidence", "noise", "collecting", "one_company", "time", "corrections"]
NOTHING = "nothing_to_report"   # not a gate: the candidate was tried and there was no record to make a statement about


def _r(x, nd=4):
    if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
        return None
    return round(x, nd) if isinstance(x, float) else x


def _records_of(c: Candidate, m: Measure) -> dict:
    """The ids of every record behind a finding, by type."""
    rows = m.a.rows + (m.b.rows if m.b else [])
    ids = sorted({str(r[0]) for r in rows if r[0] is not None})
    extra_rows = [(k, r) for k, rs in m.extra.get("lists", {}).items() for r in rs]
    out = {"companies": sorted({r[1] for r in rows}), "rounds": [], "investors": [], "funds": []}
    if c.record_type == "rounds":
        out["rounds"] = ids
    elif c.record_type == "investors":
        out["investors"] = ids
    elif c.record_type == "pairs":
        out["investors"] = sorted({i for p in ids for i in p.split("|")})
    elif c.record_type == "funds":             # fund rows carry a manager key, not a startup; the startup side keeps its ids
        out["funds"] = sorted({str(r[0]) for r in rows if str(r[0]) != str(r[1])})
        out["companies"] = sorted({r[1] for r in rows if str(r[0]) == str(r[1])})
    for k, r in extra_rows:                    # the lists a sentence counts besides its two sides
        if c.record_type != "funds":
            out["companies"] = sorted(set(out["companies"]) | {r[1]})
        if str(r[0]) == str(r[1]) or (k == "programs_with_a_dated_cohort"):
            continue                           # a row about a startup, or a program's name beside a startup
        if ":" in str(r[0]) and "|" not in str(r[0]):
            out["rounds"] = sorted(set(out["rounds"]) | {str(r[0])})
        elif c.record_type == "investors":
            out["investors"] = sorted(set(out["investors"]) | {str(r[0])})
    return out


def _side(c: Candidate, side: Side | None, value) -> dict | None:
    if side is None:
        return None
    return {"label": side.label, "n": side.n, "value": _r(value), "rows": [[r[0], r[1], _r(r[2], 0), (int(bool(r[3])) if r[3] is not None else None)] for r in side.rows]}


READING_HIDE, READING_DRAWS, READING_MAX = 0.10, 20, 0.25      # the reading test: share of named rounds hidden, draws, largest mean move


def hide_named(data: Data, seed: int) -> Data:
    """The data as if READING_HIDE of the rounds that name an investor had not been read: their names and links go, a round
    known only from an announcement goes altogether, and one that is also on Form D stays, unannounced."""
    named = sorted(r["id"] for r in data.rounds if r["investors"])
    gone = set(random.Random(seed).sample(named, round(READING_HIDE * len(named))))
    rounds = [r if r["id"] not in gone else {**r, "investors": [], "leads": [], "announced": False} for r in data.rounds if r["id"] not in gone or r["formd"]]
    return replace(data, rounds=rounds, links=[l for l in data.links if l["round_id"] not in gone])


_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def headline_move(old: str, new: str | None) -> float:
    """The largest relative change in any number of a headline; 1 when the wording itself changed or nothing can be stated."""
    if new is None or _NUMBER.sub("#", old) != _NUMBER.sub("#", new):
        return 1.0
    pairs = zip((float(x.replace(",", "")) for x in _NUMBER.findall(old)), (float(x.replace(",", "")) for x in _NUMBER.findall(new)))
    return max((abs(b - a) / a if a else float(b != a) for a, b in pairs), default=0.0)


def headline_on(c: Candidate | None, data: Data) -> str | None:
    """The headline a candidate would carry on this data, or None when it has nothing to state."""
    if c is None:
        return None
    m = c.measure(View())
    if m is None or not m.a.rows or (c.kind != "fact" and not (m.b and m.b.rows)):
        return None
    try:
        tpl, v = values(c, m, None if c.kind == "fact" else evaluate(c, m, 0.95, with_p=False), data)
        return headline_for(tpl, v)
    except (ValueError, KeyError, ZeroDivisionError):
        return None


def reading_test(data: Data, shipped: list, rebuild: Callable) -> dict:
    """For each finding that passed every gate: how far its headline moves when a tenth of the named rounds are hidden
    (DECISIONS.md 146). A finding that moves by more than READING_MAX on average measures how much was read."""
    moves = {r["id"]: [] for r in shipped}
    for seed in range(READING_DRAWS):
        less = hide_named(data, seed)
        cands = {c.id: c for c in rebuild(less)}
        for r in shipped:
            moves[r["id"]].append(headline_move(r["headline"], headline_on(cands.get(r["id"]), less)))
    return {k: {"hidden_share": READING_HIDE, "draws": READING_DRAWS, "mean_move": _r(sum(v) / len(v)), "largest_move": _r(max(v)), "limit": READING_MAX}
            for k, v in moves.items()}


def run_engine(data: Data, cands: list[Candidate] | None = None, draws_final: int = 20000, reading: Callable | None = None) -> dict:
    """Measure every candidate, apply every gate, and return shipped insights and the rejected log. With `reading`, a
    function that builds the candidates again on other data, findings that fail the reading test are withheld too."""
    cands = cands if cands is not None else all_candidates(data)
    work = []
    for c in cands:
        m = c.measure(View())
        if c.kind == "fact":
            work.append({"c": c, "m": m, "s": None, "gates": None})
            continue
        if m is None or not m.a.n or not m.b.n:
            work.append({"c": c, "m": m, "s": None, "gates": None, "empty": True})
            continue
        quick, shares = point(c, m)
        n_a, n_b = (len(m.a.amounts), len(m.b.amounts)) if c.kind in ("median_ratio", "sum_ratio") else (m.a.n, m.b.n)
        worth = size_ok(c.kind, quick, shares) and min(n_a, n_b) >= MIN_N
        s = evaluate(c, m, 0.95, with_p=worth)      # a resampled p-value is only drawn where it can matter; the rest count as p = 1
        work.append({"c": c, "m": m, "s": s, "gates": run_gates(c, m, s)})
    tested = [w for w in work if w["c"].kind != "fact"]
    ps = [w["s"]["p"] if w["s"] else 1.0 for w in tested]
    keep, adj = st.benjamini_hochberg(ps, Q) if ps else ([], [])
    level = st.adjusted_level(sum(keep), len(ps), Q)
    for w, k, a in zip(tested, keep, adj):
        w["p_adjusted"] = a
        if not w["s"]:
            continue
        s, g = w["s"], w["gates"]
        if not k:
            g["noise"] = gate(FAIL, f"p = {s['p']:.4f}; after Benjamini-Hochberg across {len(ps)} comparisons it is {a:.3f}, above {Q}.", p=s["p"], p_adjusted=a)
            continue
        if g["size"]["status"] == PASS and g["evidence"]["status"] == PASS:
            c = w["c"]
            wide = (evaluate(c, w["m"], level, with_p=False) if c.kind in ("count_ratio",) else
                    st.proportion_diff(w["m"].a.x, w["m"].a.n, w["m"].b.x, w["m"].b.n, level, salt=c.id, draws=draws_final) if c.kind == "proportion" else
                    (st.median_ratio if c.kind == "median_ratio" else st.sum_ratio)(w["m"].a.amounts, w["m"].b.amounts, level, salt=c.id, draws=draws_final, with_p=False))
            s["low_adjusted"], s["high_adjusted"], s["level_adjusted"] = wide["low"], wide["high"], level
            ok = st.excludes(wide["low"], wide["high"], s["null"])
            g["noise"] = gate(PASS if ok else FAIL, f"p = {s['p']:.2g}, {a:.2g} after Benjamini-Hochberg across {len(ps)} comparisons. The {100 * level:.2f}% interval, widened for "
                              f"selection, is {wide['low']:.2f} to {wide['high']:.2f} and {'excludes' if ok else 'includes'} no difference.", p=s["p"], p_adjusted=a, low=wide["low"], high=wide["high"], level=level)
        else:
            g["noise"] = gate(NA, "Not run: the candidate had already failed size or evidence.", p=s["p"], p_adjusted=a)
    shipped, rejected = [], []
    for w in work:
        c, m, s = w["c"], w["m"], w["s"]
        if c.kind == "fact":
            if not m or not m.a.rows:
                rejected.append(_reject(c, None, None, NOTHING, (m.extra.get("none") if m else None) or "No record matches the definition."))
                continue
            fg = c.fact_gates(m)
            g = {k: gate(*fg[k]) for k in GATES if k in fg}
            g["evidence"] = gate(SAID, "A single-fact item, labelled as one: it lists records and estimates nothing.")
        elif w.get("empty"):
            rejected.append(_reject(c, None, None, NOTHING, "One side has no records at all, so there is nothing to compare."))
            continue
        else:
            g = w["gates"]
        g = {k: g[k] for k in GATES}
        failed = [k for k in GATES if g[k]["status"] == FAIL]
        if failed:
            rejected.append(_reject(c, m, s, failed[0], g[failed[0]]["detail"], failed, w.get("p_adjusted")))
            continue
        tpl, v = values(c, m, s, data)
        rec = {
            "id": c.id, "family": c.family, "kind": "single_fact" if c.kind == "fact" else "comparison", "label": "Single fact" if c.kind == "fact" else None,
            "audience": c.audience, "question": c.question, "headline": headline_for(tpl, v), "finding": TEMPLATES[tpl].format(**v), "template": tpl,
            "scope": c.scope, "window": c.window, "test": None if c.kind == "fact" else c.kind,
            "numbers": _numbers(c, m, s), "filled": {k: v[k] for k in sorted(v) if v[k] is not None and not k.startswith("_")},
            "names": sorted({str(x) for x in v.get("_names", []) if x}),
            "comparison": None, "effect": None, "sample": {"a": m.a.n, "b": m.b.n if m.b else None},
            "sources": [SOURCES[k] for k in c.sources],
            "seen": c.seen(m) if c.seen else None, "method_version": METHOD_VERSION,
            "sides": {"a": _side(c, m.a, s["value_a"] if s else None), "b": _side(c, m.b, s["value_b"] if s else None),
                      "also": {k: _side(c, Side(k, rs), None) for k, rs in m.extra.get("lists", {}).items()}},
            "record_type": c.record_type, "records": _records_of(c, m),
            "tests": g, "alternatives": c.alternatives,
        }
        if s:
            rec["comparison"] = {"what": m.b.label, "value": _r(s["value_b"]), "against": m.a.label, "against_value": _r(s["value_a"])}
            rec["effect"] = {"unit": "percentage_points" if c.kind == "proportion" else "ratio", "value": _r(s["effect"]), "low": _r(s.get("low_adjusted")),
                             "high": _r(s.get("high_adjusted")), "level": _r(s.get("level_adjusted"), 5), "low_95": _r(s["low"]), "high_95": _r(s["high"]),
                             "p": _r(s["p"], 6), "p_adjusted": _r(w.get("p_adjusted"), 6)}
            rec["sample"] = {"a": s["n_a"], "b": s["n_b"]}
        elif c.template == "records.largest_round":
            top, bound = m.extra["top"], m.b.rows[0][2]
            rec["comparison"] = {"what": "next largest tracked round by another startup, at its full announced size", "value": bound, "against": "this raise as reported on Form D",
                                 "against_value": top["formd_amount"]}
            rec["effect"] = {"unit": "ratio", "value": _r(top["formd_amount"] / bound)}
        if m.extra.get("ranking"):
            rec["ranking"] = [{"investors": ids, "names": [data.investors[i]["name"] for i in ids], "n": n, "companies": cos} for ids, n, cos in m.extra["ranking"]]
        rec["terms"] = terms_for(rec["headline"], rec["finding"])
        wrong = counts_not_reproduced(rec)
        if wrong:                                  # a fault in the code, not a weak finding: stop the build
            raise ValueError(f"{c.id}: the sentence or headline gives {wrong}, which its record lists do not reproduce: {rec['headline']} | {rec['finding']}")
        if rec["kind"] == "single_fact" and not rec["comparison"] and COMPARISON_WORDS.search(re.sub(r" or more|\bat least\b", "", rec["headline"], flags=re.I)):
            raise ValueError(f"{c.id}: a single fact's headline may not sound like a comparison: {rec['headline']}")
        shipped.append(rec)
    if reading and shipped:
        by_id = {w["c"].id: w for w in work}
        result, kept = reading_test(data, shipped, reading), []
        for rec in shipped:
            t = rec["reading"] = result[rec["id"]]
            if t["mean_move"] > READING_MAX:
                w = by_id[rec["id"]]
                rejected.append(_reject(w["c"], w["m"], w["s"], "collecting", f"With the investor names of {pct(READING_HIDE)} of rounds hidden at random, {READING_DRAWS} times, the headline moved by "
                                        f"{pct(t['mean_move'])} on average; the limit is {pct(READING_MAX)}. It measures how much was read. The headline was: {rec['headline']}",
                                        ["collecting"], w.get("p_adjusted")))
            else:
                kept.append(rec)
        shipped = kept
    shipped = ranked(shipped, {w["c"].family for w in work if w["c"].since == SECOND_SET})
    by_gate = Counter(r["stopped_by"] for r in rejected)
    counts = {"tried": len(work), "shipped": len(shipped), "rejected": len(rejected),
              "comparisons_tried": len(tested), "comparisons_shipped": sum(1 for r in shipped if r["kind"] == "comparison"),
              "single_facts_tried": len(work) - len(tested), "single_facts_shipped": sum(1 for r in shipped if r["kind"] == "single_fact"),
              "passed_benjamini_hochberg": int(sum(keep)), "interval_level_after_selection": _r(level, 5),
              "rejected_by_first_failed_gate": {k: by_gate.get(k, 0) for k in [*GATES, NOTHING]},
              "by_family": {f: {"tried": sum(1 for w in work if w["c"].family == f), "shipped": sum(1 for r in shipped if r["family"] == f)}
                            for f in sorted({w["c"].family for w in work})}}
    return {"insights": shipped, "rejected": rejected, "counts": counts, "candidates": {w["c"].id: w["c"] for w in work}}


_NOT_COUNTS = re.compile(r"\$[\d.,]+[KMB]?|[\d.,]+%|[A-Z][a-z]+ \d{1,2}, \d{4}|\b(?:19|20)\d\d\b|\b\d+(?: to \d+)? (?:months|years|days)\b|\b[\d.]+ times\b|\b\d+ in \d+\b")


def reproducible_counts(rec: dict) -> set:
    """Every count that can be made from a finding's own published record lists: for each list, its rows, its distinct
    records, its distinct startups, its flagged and unflagged rows, its rows that carry an amount, and the size of each
    group of rows that share a record id. Lists whose names share a prefix (one per tied investor) are also counted."""
    out, also = set(), rec["sides"].get("also") or {}
    for side in [rec["sides"]["a"], rec["sides"]["b"], *also.values()]:
        if not side:
            continue
        rows = side["rows"]
        groups = defaultdict(set)
        for r in rows:
            groups[r[0]].add(r[1])
        out |= {len(rows), len(groups), len({r[1] for r in rows}), sum(1 for r in rows if r[3]), sum(1 for r in rows if not r[3]), sum(1 for r in rows if r[2])}
        out |= {len(g) for g in groups.values()} | {sum(1 for r in rows if r[0] == k) for k in groups}
    out |= set(Counter(k.split(":")[0] for k in also if ":" in k).values())
    return out


def counts_not_reproduced(rec: dict) -> list:
    """The counts in a finding's sentence that its own record lists do not reproduce. Dollar amounts, percentages, dates,
    lengths of time, ratios and names are not counts; neither are numbers fixed in the template's own wording."""
    names = [str(rec["filled"][k]) for k in ("scope", "top", "company", "prev_company", "sector", "la", "lb") if k in rec["filled"]]
    names += [n for r in rec.get("ranking", []) for n in r["names"]] + list(rec.get("names", []))
    text = rec["finding"] + " " + rec.get("headline", "")
    for n in sorted(names, key=len, reverse=True):        # a name such as "8VC" or "Made-Up 7" is not a count
        text = text.replace(n, " ")
    said = [int(t.replace(",", "")) for t in re.findall(r"\d[\d,]*", _NOT_COUNTS.sub(" ", text))]
    have = reproducible_counts(rec)
    return [n for n in said if n not in have]


def _numbers(c: Candidate, m: Measure, s: dict | None) -> dict:
    """The computed numbers behind the sentence, unformatted."""
    out = {"n_a": m.a.n, "n_b": m.b.n if m.b else None}
    if s:
        out.update(n_a=s["n_a"], n_b=s["n_b"], value_a=_r(s["value_a"]), value_b=_r(s["value_b"]))
        if c.kind == "proportion":
            out.update(x_a=m.a.x, x_b=m.b.x)
    for k, x in m.extra.items():
        if isinstance(x, (int, float)) and not isinstance(x, bool):
            out[k] = _r(x)
        elif isinstance(x, dict) and all(isinstance(y, (int, float)) for y in x.values()):
            out[k] = {str(a): b for a, b in sorted(x.items(), key=lambda t: str(t[0]))}
    return out


def _reject(c: Candidate, m, s, stopped: str, reason: str, failed=None, p_adj=None) -> dict:
    return {"id": c.id, "family": c.family, "kind": "single_fact" if c.kind == "fact" else c.kind, "audience": "|".join(c.audience), "scope_type": c.scope["type"],
            "scope": c.scope["key"], "window_months": c.window.get("months"), "n_a": s["n_a"] if s else (m.a.n if m else None),
            "n_b": s["n_b"] if s else (m.b.n if m and m.b else None), "value_a": _r(s["value_a"]) if s else None, "value_b": _r(s["value_b"]) if s else None,
            "effect": _r(s["effect"]) if s else None, "low_95": _r(s["low"]) if s else None, "high_95": _r(s["high"]) if s else None,
            "p": _r(s["p"], 6) if s else None, "p_adjusted": _r(p_adj, 6), "stopped_by": stopped, "failed_gates": "|".join(failed or [stopped]), "reason": reason}


# ---- reference tables for founders (described, not tested) -------------------------------------------
def benchmarks(data: Data) -> dict:
    """What tracked rounds look like: median, quartiles, range and sample size. These are descriptions, not findings;
    a cell with fewer than 20 rounds is left out and counted."""
    start, C = present(data)
    rows, small = [], 0

    def cell(basis, scope, stage, amounts, window, note):
        nonlocal small
        if len(amounts) < MIN_N:
            small += 1
            return
        a = np.sort(np.asarray(amounts, float))
        g = st.rng("bench", basis, scope["key"], stage)
        boots = np.median(a[g.integers(0, len(a), (2000, len(a)))], axis=1)
        rows.append({"basis": basis, "scope": scope, "stage": stage, "n": len(a), "median": float(np.median(a)), "p10": float(np.quantile(a, .10)), "p25": float(np.quantile(a, .25)),
                     "p75": float(np.quantile(a, .75)), "p90": float(np.quantile(a, .90)), "min": float(a[0]), "max": float(a[-1]), "median_low_95": float(np.quantile(boots, .025)),
                     "median_high_95": float(np.quantile(boots, .975)), "window": window, "note": note})
    fd = [o for o in formd_window(data, View(), start, C, C) if o["amount_then"] > 0]
    for sc in scopes(data):
        cell("form_d", sc, None, [o["amount_then"] for o in fd if in_scope(data.companies[o["company"]], sc)], [start.isoformat(), C.isoformat()], "amount_reported")
    s60 = months_before(data.as_of, 60)
    ann = [r for r in data.rounds if r["kind"] == "equity" and r["amount"] and r["date"] and s60 < r["date"] <= data.as_of and data.companies[r["company"]]["headline"]
           and r["stage"] not in ("unstated", "other")]
    for sc in [s for s in scopes(data) if s["type"] != "sector"]:
        for stage in ("pre-seed", "seed", "series-a", "series-b", "series-c"):
            cell("announced_stage", sc, stage, [r["amount"] for r in ann if r["stage"] == stage and in_scope(data.companies[r["company"]], sc)],
                 [s60.isoformat(), data.as_of.isoformat()], "stage_wording")
    return {"gated": False, "min_n": MIN_N, "cells_left_out_for_small_n": small, "rows": rows,
            "note": "Descriptions of tracked rounds, not tested findings. Form D rows use every equity raise reported in the window; stage rows use only rounds whose "
                    "announcement states a stage, which come from news collected unevenly across metros."}


def _lookup(data: Data, insights: list) -> dict:
    """Name, date, amount and source for every record an insight points at, so the page can open them without another file."""
    want = {k: set() for k in ("companies", "rounds", "investors", "funds")}
    for i in insights:
        for k in want:
            want[k] |= set(i["records"][k])
    rounds = {r["id"]: r for r in data.rounds}
    funds = {f["cik"]: f for f in data.funds}
    return {
        "companies": {k: data.companies[k]["name"] for k in sorted(want["companies"]) if k in data.companies},
        # counted, but with no known location, so not on the map and not in core.json: show the name without a link
        "companies_not_in_core": sorted(k for k in want["companies"] if k in data.companies and not data.companies[k].get("on_map", True)),
        "rounds": {k: [rounds[k]["company"], rounds[k]["date"].isoformat() if rounds[k]["date"] else None, rounds[k]["amount"], rounds[k]["url"]]
                   for k in sorted(want["rounds"]) if k in rounds},
        "investors": {k: data.investors[k]["name"] for k in sorted(want["investors"]) if k in data.investors},
        "funds": {k: [funds[k]["name"], funds[k]["city"], funds[k]["date"].isoformat(), funds[k]["amount"], funds[k]["url"]] for k in sorted(want["funds"]) if k in funds},
    }


REJECT_COLS = ["id", "family", "kind", "audience", "scope_type", "scope", "window_months", "n_a", "n_b", "value_a", "value_b", "effect", "low_95", "high_95",
               "p", "p_adjusted", "stopped_by", "failed_gates", "reason"]


def run(con) -> dict:
    data = load(con)
    res = run_engine(data, reading=all_candidates)
    payload = {
        "method_version": METHOD_VERSION, "as_of": data.as_of.isoformat(), "form_d_through": data.cutoff.isoformat(),
        "thresholds": {"ratio": RATIO, "points": POINTS, "min_records_each_side": MIN_N, "false_discovery_rate": Q, "correction_budget_usd": CORRECTION_BUDGET},
        "gates": GATES, "counts": res["counts"], "filing_lag": filing_lag(data), "named_investor_share": named_share(data),
        "alternatives": ALTERNATIVES, "insights": res["insights"], "benchmarks": benchmarks(data),
    }
    payload["lookup_file"] = "insights_records.json"
    # the build these findings belong to: core.json from the same build holds exactly this many startups
    payload["built_on"] = {"tracked_startups": len(data.companies), "startups_in_core": sum(1 for c in data.companies.values() if c["on_map"])}
    config.SITE_DATA.mkdir(parents=True, exist_ok=True)
    (config.SITE_DATA / "insights.json").write_text(json.dumps(payload, separators=(",", ":"), default=str))
    (config.SITE_DATA / "insights_records.json").write_text(json.dumps(_lookup(data, res["insights"]), separators=(",", ":"), default=str))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with (OUT_DIR / "rejected.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=REJECT_COLS)
        w.writeheader()
        w.writerows(sorted(res["rejected"], key=lambda r: r["id"]))
    return {**{k: v for k, v in res["counts"].items() if not isinstance(v, dict)}, "stopped_by": res["counts"]["rejected_by_first_failed_gate"],
            "bytes": (config.SITE_DATA / "insights.json").stat().st_size}


# ---- the shuffle test ---------------------------------------------------------------------------------
def shuffled(data: Data, mode: str, seed: int) -> Data:
    """A copy of the data with one kind of label made meaningless.

    period  every Form D offering and fund filing in the 48 months the windows cover gets a random date in
            that span, keeping its own filing lag and amendment history. No period then differs from another
            except by chance.
    group   sector is dealt out again at random among startups, and metro among startups and funds together, so
            no group differs from the rest, and funds sit no differently from startups, except by chance. A cohort
            place gets another place's program, and an investor another investor's headquarters and type.
    """
    g = np.random.default_rng([st.SEED, seed, len(mode)])
    if mode == "period":
        start = months_before(data.cutoff, 2 * max(WINDOWS))
        span = (data.cutoff - start).days

        def move(d, lag=0):
            return start + timedelta(days=1 + int(g.integers(0, max(1, span - max(lag, 0)))))
        offerings = []
        for o in data.offerings:
            if start < o["date"] <= data.cutoff:
                delta = move(o["date"], (o["filed"] - o["date"]).days) - o["date"]
                o = {**o, "date": o["date"] + delta, "filed": o["filed"] + delta, "history": [(f + delta, a) for f, a in o["history"]]}
            offerings.append(o)
        funds = sorted(({**f, "date": move(f["date"])} if start < f["date"] <= data.cutoff else f for f in data.funds), key=lambda f: (f["date"], f["cik"]))
        return replace(data, offerings=offerings, funds=funds)
    if mode == "group":
        ids = sorted(data.companies)
        metros = [data.companies[k]["metro"] for k in ids] + [f["metro"] for f in data.funds]
        metros = [metros[j] for j in g.permutation(len(metros))]
        order = g.permutation(len(ids))                    # the tag made without Form D travels with the published one
        sectors = [(data.companies[ids[j]]["sector"], data.companies[ids[j]].get("sector_blind", data.companies[ids[j]]["sector"])) for j in order]
        comps = {k: {**data.companies[k], "metro": metros[n], "sector": sectors[n][0], "sector_blind": sectors[n][1]} for n, k in enumerate(ids)}
        funds = [{**f, "metro": metros[len(ids) + n]} for n, f in enumerate(data.funds)]
        # which program a cohort place belongs to, and where an investor is based and of what type, are dealt out again too
        labels = [(p["program"], p["type"], p["name"], p.get("state")) for p in data.programs]       # a program's recorded base travels with it
        programs = [{**p, "program": labels[j][0], "type": labels[j][1], "name": labels[j][2], "state": labels[j][3]}
                    for p, j in zip(data.programs, g.permutation(len(labels)))]
        inv_ids = sorted(data.investors)
        based = [(data.investors[k]["tx"], data.investors[k]["region"], data.investors[k]["type"]) for k in inv_ids]
        investors = {k: {**data.investors[k], "tx": based[j][0], "region": based[j][1], "type": based[j][2]} for k, j in zip(inv_ids, g.permutation(len(inv_ids)))}
        return replace(data, companies=comps, funds=funds, programs=programs, investors=investors)
    raise ValueError(mode)


def shuffle_test(data: Data, runs: int = 20) -> dict:
    """Run the whole engine on shuffled data and count the comparisons that still ship. Single facts list records
    and test nothing, so a shuffle cannot speak to them; they are left out of the count."""
    real = run_engine(data, reading=all_candidates)
    kinds = {"period": lambda c: c.period, "group": lambda c: c.group}

    def shipped(res, is_kind):
        return [i["id"] for i in res["insights"] if i["kind"] == "comparison" and is_kind(res["candidates"][i["id"]])]
    out = {"runs": runs, "modes": {}}
    for mode, is_kind in kinds.items():
        per_run, ids = [], Counter()
        for seed in range(runs):
            got = shipped(run_engine(shuffled(data, mode, seed), draws_final=10000), is_kind)
            per_run.append(len(got))
            ids.update(got)
        tried = sum(1 for c in real["candidates"].values() if c.kind != "fact" and is_kind(c))
        out["modes"][mode] = {"comparisons_tried_per_run": tried, "shipped_on_real_data": len(shipped(real, is_kind)), "shipped_per_shuffled_run": per_run,
                              "total_shipped_in_shuffled_runs": sum(per_run), "runs_with_any": sum(1 for n in per_run if n),
                              "which": dict(ids.most_common())}
    return out


SHUFFLE_NOTES = [
    "## How to read the number", "",
    "Gate 3 holds the share of false findings among comparisons that pass it to about 5%, so a shuffled run with one finding now and then is expected; "
    "many, or the same one again and again, would mean a fault. Twenty runs give a rough rate, not a precise one.", "",
    "## What the first run of this test found (December 28, 2026)", "",
    "The first design shipped 26 period findings in 20 shuffled runs (13 runs had at least one) and 7 group findings (6 runs). Both were faults in the test, "
    "and both were worth finding:", "",
    "- A startup's first raise and a fund manager's first filing were worked out again from the shuffled dates. The earliest of several random dates always "
    "lands early, so every shuffle showed first-time raisers and new managers falling. 'First' is now marked once, from the real dates, and travels with the record. "
    "The real data never had this fault, since real firsts are in their real order, but the shuffle could not have vouched for those two measures until it was fixed.",
    "- Metros were dealt out again among startups and among funds separately, which leaves the difference between where funds sit and where startups sit untouched, "
    "so the one comparison of funds against startups kept shipping. Metros are now dealt across startups and funds together.", "",
    "Neither fix changed a gate or a threshold, and the findings on the real data were the same before and after.", "",
    "## Run again after the independent check (method version 1.1)", "",
    "An independent check changed how fund managers are told apart (by the officers and directors their filings share, not by the first word of a fund's name) "
    "and what several single facts count. The mark for a manager's first filing is still made once, from the real dates, on the new key. "
    "The table above is from the engine as it stands after those changes.", "",
    "## Run again for the second set of questions (method version 2.0)", "",
    "Eight families were added and 88 more comparisons are tried in each run, all between groups. The group shuffle now also deals out which program a cohort place "
    "belongs to and where each investor is based and of what type, so that the new comparisons between programs and between Texas-based and other investors are "
    "made meaningless too. One thing it does not shuffle: a comparison of one named investor against its peers keeps that investor's own rounds. Those comparisons "
    "rest on news and are stopped by gate 4 whatever they show, so none can ship on real or shuffled data. A duplicated program place (one startup dealt the same "
    "program twice) can occur in shuffled data and not in real data; it counts the startup once.", "",
    "The first run with these families shipped 1 group finding in 20 shuffled runs (3,300 comparisons): the median gap between Form D raises in one sector. "
    "One in 20 runs is within what gate 3 allows, but the cause was a fault worth fixing. The comparison counted every gap as a separate record, and a startup with "
    "several raises has several gaps that are alike, so a sector that happened to be dealt one such startup looked different. On the real data the same fault had put "
    "29 gaps from 4 startups on one side of a comparison that the widened interval then stopped. The comparison now counts each startup once, at the median of its "
    "own gaps. That is stricter, no gate changed, and no gap comparison shipped on the real data before or after. The table above is from the run after the fix.", "",
    "## Run again after the independent recount (December 29, 2026)", "",
    "An independent recount (ops/truth/recount.md) changed wording and several definitions (DECISIONS.md 138 to 146): only programs recorded as based in Texas, "
    "a round of mixed or unstated kind counted as unknown in the awards comparisons, a round dated as exactly as the source that gives its date, and others. "
    "No gate or threshold was loosened. A new check, the reading test, withholds a finding whose headline moves by more than a quarter when a tenth of the rounds "
    "that name an investor are hidden. It is applied to the real data only: it can withhold a finding and never add one, so leaving it out of the shuffled runs "
    "can only overstate what they ship. The column for the real data counts findings after the reading test. The table above is from the engine as it stands after these changes.", ""]


def write_shuffle(con, runs: int = 20) -> dict:
    data = load(con)
    res = shuffle_test(data, runs)
    lines = ["# Shuffle test", "",
             f"Run on the build of {data.as_of.isoformat()} (Form D through {data.cutoff.isoformat()}), method version {METHOD_VERSION}, {runs} shuffled runs of each kind.",
             "To repeat: `PYTHONPATH=pipeline python3 -m wildcatter insights-shuffle`.", "",
             "The engine is run from start to finish on data in which one kind of label has been made meaningless, and the comparisons that still ship are counted.",
             "A sound engine ships almost none. Single facts list records and test nothing, so they are not part of this count.", "",
             "| Labels shuffled | Comparisons tried per run | Shipped on the real data | Shipped across all shuffled runs | Shuffled runs with any |", "|---|---|---|---|---|"]
    names = {"period": "Period (each filing gets a random date in the 48 months the windows cover)",
             "group": "Group (sector dealt out again among startups; metro among startups and funds together; program among cohort places; headquarters and type among investors)"}
    for mode, r in res["modes"].items():
        lines.append(f"| {names[mode]} | {r['comparisons_tried_per_run']} | {r['shipped_on_real_data']} | {r['total_shipped_in_shuffled_runs']} | {r['runs_with_any']} of {runs} |")
    lines += [""]
    for mode, r in res["modes"].items():
        lines.append(f"- {mode}: shipped per shuffled run: {r['shipped_per_shuffled_run']}" + (f"; which: {r['which']}" if r["which"] else ""))
    lines += ["", "What each shuffle can and cannot show: the period shuffle tests comparisons between periods and leaves comparisons between groups as they are; "
              "the group shuffle does the reverse. A change that is true statewide would still appear inside a randomly drawn group, so only the matching kind is counted for each shuffle.", ""]
    lines += SHUFFLE_NOTES
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "shuffle.md").write_text("\n".join(lines))
    return res
