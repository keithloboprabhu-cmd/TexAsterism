"""Round reconciliation (SPEC §1.4–1.5): one financing = one round, however many sources report it.

Inputs are a company's raw money events:
  * type 'formd'  — an SEC Form D notice (amount sold so far, no investors named)
  * type 'round'  — an announced financing from news or a press release (may name investors)
Rules
  1. Form D amendments of the same offering (same accession family / same offering id) collapse
     to one filing-level event before this step (done in the Form D source).
  2. Two announcements are the same round when their stated stages do not contradict and either they
     are within 45 days with amounts agreeing within 10% (or one undisclosed), or they repeat the same
     amount and stage within 120 days, or one is undated and repeats an amount already seen.
  3. A Form D and an announcement are the same money when they are within 120 days and the Form D
     amount is not more than 1.25x the announced amount (or either amount is missing).
  4. The displayed amount is the announced amount when there is one (median if several sources),
     else the Form D total sold. Every source value is kept in `sources`.
Only equity-like events are reconciled; debt, grants and fund raises never merge with equity.
"""
from __future__ import annotations

from datetime import date
from statistics import median

ANNOUNCE_WINDOW_DAYS = 45
FORMD_WINDOW_DAYS = 120
FORMD_MAX_RATIO = 1.25
EQUITY_LIKE = {"equity", "undisclosed", "mixed", None}


def _compatible(a: float | None, b: float | None, tol: float) -> bool:
    if not a or not b:
        return True
    return abs(a - b) <= tol * max(a, b)


def _stage_ok(a: str | None, b: str | None) -> bool:
    return not a or not b or a == b


def reconcile(company_id: str, events: list[dict]) -> list[dict]:
    ann = sorted([e for e in events if e["type"] == "round" and e["amount_kind"] in EQUITY_LIKE],
                 key=lambda e: (e["event_date"] or date(9999, 1, 1), e["event_id"]))  # undated reports are placed last
    fd = sorted([e for e in events if e["type"] == "formd" and e["amount_kind"] == "equity"],
                key=lambda e: (e["event_date"] or date(1900, 1, 1), e["event_id"]))
    other = [e for e in events if e["type"] in ("round", "formd") and e not in ann and e not in fd]
    groups: list[dict] = []
    for e in ann:
        home = None
        for g in groups:
            d0 = g["date"]
            gap = abs((e["event_date"] - d0).days) if e["event_date"] and d0 else None
            same_amount = bool(e["amount"]) and e["amount"] == g["amount"]
            close = gap is not None and gap <= ANNOUNCE_WINDOW_DAYS and _compatible(e["amount"], g["amount"], 0.10)
            repeat = same_amount and gap is not None and gap <= FORMD_WINDOW_DAYS and e["subtype"] == g["stage"] and e["subtype"]
            undated = e["event_date"] is None and same_amount      # a report with no date of an amount already seen
            if (close or repeat or undated) and _stage_ok(e["subtype"], g["stage"]):
                home = g
                break
        if home is None:
            groups.append({"date": e["event_date"], "amount": e["amount"], "stage": e["subtype"], "ann": [e], "fd": []})
        else:
            home["ann"].append(e)
            amts = [x["amount"] for x in home["ann"] if x["amount"]]
            home["amount"] = median(amts) if amts else None
            home["stage"] = home["stage"] or e["subtype"]
            home["date"] = min((x["event_date"] for x in home["ann"] if x["event_date"]), default=None)
    for f in fd:
        best, best_gap = None, None
        for g in groups:
            if not g["ann"] or not f["event_date"] or not g["date"]:
                continue
            gap = abs((f["event_date"] - g["date"]).days)
            ok_amt = (not f["amount"] or not g["amount"] or f["amount"] <= FORMD_MAX_RATIO * g["amount"])
            if gap <= FORMD_WINDOW_DAYS and ok_amt and (best_gap is None or gap < best_gap):
                best, best_gap = g, gap
        if best is not None:
            best["fd"].append(f)
        else:
            groups.append({"date": f["event_date"], "amount": f["amount"], "stage": None, "ann": [], "fd": [f]})
    out = []
    for n, g in enumerate(sorted(groups, key=lambda g: (g["date"] or date(1900, 1, 1)))):
        evs = g["ann"] + g["fd"]
        if g["ann"]:
            amts = [x["amount"] for x in g["ann"] if x["amount"]]
            amount, basis = (median(amts), "announced") if amts else (None, "announced")
            if amount is None and g["fd"]:
                fa = [x["amount"] for x in g["fd"] if x["amount"]]
                amount, basis = (max(fa), "form_d_total_sold") if fa else (None, "announced")
        else:
            fa = [x["amount"] for x in g["fd"] if x["amount"]]
            amount, basis = (max(fa) if fa else None), "form_d_total_sold"
        kinds = {x["amount_kind"] for x in g["ann"]} - {None}
        kind = "equity" if amount else ("undisclosed" if not kinds or kinds == {"undisclosed"} else sorted(kinds)[0])
        if "mixed" in kinds:
            kind = "mixed"
        out.append({
            "round_id": f"{company_id}:r{n + 1}:{(g['date'] or date(1900, 1, 1)).isoformat()}", "company_id": company_id,
            "date": g["date"], "amount": amount, "amount_kind": kind, "stage": g["stage"], "amount_basis": basis,
            "n_sources": len(evs),
            "sources": [{"type": x["type"], "source": x["source"], "source_url": x["source_url"], "date": x["event_date"],
                         "amount": x["amount"], "stage": x["subtype"], "retrieved_at": x["retrieved_at"]} for x in evs],
            "event_ids": [x["event_id"] for x in evs], "has_formd": bool(g["fd"]), "has_announcement": bool(g["ann"]),
            "confidence": max(x["confidence"] or 0 for x in evs),
        })
    for n, e in enumerate(sorted(other, key=lambda e: (e["event_date"] or date(1900, 1, 1), e["event_id"]))):
        out.append({
            "round_id": f"{company_id}:x{n + 1}:{(e['event_date'] or date(1900, 1, 1)).isoformat()}", "company_id": company_id,
            "date": e["event_date"], "amount": e["amount"], "amount_kind": e["amount_kind"], "stage": e["subtype"],
            "amount_basis": "announced" if e["type"] == "round" else "form_d_total_sold", "n_sources": 1,
            "sources": [{"type": e["type"], "source": e["source"], "source_url": e["source_url"], "date": e["event_date"],
                         "amount": e["amount"], "stage": e["subtype"], "retrieved_at": e["retrieved_at"]}],
            "event_ids": [e["event_id"]], "has_formd": e["type"] == "formd", "has_announcement": e["type"] == "round",
            "confidence": e["confidence"] or 0,
        })
    return out
