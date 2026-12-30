"""Rounds that are real records and not venture equity raised by a Texas startup.

`rounds.reconcile` decides which records are one round and whether it is equity on the evidence in the records. Two
curated files say what the records alone cannot, and `relabel` applies them. A relabelled round keeps its amount, date
and sources, is shown on the startup's page under its own label with the reason, and is in no equity total.

  data/curated/listings.csv      the day a company's shares were first listed on a stock exchange, with a source.
      A round whose first sale or first report is on or after that day (and before `delisted_on`, when there is one)
      is a sale by a listed company: kind 'listed_sale'. It is a rule about dates, never a list of rounds. A round
      that opened before the listing stays what it was, even when later filings of it came after. Debt stays debt.
      Quotation over the counter is not a listing. `date_basis` is 'exact', or 'listed_by' when the page only
      shows the company was already listed on that day; earlier rounds are then left alone. An exit in the data of
      the kind ipo, spac or direct_listing with a date counts as a listing too.
  data/curated/round_labels.csv  one record of one company, read by a person, with the page that settles it:
      'tax_equity'     money for a project, paid back in tax credits; it buys no share of the startup
      'no_new_money'   shares or tokens given for something other than money: a share exchange, a merger, a grant to staff
      'outside_texas'  raised while the company was based outside Texas
      'undisclosed'    no source shows how much of the amount was equity
      'debt'           the source says it was borrowed
      A label read by a person wins over the listing rule.
  data/curated/amount_support.csv  pages that confirm a Form D amount which looks like a slip of the pen, see `hold_back`.

`hold_back` is a rule about size. A Form D amount of $30M or more that is at least 15 times the largest of the
company's other offerings may be a lost decimal point. It counts when something else supports the size: an announcement
of the round of at least half the amount, another filing of the same offering that already showed at least half of it,
or a page in amount_support.csv. Otherwise the round is kind 'unconfirmed_amount': shown with its amount, in no total.
A company with only one offering has nothing to compare with, so the rule leaves it alone.
"""
from __future__ import annotations

import csv
from collections import defaultdict
from datetime import date, timedelta

from . import config
from .names import normalize_name

LISTINGS = config.CURATED / "listings.csv"
LABELS_FILE = config.CURATED / "round_labels.csv"
LABELS = {"no_new_money", "outside_texas", "undisclosed", "debt", "tax_equity"}
SUPPORT = config.CURATED / "amount_support.csv"
SLIP_MIN_AMOUNT = 30_000_000
SLIP_RATIO = 15            # times the company's next largest offering
SUPPORT_SHARE = 0.5        # how much of the amount another source must show
LISTING_EXITS = {"ipo", "spac", "direct_listing"}
SALE_KINDS = {"equity", "undisclosed", "mixed"}       # what the listing rule may relabel


def _day(s) -> date | None:
    return date.fromisoformat(s) if s else None


def load_listings(path=None) -> dict[str, dict]:
    """{normalized company name: {company, listed_on, delisted_on, source_url, ...}}"""
    path = path or LISTINGS
    out = {}
    if path.exists():
        with path.open(newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                out[normalize_name(r["company"])] = {**r, "listed_on": _day(r["listed_on"]), "delisted_on": _day(r["delisted_on"])}
    return out


def load_labels(path=None) -> dict[str, list[dict]]:
    """{normalized company name: [{ref, label, reason, source_url, ...}]}"""
    path = path or LABELS_FILE
    out = defaultdict(list)
    if path.exists():
        with path.open(newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if r["label"] not in LABELS:
                    raise ValueError(f"round_labels.csv: unknown label {r['label']!r} for {r['company']}")
                out[normalize_name(r["company"])].append(r)
    return out


def listing_of(curated: dict | None, exits: list[dict]) -> dict | None:
    """The curated listing, or the first dated listing among the company's exits; None when neither is known."""
    if curated:
        return curated
    days = sorted((e["event_date"], e["source_url"] or "") for e in exits if e["subtype"] in LISTING_EXITS and e["event_date"])
    return {"listed_on": days[0][0], "delisted_on": None, "source_url": days[0][1], "exchange": None} if days else None


def opened(r: dict) -> date | None:
    """The earliest date any source gives for a round: its first sale or its first report."""
    days = [s["date"] for s in r["sources"] if s["date"]]
    return min(days) if days else r["date"]


def relabel(rounds: list[dict], listing: dict | None = None, labels: list[dict] | None = None,
            refs: dict[str, str] | None = None, unused: list | None = None) -> list[dict]:
    """Set the kind of rounds that are not venture equity. `refs` maps an event id to its reference (rounds.event_ref).
    Label rows naming a record the company does not have are appended to `unused`, so the build can refuse a stale file."""
    refs, by_ref = refs or {}, {}
    for d in labels or []:
        by_ref[d["ref"]] = d
    met = set()
    for r in rounds:
        r["kind_reason"] = r["kind_url"] = None
        hit = next((by_ref[refs.get(e, e)] for e in r["event_ids"] if refs.get(e, e) in by_ref), None)
        met |= {refs.get(e, e) for e in r["event_ids"]} & set(by_ref)
        if hit:
            r["amount_kind"], r["kind_reason"], r["kind_url"] = hit["label"], hit["reason"], hit["source_url"]
            continue
        day = opened(r)
        if listing and day and r["amount_kind"] in SALE_KINDS and day >= listing["listed_on"] and not (listing["delisted_on"] and day >= listing["delisted_on"]):
            r["amount_kind"], r["kind_url"] = "listed_sale", listing["source_url"]
            r["kind_reason"] = (f"Its shares were {'already listed' if listing.get('date_basis') == 'listed_by' else 'listed'}"
                                f"{' on ' + listing['exchange'] if listing.get('exchange') else ''} "
                                f"{'by' if listing.get('date_basis') == 'listed_by' else 'from'} {listing['listed_on'].isoformat()}")
    if unused is not None:
        unused += [d for ref, d in by_ref.items() if ref not in met]
    return rounds


ELSEWHERE = {"equity", "mixed", "undisclosed", "debt"}
SETTLED = timedelta(days=90)          # a move and a raise announced in one season count as Texas


def raised_elsewhere(rounds: list[dict], places: dict[str, list[tuple]], texas_days: list[date]) -> list[dict]:
    """Label rounds whose Form D gives an address outside Texas in every version filed, when no record puts the
    company in Texas until more than 90 days after. `places` maps a Form D event id to its (city, state) pairs.
    A label set by hand stands."""
    first = min(texas_days, default=None)
    for r in rounds:
        if r["amount_kind"] not in ELSEWHERE or r.get("kind_reason"):
            continue
        at = [places.get(e) or [] for e in r["event_ids"] if e.startswith("formd:")]
        if not at or not all(at) or any(state in (None, "", "TX") for ps in at for _, state in ps):
            continue
        days = [s["date"] for s in r["sources"] if s["date"]] or ([r["date"]] if r["date"] else [])
        if not days or first and first <= max(days) + SETTLED:
            continue
        city, state = at[0][0]
        r["amount_kind"] = "outside_texas"
        r["kind_reason"] = f"The filing gives {(city or '').title()}, {state}, and no record places the company in Texas until {'later' if first else 'now'}"
        r["kind_url"] = next((x.get("source_url") or x.get("url") for x in r["sources"] if x.get("source_url") or x.get("url")), None)
    return rounds


def load_support(path=None) -> dict[str, dict[str, dict]]:
    """{normalized company name: {ref: {amount_usd, source_url, ...}}}"""
    path = path or SUPPORT
    out = defaultdict(dict)
    if path.exists():
        with path.open(newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                out[normalize_name(r["company"])][r["ref"]] = {**r, "amount_usd": float(r["amount_usd"])}
    return out


def hold_back(rounds: list[dict], events: list[dict], support: dict[str, dict] | None = None, used: set | None = None) -> list[dict]:
    """Label equity rounds that rest on one Form D amount out of line with every other offering of the company.
    `support` rows that decided a round are added to `used`, so the build can refuse a stale file."""
    support = support or {}
    filed = {e["event_id"]: e for e in events if e["type"] == "formd" and e["amount"]}
    for r in rounds:
        mine = [filed[e] for e in r["event_ids"] if e in filed]
        if r["amount_kind"] != "equity" or not mine:
            continue
        top = max(mine, key=lambda e: e["amount"])
        others = [e["amount"] for k, e in filed.items() if k != top["event_id"]]
        big = top["amount"]
        if big < SLIP_MIN_AMOUNT or not others or big < SLIP_RATIO * max(others):
            continue
        need = SUPPORT_SHARE * big
        # the filing that gave the amount says nothing about itself: another one of the same offering has to
        history = sorted((h for h in (top.get("detail") or {}).get("history") or [] if h[1]), key=lambda h: str(h[0]))
        if any((s["amount"] or 0) >= need for s in r["sources"] if s["type"] != "formd") or any(h[1] >= need for h in history[:-1]):
            continue
        page = support.get(top["event_id"])
        if page and page["amount_usd"] >= need:
            if used is not None:
                used.add(top["event_id"])
            continue
        r["amount_kind"], r["kind_url"] = "unconfirmed_amount", None
        r["kind_reason"] = (f"The filing gives ${big:,.0f}, {big / max(others):.0f} times the company's next largest offering "
                            f"(${max(others):,.0f}). No other source we hold shows an amount of this size, so it may be a slip in the form")
    return rounds
