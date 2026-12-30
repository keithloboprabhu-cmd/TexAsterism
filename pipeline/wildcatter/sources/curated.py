"""Load the committed, collector-written CSVs under data/curated into the clean layer.

Families: investors' own pages -> 'investor_page'; accelerator/competition/university pages ->
'program_page' (or 'university'); news and press releases -> 'news'; state award lists -> 'state'.
"""
from __future__ import annotations

import csv
import json
import re
from datetime import date
from pathlib import Path

import pandas as pd

from .. import config
from ..names import clean_display_name, normalize_domain, normalize_name, slugify

CUR = config.CURATED


def _rows(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as fh:
        return [{k: (v or "").strip() for k, v in r.items()} for r in csv.DictReader(fh)]


def _d(s: str | None):
    try:
        return date.fromisoformat(s) if s else None
    except ValueError:
        return None


def _i(s):
    return int(s) if s and str(s).isdigit() else None


def _mention(mid, source, family, kind, name, **kw) -> dict:
    web = kw.get("website") or None
    return {
        "mention_id": mid, "source": source, "family": family, "kind": kind,
        "name": clean_display_name(name), "name_norm": normalize_name(name), "aliases": kw.get("aliases"),
        "website": web, "domain": normalize_domain(web), "city": kw.get("city") or None,
        "state": (kw.get("state") or None), "zip": None, "country": kw.get("country") or None,
        "duns": None, "uei": None, "cik": None, "founded_year": kw.get("founded_year"),
        "description": (kw.get("description") or None), "sector_hint": kw.get("sector_hint") or None,
        "first_date": kw.get("first_date"), "last_date": kw.get("last_date"), "people": None,
        "source_url": kw.get("source_url"), "retrieved_at": _d(kw.get("retrieved_at")),
        "extra": json.dumps(kw.get("extra") or {}),
    }


def _loc(mid, city, state, basis, source, url, retrieved, obs_date=None, country=None):
    return {"mention_id": mid, "city": city or None, "state": state or None, "zip": None,
            "country": country or ("US" if state and len(state) == 2 else None), "obs_date": obs_date,
            "basis": basis, "source": source, "source_url": url, "retrieved_at": _d(retrieved)}


# Agencies sometimes appear in a press release's list of backers. They award grants and contracts; they are not investors.
NOT_INVESTORS = re.compile(r"^(national science foundation|nsf|nasa|national institutes? of health|nih|u\.?s\.? .*|department of .*|darpa|arpa-?[eh]|cprit|"
                           r"cancer prevention.*|air force.*|afwerx|spacewerx|army.*|navy.*|undisclosed.*|existing investors?|angel investors?|individual.*|others?|various.*)$", re.I)


# Rows of the rounds files that turned out not to be a round at all: a customer contract reported as funding, or a
# figure that is a total to date. They stay in the file (a row's position is part of its id) and are never loaded.
NOT_A_ROUND = {"contract", "withdrawn"}


def split_names(s: str) -> list[str]:
    return [x.strip() for x in (s or "").split("|") if x.strip()]


def investor_names(s: str) -> list[str]:
    return [x for x in split_names(s) if not NOT_INVESTORS.match(x)]


INVESTOR_HQ = CUR / "investors" / "hq.csv"


def investor_places(path: Path = INVESTOR_HQ) -> dict[str, dict]:
    """Normalised investor name -> the row of hq.csv that says where it is based.

    hq.csv has the columns of the other investor files, but it only answers one question about investors that are
    already on record (named in a round or on a page), so it adds no investor, no profile and no spelling."""
    return {normalize_name(r["name"]): r for r in _rows(path)} if path.exists() else {}


def load(con) -> dict:
    from ..db import reset_source
    for prefix in ("investor_list", "portfolio:", "program:", "program_index", "news:", "newsinv", "exits:", "state:"):
        reset_source(con, prefix)
    M, L, E, K = {}, [], {}, {}

    def add_m(m):
        M.setdefault(m["mention_id"], m)

    # --- investors -------------------------------------------------------------
    inv_slugs = {}
    for f in sorted((CUR / "investors").glob("*.csv")):
        if f == INVESTOR_HQ:
            continue
        for r in _rows(f):
            mid = f"investor_list:{r['slug']}"
            inv_slugs[r["slug"]] = mid
            add_m(_mention(mid, "investor_list", "investor_page", "investor", r["name"], website=r["website"],
                           city=r["hq_city"], state=r["hq_state"], country=r["hq_country"] or None,
                           founded_year=_i(r["founded_year"]), description=r["description"],
                           sector_hint=r["sectors"], source_url=r["source_url"], retrieved_at=r["retrieved_at"],
                           extra={"type": r["type"], "stages": split_names(r["stages"]), "sectors": split_names(r["sectors"]),
                                  "portfolio_url": r["portfolio_url"], "slug": r["slug"], "notes": r["notes"]}))
            if r["hq_city"] or r["hq_state"]:
                L.append(_loc(mid, r["hq_city"], r["hq_state"], "stated_hq", "investor_list", r["source_url"],
                              r["retrieved_at"], country=r["hq_country"]))
    # --- programs index --------------------------------------------------------
    programs = {}
    for f in sorted((CUR / "program_index").glob("*.csv")):
        for r in _rows(f):
            programs[r["slug"]] = r
    # --- portfolios ------------------------------------------------------------
    for f in sorted((CUR / "portfolio").glob("*.csv")):
        slug = f.stem
        src = f"portfolio:{slug}"
        inv = inv_slugs.get(slug)
        for r in _rows(f):
            mid = f"{src}:{slugify(r['company_name'])}"
            add_m(_mention(mid, src, "investor_page", "company", r["company_name"], website=r["company_url"],
                           city=r["hq_city"], state=r["hq_state"], description=r["description"][:300],
                           sector_hint=r["sector"], source_url=r["source_url"], retrieved_at=r["retrieved_at"],
                           extra={"status": r["status"], "first_investment_year": _i(r["first_investment_year"]),
                                  "extraction": r["extraction"]}))
            if r["hq_city"] or r["hq_state"]:
                L.append(_loc(mid, r["hq_city"], r["hq_state"], "listing", src, r["source_url"], r["retrieved_at"]))
            if inv:
                lid = f"{src}:{slugify(r['company_name'])}"
                K[lid] = {"link_id": lid, "investor_mention_id": inv, "company_mention_id": mid, "relation": "portfolio",
                          "event_id": None, "link_date": date(_i(r["first_investment_year"]), 1, 1) if _i(r["first_investment_year"]) else None,
                          "status": r["status"] or None, "source": src, "source_url": r["source_url"],
                          "retrieved_at": _d(r["retrieved_at"]), "confidence": 0.95}
    # --- program cohorts -------------------------------------------------------
    for f in sorted((CUR / "programs").glob("*.csv")):
        slug = f.stem
        src = f"program:{slug}"
        meta = programs.get(slug, {})
        fam = "university" if meta.get("type") == "university_spinout_list" else "program_page"
        inv = inv_slugs.get(slug)
        for r in _rows(f):
            cslug = slugify(r["company_name"])
            mid = f"{src}:{cslug}"
            add_m(_mention(mid, src, fam, "company", r["company_name"], website=r["company_url"], city=r["hq_city"],
                           state=r["hq_state"], description=r["description"][:300], sector_hint=r["sector"],
                           source_url=r["source_url"], retrieved_at=r["retrieved_at"],
                           extra={"extraction": r["extraction"]}))
            if r["hq_city"] or r["hq_state"]:
                L.append(_loc(mid, r["hq_city"], r["hq_state"], "listing", src, r["source_url"], r["retrieved_at"]))
            yr = _i(r["year"])
            eid = f"{src}:{cslug}:{slugify(r['cohort'] or str(yr or ''))}"
            E[eid] = {"event_id": eid, "mention_id": mid, "type": "program", "subtype": meta.get("type") or "program",
                      "event_date": date(yr, 1, 1) if yr else None, "date_precision": "year" if yr else None,
                      "amount": None, "amount_kind": None,
                      "label": (meta.get("name") or slug) + (f" · {r['cohort']}" if r["cohort"] else (f" · {yr}" if yr else "")),
                      "detail": json.dumps({"program": slug, "program_name": meta.get("name"), "cohort": r["cohort"], "year": yr}),
                      "source": src, "source_url": r["source_url"], "source_date": None,
                      "retrieved_at": _d(r["retrieved_at"]), "confidence": 0.95}
            if inv:
                K[eid] = {"link_id": eid, "investor_mention_id": inv, "company_mention_id": mid, "relation": "cohort",
                          "event_id": eid, "link_date": date(yr, 1, 1) if yr else None, "status": None, "source": src,
                          "source_url": r["source_url"], "retrieved_at": _d(r["retrieved_at"]), "confidence": 0.9}
    # --- announced rounds ------------------------------------------------------
    for f in sorted((CUR / "rounds").glob("*.csv")):
        src = f"news:{f.stem}"
        for n, r in enumerate(_rows(f)):
            if r["amount_kind"] in NOT_A_ROUND:       # kept in the file as a visible correction; no record is made of it
                continue
            cslug = slugify(r["company_name"])
            mid = f"{src}:{cslug}"
            add_m(_mention(mid, src, "news", "company", r["company_name"], website=r["company_url"], city=r["hq_city"],
                           state=r["hq_state"], source_url=r["source_url"], retrieved_at=r["retrieved_at"],
                           extra={"extraction": r["extraction"]}))
            if r["hq_city"] or r["hq_state"]:
                L.append(_loc(mid, r["hq_city"], r["hq_state"], "stated_hq", src, r["source_url"], r["retrieved_at"],
                              obs_date=_d(r["announced_date"])))
            conf = 0.8 if r["extraction"] == "ai_extracted" else 0.9
            eid = f"{src}:{cslug}:{r['announced_date'] or 'nd'}:{n}"
            amt = float(r["amount_usd"]) if r["amount_usd"] else None
            E[eid] = {"event_id": eid, "mention_id": mid, "type": "round", "subtype": r["stage"] or None,
                      "event_date": _d(r["announced_date"]), "date_precision": "day" if r["announced_date"] else None,
                      "amount": amt, "amount_kind": r["amount_kind"] if amt or r["amount_kind"] != "equity" else "equity",
                      "label": (r["stage"].replace("-", " ").title() if r["stage"] else "Round"),
                      "detail": json.dumps({"investors": split_names(r["investors"]), "leads": split_names(r["lead_investors"]),
                                            "source_name": r["source_name"], "notes": r["notes"], "extraction": r["extraction"]}),
                      "source": src, "source_url": r["source_url"], "source_date": _d(r["source_date"]),
                      "retrieved_at": _d(r["retrieved_at"]), "confidence": conf}
            leads = {normalize_name(x) for x in split_names(r["lead_investors"])}
            for nm in dict.fromkeys(investor_names(r["investors"]) + investor_names(r["lead_investors"])):
                imid = f"newsinv:{slugify(nm)}"
                add_m(_mention(imid, "newsinv", "news", "investor", nm, source_url=r["source_url"], retrieved_at=r["retrieved_at"]))
                lid = f"{eid}:{slugify(nm)}"
                K[lid] = {"link_id": lid, "investor_mention_id": imid, "company_mention_id": mid,
                          "relation": "round_lead" if normalize_name(nm) in leads else "round_participant",
                          "event_id": eid, "link_date": _d(r["announced_date"]), "status": None, "source": src,
                          "source_url": r["source_url"], "retrieved_at": _d(r["retrieved_at"]), "confidence": conf}
    # --- exits -----------------------------------------------------------------
    for f in sorted((CUR / "exits").glob("*.csv")):
        src = f"exits:{f.stem}"
        for n, r in enumerate(_rows(f)):
            cslug = slugify(r["company_name"])
            mid = f"{src}:{cslug}"
            add_m(_mention(mid, src, "news", "company", r["company_name"], website=r["company_url"], city=r["hq_city"],
                           state=r["hq_state"], source_url=r["source_url"], retrieved_at=r["retrieved_at"]))
            if r["hq_city"] or r["hq_state"]:
                L.append(_loc(mid, r["hq_city"], r["hq_state"], "stated_hq", src, r["source_url"], r["retrieved_at"], obs_date=_d(r["exit_date"])))
            eid = f"{src}:{cslug}:{r['exit_type']}:{n}"
            E[eid] = {"event_id": eid, "mention_id": mid, "type": "exit", "subtype": r["exit_type"],
                      "event_date": _d(r["exit_date"]), "date_precision": "day" if r["exit_date"] else None,
                      "amount": float(r["price_usd"]) if r["price_usd"] else None,
                      "amount_kind": "acquisition" if r["price_usd"] else None,
                      "label": {"acquired": "Acquired" + (f" by {r['acquirer']}" if r["acquirer"] else ""), "ipo": "IPO",
                                "spac": "SPAC listing", "direct_listing": "Direct listing", "shutdown": "Shut down",
                                "moved_out": "Moved HQ out of Texas"}[r["exit_type"]],
                      "detail": json.dumps({"acquirer": r["acquirer"], "source_name": r["source_name"], "notes": r["notes"]}),
                      "source": src, "source_url": r["source_url"], "source_date": None,
                      "retrieved_at": _d(r["retrieved_at"]), "confidence": 0.8 if r["extraction"] == "ai_extracted" else 0.9}
    # --- state awards ----------------------------------------------------------
    for f in sorted((CUR / "state").glob("*.csv")):
        src = f"state:{f.stem}"
        for n, r in enumerate(_rows(f)):
            cslug = slugify(r["recipient_name"])
            mid = f"{src}:{cslug}"
            add_m(_mention(mid, src, "state", "company", r["recipient_name"], website=r["recipient_url"], city=r["hq_city"],
                           state=r["hq_state"], description=r["purpose"][:300], source_url=r["source_url"], retrieved_at=r["retrieved_at"]))
            if r["hq_city"] or r["hq_state"]:
                L.append(_loc(mid, r["hq_city"], r["hq_state"], "award_address", src, r["source_url"], r["retrieved_at"], obs_date=_d(r["award_date"])))
            eid = f"{src}:{cslug}:{n}"
            E[eid] = {"event_id": eid, "mention_id": mid, "type": "grant", "subtype": "state:" + slugify(r["program"]),
                      "event_date": _d(r["award_date"]), "date_precision": "day" if r["award_date"] else None,
                      "amount": float(r["amount_usd"]) if r["amount_usd"] else None, "amount_kind": "grant",
                      "label": r["program"], "detail": json.dumps({"purpose": r["purpose"], "source_name": r["source_name"], "notes": r["notes"]}),
                      "source": src, "source_url": r["source_url"], "source_date": _d(r["award_date"]),
                      "retrieved_at": _d(r["retrieved_at"]), "confidence": 0.9}
    mdf, ldf, edf, kdf = (pd.DataFrame(list(M.values())), pd.DataFrame(L), pd.DataFrame(list(E.values())), pd.DataFrame(list(K.values())))
    if len(mdf):
        con.execute("INSERT INTO clean.mention BY NAME SELECT * FROM mdf")
    if len(ldf):
        con.execute("INSERT INTO clean.location_obs BY NAME SELECT * FROM ldf")
    if len(edf):
        con.execute("INSERT INTO clean.event BY NAME SELECT * FROM edf")
    if len(kdf):
        con.execute("INSERT INTO clean.link BY NAME SELECT * FROM kdf")
    # program index is kept as a raw table for the analytics layer
    pdf = pd.DataFrame(list(programs.values())) if programs else pd.DataFrame(columns=["slug", "name", "type", "operator", "hq_city", "hq_state", "website", "source_url", "retrieved_at", "notes"])
    con.execute("CREATE OR REPLACE TABLE raw.program_index AS SELECT * FROM pdf")
    return {"mentions": len(mdf), "locations": len(ldf), "events": len(edf), "links": len(kdf)}
