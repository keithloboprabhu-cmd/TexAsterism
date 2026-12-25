"""The tracked-startup definition (SPEC §1.1) and confidence label (SPEC §1.8) as code.

`evaluate()` is a pure function so each rule can be unit-tested. It returns
{tracked, label, category, reasons}: `reasons` lists every rule outcome in plain words and is
shown on the company profile ("why is this here / why is this labelled LIKELY").
"""
from __future__ import annotations

import re

MIN_FOUNDED_YEAR = 2000
MAX_AGE_AT_FIRST_SIGNAL = 15
CONTRACTOR_MIN_AWARDS = 20      # research_contractor: this many SBIR/STTR awards ...
CONTRACTOR_MIN_SPAN = 10        # ... across at least this many years, with no equity signal
EQUITY_SIGNALS = {"portfolio", "announced_round", "formd_equity", "program"}
PRIMARY_SIGNALS = {"sbir", "state_award", "portfolio", "program", "formd_equity", "university_spinout", "announced_round"}

# Form D industry groups that are not operating startups (funds, property, drilling programs, lenders)
FORMD_EXCLUDED_GROUPS = {
    "Pooled Investment Fund", "REITS and Finance", "Commercial", "Residential", "Construction",
    "Other Real Estate", "Oil and Gas", "Commercial Banking", "Investing", "Insurance",
    "Restaurants", "Lodging and Conventions",
}
# When a Form D is the ONLY evidence, an ordinary business cannot be told from a startup unless it
# sits in a venture-typical industry group or was incorporated within five years of filing.
FORMD_VENTURE_GROUPS = {
    "Computers", "Other Technology", "Telecommunications", "Biotechnology", "Pharmaceuticals",
    "Energy Conservation", "Environmental Services", "Other Energy",
}

# Name patterns for vehicles and non-companies. Applied to every candidate.
NOT_A_COMPANY = [
    (re.compile(r"\b(university|college|school district|independent school|isd|city of|county of|state of|department of|u\.?s\.? (army|navy|air force))\b", re.I), "public or academic institution"),
    (re.compile(r"\b(foundation|church|ministr(y|ies)|association|society|chamber of commerce|non-?profit)\b", re.I), "non-profit style name"),
]
# Name patterns that mark funds / SPVs / property and mineral vehicles. Applied when SEC filings are the only evidence.
VEHICLE = re.compile(
    r"\b(fund( [ivx]+| \d+)?|spv|reit|l\.?p\.?|lp|llp|partners|capital|holdings?|investors?|investments?|ventures|"
    r"propert(y|ies)|realty|real estate|apartments?|land|ranch|minerals?|royalt(y|ies)|oil|gas|drilling|"
    r"energy partners|acquisition corp|bank|bancshares|trust|co-?invest\w*|opportunit(y|ies)|estates?|"
    r"development|multifamily|storage|hotel|plaza|tower|village|crossing|portfolio|equity|joint venture|jv|"
    r"series [a-z0-9]+ of|a series of|feeder|offshore|onshore|qp|access vehicle)\b", re.I)


# "... VIII", "... 2023", "... No. 4": syndication vehicles are numbered; companies rarely are.
SERIES_NUMBER = re.compile(r"\s(?:[IVX]{2,5}|(?:19|20)\d\d|(?:no\.?|number|#)\s*\d+)$|\s(?:partnership|stables|investors?)\b.*\s\d+$", re.I)


def evaluate(*, name: str, families: list[str], tx_families: list[str], tx_historical: bool,
             has_any_location: bool, implied_tx: bool, founded_year: int | None, first_seen_year: int | None,
             first_signal_year: int | None, signal_types: list[str], n_sbir: int = 0, sbir_span: int = 0,
             formd_groups: list[str] | None = None, formd_fund_flag: bool = False,
             min_match_score: float = 1.0, formd_recent: bool = False, entity_types: list[str] | None = None,
             large_revenue: bool = False) -> dict:
    reasons: list[str] = []
    formd_groups = formd_groups or []
    signals = set(signal_types)

    # T1 Texas HQ ------------------------------------------------------------------------------
    t1 = bool(tx_families)
    t1_implied = (not t1) and implied_tx
    if t1:
        reasons.append(f"T1 pass: Texas HQ supported by {len(tx_families)} source family(ies): {', '.join(tx_families)}")
    elif t1_implied:
        reasons.append("T1 inferred: no source states a location; Texas presence implied by membership of a Texas program")
    elif tx_historical:
        reasons.append("T1 fail: Texas location seen only before 2015")
    elif has_any_location:
        reasons.append("T1 fail: every stated location is outside Texas")
    else:
        reasons.append("T1 fail: no source states a location")

    # T2 age -----------------------------------------------------------------------------------
    first_year = founded_year or first_seen_year
    if first_year is None:
        t2 = True
        reasons.append("T2 unknown: no founding or first-seen year; kept, age unverified")
    elif first_year < MIN_FOUNDED_YEAR:
        t2 = False
        reasons.append(f"T2 fail: first seen/founded {first_year}, before {MIN_FOUNDED_YEAR}")
    elif first_signal_year is not None and first_signal_year - first_year > MAX_AGE_AT_FIRST_SIGNAL:
        t2 = False
        reasons.append(f"T2 fail: first venture signal {first_signal_year - first_year} years after {first_year}")
    else:
        t2 = True
        reasons.append(f"T2 pass: {'founded' if founded_year else 'first seen'} {first_year}")

    # T3 independent operating company -----------------------------------------------------------
    t3, category = True, "startup"
    for rx, why in NOT_A_COMPANY:
        if rx.search(name):
            t3, category = False, "not_a_company"
            reasons.append(f"T3 fail: {why}")
            break
    sec_only = set(families) <= {"sec"}
    if t3 and (formd_fund_flag or any(g == "Pooled Investment Fund" for g in formd_groups)):
        t3, category = False, "fund_or_vehicle"
        reasons.append("T3 fail: files Form D as a pooled investment fund")
    if t3 and sec_only and formd_groups and all(g in FORMD_EXCLUDED_GROUPS for g in formd_groups):
        t3, category = False, "fund_or_vehicle"
        reasons.append(f"T3 fail: only evidence is Form D in excluded industry group(s): {', '.join(formd_groups)}")
    if t3 and sec_only and VEHICLE.search(name):
        t3, category = False, "fund_or_vehicle"
        reasons.append("T3 fail: only evidence is a Form D and the name reads as a fund, SPV or property/mineral vehicle")
    if t3 and sec_only and any("Partnership" in (e or "") for e in entity_types or []):
        t3, category = False, "fund_or_vehicle"
        reasons.append("T3 fail: only evidence is a Form D and the issuer is a partnership")
    if t3 and sec_only and not (set(formd_groups) & FORMD_VENTURE_GROUPS or formd_recent):
        t3, category = False, "unproven_business"
        reasons.append("T3 fail: only evidence is a Form D in a general industry group and the company was not newly incorporated, "
                       "so it cannot be told apart from an ordinary business")
    if t3 and sec_only and SERIES_NUMBER.search(re.sub(r",?\s+(llc|inc\.?|corp\.?|l\.?p\.?|ltd\.?)$", "", name, flags=re.I)):
        t3, category = False, "fund_or_vehicle"
        reasons.append("T3 fail: only evidence is a Form D and the name is one of a numbered series of vehicles")
    if t3 and sec_only and large_revenue:
        t3, category = False, "established_business"
        reasons.append("T3 fail: reported revenue over $100M on its first Form D and nothing else marks it as a startup")
    if t3:
        reasons.append("T3 pass: no fund, vehicle or institution markers")

    # T4 venture signal --------------------------------------------------------------------------
    t4 = bool(signals & PRIMARY_SIGNALS)
    reasons.append(("T4 pass: " + ", ".join(sorted(signals))) if t4 else "T4 fail: no venture or growth signal")

    # a private-equity firm owning the company is not a venture signal, and with only a filing beside it
    # the company is treated as a PE holding rather than a startup
    if t3 and "pe_holding" in signals and not (signals & (PRIMARY_SIGNALS - {"formd_equity"})):
        category = "pe_holding"
        reasons.append("Not counted as a startup: listed by a private-equity firm and no venture, program or research-award signal")

    # long-running research contractors are kept but not counted as startups
    if t3 and n_sbir >= CONTRACTOR_MIN_AWARDS and sbir_span >= CONTRACTOR_MIN_SPAN and not (signals & EQUITY_SIGNALS):
        category = "research_contractor"
        reasons.append(f"Not counted as a startup: {n_sbir} SBIR/STTR awards over {sbir_span} years and no equity signal (research contractor)")

    tracked = (t1 or t1_implied) and t2 and t3 and t4 and category == "startup"

    # label --------------------------------------------------------------------------------------
    if not tracked:
        label = "EXCLUDED"
    elif t1_implied:
        label = "UNCONFIRMED"
    elif min_match_score < 0.85 and len(tx_families) < 2:
        label = "UNCONFIRMED"
        reasons.append(f"Label: UNCONFIRMED because records were merged on a weak match (score {min_match_score:.2f})")
    elif len(tx_families) >= 2 and not (set(tx_families) <= {"sec"}):
        label = "VERIFIED"
        reasons.append("Label: VERIFIED — two or more independent source families place the HQ in Texas")
    elif set(tx_families) == {"sec"}:
        label = "LIKELY"
        reasons.append("Label: LIKELY — Texas HQ rests on an SEC filing address only")
    else:
        label = "LIKELY"
        reasons.append("Label: LIKELY — one source family places the HQ in Texas")
    return {"tracked": tracked, "label": label, "category": category if (t3 and (tracked or category != "startup")) else (category if not t3 else "not_tracked"),
            "reasons": reasons, "rules": {"t1": t1, "t1_implied": t1_implied, "t2": t2, "t3": t3, "t4": t4}}
