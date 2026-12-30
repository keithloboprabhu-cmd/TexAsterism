"""Round reconciliation (SPEC §1.4–1.5): one financing = one round, however many sources report it.

Inputs are a company's raw money events:
  * type 'formd'  — an SEC Form D notice (amount sold so far, no investors named)
  * type 'round'  — an announced financing from news or a press release (may name investors)
Rules
  1. Form D amendments of the same offering (same SEC file number) collapse to one filing-level event
     before this step (done in the Form D source). The event keeps the date of first sale, and the date
     and running total of every filing in `detail.history`. Two notices of one company with the same date
     of first sale, the same total sold, the same total offered and the same number of investors are one
     notice filed twice (often under a second file number or by a parent and its subsidiary) and count once.
  2. Two announcements are the same round when they are within 45 days and their amounts agree
     within 10% (or one is undisclosed) and their stated stages do not contradict. Stage wording is
     compared without punctuation ("series-b-1" is "series-b1"), and two reports within 14 days of the
     very same amount are one round whatever each calls the stage.
  3. A Form D offering runs from its first sale to its latest filing. An announcement is the same money when
       a. it is dated inside that selling period, or up to 45 days before the first sale or after the latest
          filing unless it is for more than 1.25x what the filing offered. News usually reports an early
          state of the offering and later amendments raise the total, so the amounts need not agree, and
          every announcement that falls in one offering's period is one round with it; or
       b. it is within 120 days of the first sale and the Form D amount is not more than 1.25x the
          announced amount (or either amount is missing); or
       c. it is within 120 days after the latest filing and the two amounts are within 1.25x of each other; or
       d. it comes within a year after the first sale and announces, to within 2%, the total the filing said
          was being offered: the filing was an early close of the round the news reports complete.
     A filing that ticks no security type (not equity, option or debt) is never counted as equity. When
     an announcement for an amount within 1.25x falls in its selling period, or within 45 days either side,
     it is the same raise: the filing is listed as a source of that round and adds nothing to it.
     An announcement inside two offerings' periods goes to the one it sits inside, then the nearer first
     sale, then the nearer amount. Under (b), (c) and (d) a filing joins the closest round; under (c) and (d)
     only a round that has no filing yet.
  4. The announced amount of a round is the median of the reports of one announcement, and the largest
     of them when several announcements were joined (successive closes report running totals).
     The displayed amount is the announced one, unless a Form D in the round reports more than 1.25x
     that, in which case it is the Form D total sold: the news covered part of the offering.
     With no announced amount it is the Form D total sold. Every source value is kept in `sources`.
     An announcement of equity and debt together ('mixed') is not counted as equity. When a Form D in the
     same round reports equity sold, that total is the round's equity amount.
  5. Decisions a rule cannot make are read from data/curated/round_decisions.csv (see `load_decisions`):
     'same' joins two records, 'part_of' joins them and ignores the first one's amount (it is inside the
     second's), 'different' keeps them apart. A filing that ticks no security type can be joined this way too:
     it becomes a source of the round and its amount is not used.
  6. A round is equity only on evidence: a source that says equity or venture (the curated row's
     amount_kind is 'equity'), a stated priced stage (pre-seed, seed, Series A and so on), or an equity
     Form D matched to it. Otherwise it is 'undisclosed': it keeps its amount and is counted apart from
     equity in every total. The kind is never inferred from the size of the amount or an investor's name.
  7. Money paid to existing holders for their shares (a secondary sale, a tender, a buyout of existing
     holders) is not raised by the company. Where the source states the split, the curated row holds the
     primary amount and its notes carry `secondary_usd=<dollars>`; the round's basis is 'announced_primary'
     and the secondary part is never in its amount. Where the source says only that the amount includes a
     secondary part (`secondary_usd=unknown`), the round keeps the amount, is flagged with the basis
     'announced_includes_secondary' and is not counted as equity, because how much the company raised is
     not known. An equity Form D reports sales by the company itself: when one is matched to such a round,
     its total sold is the round's amount and counts as equity.
  8. An announcement with no date (a year list, a quarterly report) is the same round as a dated round of the
     same company when its amount is within 1% of an amount some source gave for that round (an announced
     amount, or the total sold in any filing of its Form D), and, when the undated row's notes name a year,
     that year is within one year of the round's dates. It joins as one more source and adds nothing.
Only equity-like events are reconciled; debt, grants and fund raises never merge with equity.
"""
from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from datetime import date
from statistics import median

from . import config
from .names import normalize_name

ANNOUNCE_WINDOW_DAYS = 45
FORMD_WINDOW_DAYS = 120
FORMD_MAX_RATIO = 1.25
TARGET_WINDOW_DAYS = 365       # rule 3d: how long after the first sale news of the completed round may come
TARGET_TOLERANCE = 0.02
SAME_AMOUNT_DAYS = 14          # two reports this close, of the same amount, are one round even if they name the stage differently
EQUITY_LIKE = {"equity", "undisclosed", "mixed", None}
DECISIONS = config.CURATED / "round_decisions.csv"
VERDICTS = {"same", "part_of", "different"}
EPOCH = date(1900, 1, 1)


def _compatible(a: float | None, b: float | None, tol: float) -> bool:
    if not a or not b:
        return True
    return abs(a - b) <= tol * max(a, b)


def _stage_key(s: str | None) -> str:
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def _stage_ok(a: str | None, b: str | None) -> bool:
    return not a or not b or _stage_key(a) == _stage_key(b)


def priced_stage(stage: str | None) -> bool:
    """True when the stage a source states is a priced equity stage: pre-seed, seed, Series A and so on."""
    t = (stage or "").lower().replace("_", "-")
    return bool(re.search(r"\bseed\b|\bseries[- ]?[a-k]\b|\bseries[- ]?[a-k][- ]?\d\b|pre-series", t)) and "debt" not in t


UNDATED_TOLERANCE = 0.01      # rule 8: an undated report and a dated round agree on the amount to within 1%
YEAR = re.compile(r"\b(20[0-4]\d)\b")
SECONDARY = re.compile(r"\bsecondary_usd=(\d+|unknown)\b")


def secondary_of(e) -> int | str | None:
    """The part of an announced deal that bought existing holders' shares, as the row's notes record it:
    `secondary_usd=225000000` (stated, already left out of the row's amount) or `secondary_usd=unknown`
    (the source says some of the amount went to existing holders and not how much). None when no note says so."""
    d = e.get("detail")
    d = json.loads(d) if isinstance(d, str) and d else (d or {})
    m = SECONDARY.search(d.get("notes") or "")
    return None if not m else ("unknown" if m.group(1) == "unknown" else int(m.group(1)))


def date_precision(note: str) -> str:
    """How exact a collected round's date is, from the collector's note. The loader stores every date as a full day."""
    t = (note or "").lower()
    if re.search(r"year only|year approximate|month (?:and year )?not stated|day and month not stated", t):
        return "year"
    return "month" if re.search(r"month only|month precision|day not (?:stated|given|on the page)", t) else "day"


def round_precision(when, said: list) -> str:
    """How exact a round's date is: as exact as the most exact source that carries that date. A note on a source with no
    date, or with another date, says nothing about this one (DECISIONS.md 144)."""
    return min((date_precision(n) for d, n in said if d == when), key=["day", "month", "year"].index, default="day")


def _notes(e: dict) -> str:
    d = e.get("detail")
    d = json.loads(d) if isinstance(d, str) and d else (d or {})
    return d.get("notes") or ""


def round_date(reports: list[dict], filings: list[dict]) -> date | None:
    """The date of a round: the earliest its reports give, where a less exact date never beats a more exact one.
    A year alone gives way to any other date, the first sale on a filing included; "May 2021" gives way to a day in May 2021."""
    dated = [(e["event_date"], date_precision(_notes(e))) for e in reports if e["event_date"]]
    sale = min((f["event_date"] for f in filings if f["event_date"]), default=None)
    closer = [x for x in dated if x[1] != "year"]
    if not closer:
        return sale or min((d for d, _ in dated), default=None)
    first, how = min(closer)
    if how == "month":
        first = min((d for d, p in closer if p == "day" and (d.year, d.month) == (first.year, first.month)), default=first)
    return first


def event_ref(e: dict) -> str:
    """How round_decisions.csv names an event: a Form D by its first accession number, an announcement by its
    date and amount as they stand in data/curated/rounds (`news:2025-05-01:50000000`, `news:nd:6000000` when undated,
    `news:2023-06-14:` when the amount is not public)."""
    if e["type"] == "formd":
        return e["event_id"]
    return f"news:{e['event_date'].isoformat() if e['event_date'] else 'nd'}:{int(round(e['amount'])) if e['amount'] else ''}"


def load_decisions(path=None) -> dict[str, list[dict]]:
    """{normalized company name: [{a, b, verdict, reason, ...}]} from the curated decisions file."""
    path = path or DECISIONS
    out: dict[str, list[dict]] = defaultdict(list)
    if not path.exists():
        return out
    with path.open(newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            r = {k: (v or "").strip() for k, v in r.items()}
            if r["verdict"] not in VERDICTS:
                raise ValueError(f"round_decisions.csv: unknown verdict {r['verdict']!r} for {r['company']}")
            out[normalize_name(r["company"])].append(r)
    return out


def _span(f: dict) -> tuple[date | None, date | None]:
    """First sale and latest filing of a Form D offering."""
    d0 = f["event_date"]
    days = [d0] if d0 else []
    det = f.get("detail") or {}
    for h in det.get("history") or []:
        try:
            days.append(date.fromisoformat(str(h[0])))
        except ValueError:
            pass
    if det.get("filed"):
        try:
            days.append(date.fromisoformat(str(det["filed"])))
        except ValueError:
            pass
    return d0, (max(days) if days else None)


def reconcile(company_id: str, events: list[dict], decisions: list[dict] | None = None, unused: list | None = None) -> list[dict]:
    """`decisions` are this company's rows of round_decisions.csv. Rows naming a record the company does not have
    are appended to `unused` so the build can refuse a stale file."""
    key = lambda e: (e["event_date"] or EPOCH, e["event_id"])  # noqa: E731
    ann = sorted([e for e in events if e["type"] == "round" and e["amount_kind"] in EQUITY_LIKE], key=key)
    fd = sorted([e for e in events if e["type"] == "formd" and e["amount_kind"] == "equity"], key=key)
    other = [e for e in events if e["type"] in ("round", "formd") and e not in ann and e not in fd]

    # ---- curated decisions: resolve each reference to this company's records -------------------------
    by_ref = defaultdict(list)
    loose = [e for e in other if e["type"] == "formd" and e["amount_kind"] == "undisclosed"]      # filings that tick no security type
    loose_ids, attach = {e["event_id"] for e in loose}, {}
    for e in ann + fd + loose:
        by_ref[event_ref(e)].append(e["event_id"])
    apart, forced, included = set(), [], set()
    for d in decisions or []:
        ea, eb = by_ref.get(d["a"]), by_ref.get(d["b"])
        if not ea or not eb:
            if unused is not None:
                unused.append({**d, "missing": d["a"] if not ea else d["b"]})
            continue
        for x in ea:
            for y in eb:
                if d["verdict"] == "different":
                    apart.add(frozenset((x, y)))
                elif x in loose_ids or y in loose_ids:
                    attach.update({x: y} if x in loose_ids else {y: x})      # a source of the other's round; its amount is never added
                else:
                    forced.append((x, y))
        if d["verdict"] == "part_of":
            included.update(ea)

    # A group is one round in the making: `parts` are announcements (each a list of reports of it), `fd` its filings.
    def members(g):
        return [x for p in g["parts"] for x in p] + g["fd"]

    def kept_apart(e, g) -> bool:
        return any(frozenset((e["event_id"], x["event_id"])) in apart for x in members(g))

    def part_amount(p):
        amts = [x["amount"] for x in p if x["amount"] and x["event_id"] not in included]
        return median(amts) if amts else None

    def refresh(g):
        amts = [a for a in map(part_amount, g["parts"]) if a]
        g["amount"] = max(amts) if amts else None
        reports = sorted((x for p in g["parts"] for x in p), key=key)
        g["stage"] = next((x["subtype"] for x in reports if x["subtype"]), None)
        g["date"] = round_date(reports, g["fd"])

    # ---- reports of the same announcement --------------------------------------------------------------
    groups: list[dict] = []
    for e in ann:
        home = None
        for g in groups:
            d0 = g["date"]
            if not (e["event_date"] and d0) or kept_apart(e, g):
                continue
            gap = abs((e["event_date"] - d0).days)
            same_amount = e["amount"] and g["amount"] and _compatible(e["amount"], g["amount"], 0.01) and gap <= SAME_AMOUNT_DAYS
            if gap <= ANNOUNCE_WINDOW_DAYS and _compatible(e["amount"], g["amount"], 0.10) and (_stage_ok(e["subtype"], g["stage"]) or same_amount):
                home = g
                break
        if home is None:
            home = {"parts": [[]], "fd": []}
            groups.append(home)
        home["parts"][0].append(e)
        refresh(home)

    def group_of(eid):
        return next((g for g in groups if any(x["event_id"] == eid for x in members(g))), None)

    def join(x, y):
        gx, gy = (x if isinstance(x, dict) else group_of(x)), (y if isinstance(y, dict) else group_of(y))
        if gx is not None and gy is not None and gx is not gy:
            gx["parts"] += gy["parts"]
            gx["fd"] += gy["fd"]
            groups[:] = [g for g in groups if g is not gy]
            refresh(gx)

    for x, y in forced:                      # announcements a person found to be one round
        join(x, y)

    # ---- Form D filings ----------------------------------------------------------------------------------
    fd_ids = {f["event_id"] for f in fd}
    twin_of, forced_fd = {}, defaultdict(list)
    sig = defaultdict(list)                              # rule 1: one notice filed twice
    for f in fd:
        d = f.get("detail") or {}
        if f["amount"] and f["event_date"]:
            sig[(f["event_date"], d.get("first_sale"), f["amount"], d.get("total_offering"), d.get("n_investors"))].append(f["event_id"])
    refiled = [(ids[0], y) for ids in sig.values() for y in ids[1:] if frozenset((ids[0], y)) not in apart]
    for x, y in forced + refiled:
        if x in fd_ids and y in fd_ids:                  # two filings a person found to be one offering: the later follows the earlier
            a, b = sorted((twin_of.get(x, x), twin_of.get(y, y)))
            if a != b:
                twin_of.update({k: a for k, v in list(twin_of.items()) if v == b})
                twin_of[b] = a
        elif x in fd_ids or y in fd_ids:                 # a filing a person matched to an announcement
            f_id, o_id = (x, y) if x in fd_ids else (y, x)
            forced_fd[f_id].append(o_id)
    twins = defaultdict(list)
    for f in fd:
        if f["event_id"] in twin_of:
            twins[twin_of[f["event_id"]]].append(f)
    lead = [f for f in fd if f["event_id"] not in twin_of]

    def offering(f):
        """Amount sold, amount offered, first sale and latest filing of a filing together with its twins."""
        fs = [f] + twins[f["event_id"]]
        spans = [_span(x) for x in fs]
        firsts, lasts = [a for a, _ in spans if a], [b for _, b in spans if b]
        sold = [x["amount"] for x in fs if x["amount"]]
        offered = [(x.get("detail") or {}).get("total_offering") or 0 for x in fs]
        return (max(sold) if sold else None), max(sold + offered, default=0), max(offered, default=0), (min(firsts) if firsts else None), (max(lasts) if lasts else None)

    links = []                                           # (filing, announcement group) pairs that a rule accepts
    for i, f in enumerate(lead):
        fa, ceiling, target, first, last = offering(f)
        if not first or f["event_id"] in forced_fd or any(t["event_id"] in forced_fd for t in twins[f["event_id"]]):
            continue
        for j, g in enumerate(groups):
            if not g["date"] or kept_apart(f, g) or any(kept_apart(t, g) for t in twins[f["event_id"]]):
                continue
            ga = g["amount"]
            from_first = abs((first - g["date"]).days)
            outside = 0 if first <= g["date"] <= last else min(abs((g["date"] - first).days), abs((g["date"] - last).days))
            close = not fa or not ga or max(fa, ga) <= FORMD_MAX_RATIO * min(fa, ga)
            in_period = outside == 0 or (outside <= ANNOUNCE_WINDOW_DAYS and (not ga or not ceiling or ga <= FORMD_MAX_RATIO * ceiling))   # rule 3a
            old = from_first <= FORMD_WINDOW_DAYS and (not fa or not ga or fa <= FORMD_MAX_RATIO * ga)                                  # rule 3b
            after = 0 <= (g["date"] - last).days <= FORMD_WINDOW_DAYS and close                                                          # rule 3c
            whole = bool(ga and target and abs(ga - target) <= TARGET_TOLERANCE * target and 0 <= (g["date"] - first).days <= TARGET_WINDOW_DAYS)   # rule 3d
            if in_period or old or after or whole:
                far = abs(fa - ga) / max(fa, ga) if fa and ga else 1.0
                links.append({"i": i, "j": j, "rank": (outside, from_first, far), "in_period": in_period, "old": old})
    holder = {}                                          # filing -> the group that holds it
    chosen = {}                                          # 3a: each announcement goes to one offering; announcements sharing it become one round
    for k in sorted((k for k in links if k["in_period"]), key=lambda k: k["rank"]):
        chosen.setdefault(k["j"], k["i"])
    start = list(groups)
    for j, i in sorted(chosen.items()):
        if i in holder:
            join(holder[i], start[j])
        else:
            start[j]["fd"] += [lead[i]] + twins[lead[i]["event_id"]]
            holder[i] = start[j]
    merged_into = {j: holder[i] for j, i in chosen.items()}
    for k in sorted((k for k in links if k["i"] not in holder), key=lambda k: k["rank"]):      # 3b, 3c and 3d
        g = merged_into.get(k["j"], start[k["j"]])
        if k["i"] in holder or (g["fd"] and not k["old"]):
            continue
        g["fd"] += [lead[k["i"]]] + twins[lead[k["i"]]["event_id"]]
        holder[k["i"]] = g
    for i, f in enumerate(lead):
        if i not in holder:
            groups.append({"date": None, "amount": None, "stage": None, "parts": [], "fd": [f] + twins[f["event_id"]]})
    for f_id, others in forced_fd.items():
        for o in others:
            join(o, f_id)
    for g in groups:
        if g["parts"]:
            refresh(g)
        else:
            days = [x["event_date"] for x in g["fd"] if x["event_date"]]
            g["date"] = min(days) if days else None

    # ---- rule 8: an announcement with no date is the dated round of the same amount ---------------------
    def reported(g):
        """Every amount a source gave for this round, and the years it spans."""
        amts = [x["amount"] for x in members(g) if x["amount"]]
        days = [x["event_date"] for x in members(g) if x["event_date"]]
        for f in g["fd"]:
            d = f.get("detail") or {}
            amts += [h[1] for h in d.get("history") or [] if h[1]]
            a, b = _span(f)
            days += [x for x in (a, b) if x]
        return amts, ({x.year for x in days} if days else set())

    for u in [g for g in groups if g["parts"] and not g["fd"] and g["date"] is None and g["amount"]]:
        years = {int(y) for x in members(u) for y in YEAR.findall(_notes(x))}
        best = None
        for g in groups:
            if g is u or g["date"] is None or any(kept_apart(x, g) for x in members(u)):
                continue
            amts, span = reported(g)
            off = min((abs(a - u["amount"]) / max(a, u["amount"]) for a in amts), default=1.0)
            gap = min((0 if min(span) <= y <= max(span) else min(abs(y - min(span)), abs(y - max(span))) for y in years), default=0)
            if off <= UNDATED_TOLERANCE and gap <= 1 and (best is None or (off, gap) < best[0]):
                best = ((off, gap), g)
        if best:
            when = best[1]["date"]
            join(best[1], u)
            best[1]["date"] = when         # the dated round keeps its date

    # ---- filings that tick no security type (rule 3, last paragraph) -----------------------------------
    for f in sorted(loose, key=key):
        home = group_of(attach[f["event_id"]]) if f["event_id"] in attach else None
        if home is not None:                   # a person found it to be this raise (rule 5)
            home.setdefault("also", []).append(f)
            other = [e for e in other if e is not f]
            continue
        if not (f["amount"] and f["event_date"]):
            continue
        first, last = _span(f)
        best = None
        for g in groups:
            if not g["parts"] or not g["date"] or not g["amount"] or kept_apart(f, g):
                continue
            outside = 0 if first <= g["date"] <= last else min(abs((g["date"] - first).days), abs((g["date"] - last).days))
            if outside <= ANNOUNCE_WINDOW_DAYS and max(f["amount"], g["amount"]) <= FORMD_MAX_RATIO * min(f["amount"], g["amount"]):
                if best is None or outside < best[0]:
                    best = (outside, g)
        if best:
            best[1].setdefault("also", []).append(f)
            other = [e for e in other if e is not f]

    out = []
    for n, g in enumerate(sorted(groups, key=lambda g: (g["date"] or EPOCH, min(x["event_id"] for x in members(g))))):
        reports = sorted((x for p in g["parts"] for x in p), key=key)
        evs = reports + sorted(g["fd"] + g.get("also", []), key=key)
        fa = [x["amount"] for x in g["fd"] if x["amount"] and x["event_id"] not in included]
        filed = max(fa) if fa else None
        amount, basis = g["amount"], "announced"
        if not reports or (filed and (not amount or filed > FORMD_MAX_RATIO * amount)):
            amount, basis = filed, "form_d_total_sold"
        kinds = {x["amount_kind"] for x in reports} - {None}
        # rule 6: equity only on evidence. Never because there is an amount, never from its size or the investor's name.
        says_equity = "equity" in kinds or bool(g["fd"]) or any(priced_stage(x["subtype"]) for x in reports)
        kind = "equity" if says_equity else "undisclosed"
        if "mixed" in kinds and basis == "announced":
            sold = [x["amount"] for x in g["fd"] if x["amount"] and x["amount_kind"] == "equity" and x["event_id"] not in included]
            if sold:                       # rule 4: the filing says how much of an equity-and-debt announcement was equity
                amount, basis = max(sold), "form_d_total_sold"
            else:
                kind = "mixed"
        # rule 7: money paid to existing holders for their shares is not raised by the company.
        second = [v for v in (secondary_of(x) for x in reports) if v is not None]
        if second and basis == "announced":
            if "unknown" in second:        # some of the amount is a secondary sale and no source says how much
                sold = [x["amount"] for x in g["fd"] if x["amount"] and x["amount_kind"] == "equity" and x["event_id"] not in included]
                if sold:                   # the filing reports what the company itself sold
                    amount, basis, kind = max(sold), "form_d_total_sold", "equity"
                else:
                    kind, basis = ("undisclosed" if kind == "equity" else kind), "announced_includes_secondary"
            else:                          # the stated secondary part is already out of the amount
                basis = "announced_primary"
        out.append({
            "round_id": f"{company_id}:r{n + 1}:{(g['date'] or EPOCH).isoformat()}", "company_id": company_id,
            "date": g["date"], "amount": amount, "amount_kind": kind, "stage": g["stage"], "amount_basis": basis,
            "n_sources": len(evs),
            "sources": [{"type": x["type"], "source": x["source"], "source_url": x["source_url"], "date": x["event_date"],
                         "amount": x["amount"], "stage": x["subtype"], "retrieved_at": x["retrieved_at"],
                         **({"secondary": secondary_of(x)} if secondary_of(x) is not None else {})} for x in evs],
            "event_ids": [x["event_id"] for x in evs], "has_formd": bool(g["fd"] or g.get("also")), "has_announcement": bool(reports),
            "confidence": max(x["confidence"] or 0 for x in evs),
        })
    for n, e in enumerate(sorted(other, key=key)):
        out.append({
            "round_id": f"{company_id}:x{n + 1}:{(e['event_date'] or EPOCH).isoformat()}", "company_id": company_id,
            "date": e["event_date"], "amount": e["amount"], "amount_kind": e["amount_kind"], "stage": e["subtype"],
            "amount_basis": "announced" if e["type"] == "round" else "form_d_total_sold", "n_sources": 1,
            "sources": [{"type": e["type"], "source": e["source"], "source_url": e["source_url"], "date": e["event_date"],
                         "amount": e["amount"], "stage": e["subtype"], "retrieved_at": e["retrieved_at"]}],
            "event_ids": [e["event_id"]], "has_formd": e["type"] == "formd", "has_announcement": e["type"] == "round",
            "confidence": e["confidence"] or 0,
        })
    return out
