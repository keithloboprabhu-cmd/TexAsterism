"""Momentum score and its point-in-time backtest.

The score is a weighted mean of five 0-1 signals, each computed only from facts dated on or before the
as-of date. The browser recomputes the same formula, so readers can move the weights.

  recency   how recently the company last raised equity (halves every 12 months)
  size      equity raised in the past 24 months, log scale from $100k (0) to $100M (1)
  step_up   past-24-month equity compared with the 24 months before that
  grants    federal and state awards in the past 24 months (5 or more = 1)
  backers   distinct named investors with a dated round (8 or more = 1)

The test: did companies that scored high at a past date go on to raise equity again within 24 months?
A Form D's amount is taken from the filings that existed at that date, not from later amendments.
"""
from __future__ import annotations

import json
import math
import random
from collections import defaultdict
from datetime import date

from . import config
from .build import _js, _records

WEIGHTS = {"recency": 30, "size": 25, "step_up": 15, "grants": 15, "backers": 15}
AS_OF = [date(2020, 12, 31), date(2021, 12, 31), date(2022, 12, 31), date(2023, 12, 31)]
HORIZON_DAYS = 730
TOP_N = 100
MIN_RAISE = 250_000


def signals(raises: list[tuple[date, float]], grants: list[date], backers: int, t: date) -> dict[str, float]:
    past = [(d, a) for d, a in raises if d <= t]
    last = max((d for d, _ in past), default=None)
    recent = sum(a for d, a in past if (t - d).days <= 730)
    before = sum(a for d, a in past if 730 < (t - d).days <= 1460)
    return {
        "recency": 0.5 ** ((t - last).days / 365) if last else 0.0,
        "size": min(1.0, max(0.0, (math.log10(recent) - 5) / 3)) if recent > 0 else 0.0,
        "step_up": 0.0 if not recent else (0.5 if not before else min(1.0, max(0.0, 0.5 + math.log10(recent / before) / 2))),
        "grants": min(1.0, sum(1 for d in grants if 0 <= (t - d).days <= 730) / 5),
        "backers": min(1.0, backers / 8),
    }


def score(sig: dict[str, float], weights: dict[str, float] = WEIGHTS) -> float:
    return 100 * sum(sig[k] * w for k, w in weights.items()) / sum(weights.values())


def auc(pairs: list[tuple[float, int]]) -> float:
    """Chance that a random company that raised outranks a random one that did not (ties count half)."""
    pairs = sorted(pairs)
    ranks, i = {}, 0
    while i < len(pairs):
        j = i
        while j < len(pairs) and pairs[j][0] == pairs[i][0]:
            j += 1
        for k in range(i, j):
            ranks[k] = (i + j + 1) / 2
        i = j
    pos = sum(y for _, y in pairs)
    neg = len(pairs) - pos
    return (sum(ranks[k] for k, (_, y) in enumerate(pairs) if y) - pos * (pos + 1) / 2) / (pos * neg) if pos and neg else float("nan")


def backtest(con) -> dict:
    comps = {r["company_id"] for r in _records(con, "SELECT company_id FROM analytics.company WHERE tracked AND label IN ('VERIFIED', 'LIKELY')")}
    hist = {}
    for e in _records(con, "SELECT event_id, detail FROM clean.event WHERE type = 'formd'"):
        hist[e["event_id"]] = [(date.fromisoformat(d), a) for d, a in _js(e["detail"]).get("history", []) if a]
    raises = defaultdict(list)          # company -> [(date, final amount, [(filed, sold so far)])]
    for r in _records(con, "SELECT company_id, date, amount, amount_kind, event_ids, has_announcement FROM analytics.round WHERE amount_kind = 'equity' AND date IS NOT NULL"):
        if r["company_id"] in comps:
            h = [] if r["has_announcement"] else sorted(x for eid in json.loads(r["event_ids"]) for x in hist.get(eid, []))
            raises[r["company_id"]].append((r["date"], r["amount"] or 0, h))
    grants = defaultdict(list)
    for g in _records(con, "SELECT company_id, date FROM analytics.grant WHERE date IS NOT NULL"):
        grants[g["company_id"]].append(g["date"])
    backers = defaultdict(set)
    for p in _records(con, "SELECT company_id, investor_id, date FROM analytics.participation WHERE relation LIKE 'round%' AND date IS NOT NULL"):
        backers[p["company_id"]].add((p["investor_id"], p["date"]))
    out = []
    for t in AS_OF:
        rows = []
        for c in comps:
            known = []
            for d, final, h in raises[c]:
                if d > t:
                    continue
                if h:
                    seen = [a for f, a in h if f <= t]
                    if not seen:
                        continue        # the sale had happened but nobody could have read about it yet
                    known.append((d, seen[-1]))
                else:
                    known.append((d, final))
            gs = [d for d in grants[c] if d <= t]
            if not known and not gs:
                continue
            nb = len({i for i, d in backers[c] if d <= t})
            y = int(any(0 < (d - t).days <= HORIZON_DAYS and a >= MIN_RAISE for d, a, _ in raises[c]))
            sig = signals(known, gs, nb, t)
            last = max((d for d, _ in known), default=date(1990, 1, 1))
            rows.append({"y": y, "score": score(sig), "recent": last.toordinal(), "size": sum(a for d, a in known if (t - d).days <= 730)})
        n, pos = len(rows), sum(r["y"] for r in rows)
        res = {"as_of": t.isoformat(), "companies": n, "raised_again": pos, "base_rate": pos / n}
        for key, col in (("momentum", "score"), ("most_recent_raise", "recent"), ("largest_recent_raise", "size")):
            random.seed(7)
            ranked = sorted(rows, key=lambda r: (-r[col], random.random()))
            res[key] = {"precision_at_100": sum(r["y"] for r in ranked[:TOP_N]) / min(TOP_N, n), "auc": auc([(r[col], r["y"]) for r in rows])}
        out.append(res)
    return {"weights": WEIGHTS, "horizon_months": 24, "top_n": TOP_N, "min_raise": MIN_RAISE, "tests": out}


def run(con) -> dict:
    res = backtest(con)
    config.SITE_DATA.mkdir(parents=True, exist_ok=True)
    (config.SITE_DATA / "momentum.json").write_text(json.dumps(res, separators=(",", ":")))
    return {"tests": [{k: (round(v["precision_at_100"], 2), round(v["auc"], 3)) if isinstance(v, dict) else v for k, v in t.items()} for t in res["tests"]]}
