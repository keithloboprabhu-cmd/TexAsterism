"""Federal small-business innovation awards that started in 2024 or later.

Why this exists: SBIR.gov's bulk file effectively stops at the end of 2023, so recent awards are read
from the agencies' own public systems. The start-date cut keeps the two from counting an award twice.

  nsf          NSF Award Search API (SBIR/STTR programs)          https://api.nsf.gov
  nih          NIH RePORTER API (SBIR/STTR activity codes)         https://api.reporter.nih.gov
  usaspending  USAspending.gov API, awards described as SBIR/STTR, https://api.usaspending.gov
               excluding NSF and HHS because the two APIs above already cover them

All three are public, keyless U.S. government services. Principal investigators and contacts are dropped.
"""
from __future__ import annotations

import json
import re

import pandas as pd

from .. import config
from ..fetch import Fetcher
from ..names import aliases, clean_display_name, normalize_name, zip5
from . import held, whole

EXTRACT = config.EXTRACTS / "federal_recent_tx.parquet"
FAMILY = "federal_awards"
START = "2024-01-01"
SOURCES = ("nsf", "nih", "usaspending")
NIH_CODES = ["R41", "R42", "R43", "R44", "U43", "U44", "SB1", "UB1", "UT1", "UT2"]


def _phase(text: str) -> str:
    t = text.lower()
    if re.search(r"phase (iii|3)\b", t):
        return "phase-3"
    if re.search(r"phase (ii|2)[ab]?\b|fast.?track", t):
        return "phase-2"
    if re.search(r"phase (i|1)\b", t):
        return "phase-1"
    return "phase-unknown"


def fetch_nsf(f: Fetcher) -> list[dict]:
    out, seen = [], set()
    fields = "id,title,awardeeName,awardeeCity,awardeeStateCode,awardeeZipCode,startDate,expDate,estimatedTotalAmt,fundsObligatedAmt,fundProgramName,ueiNumber"
    for prog in ("SBIR Phase I", "SBIR Phase II", "STTR Phase I", "STTR Phase II"):
        offset = 1
        while offset < 3000:
            url = ("https://api.nsf.gov/services/v1/awards.json?awardeeStateCode=TX&startDateStart=01/01/2024"
                   f"&fundProgramName={prog.replace(' ', '%20')}&printFields={fields}&rpp=25&offset={offset}")
            rows = f.get(url, max_age_days=5).json().get("response", {}).get("award", [])
            for r in rows:
                if r.get("id") in seen or (r.get("fundProgramName") or "")[:4] not in ("SBIR", "STTR"):
                    continue
                seen.add(r["id"])
                d = pd.to_datetime(r.get("startDate"), errors="coerce")
                out.append({"source": "nsf", "award_id": r["id"], "company": r.get("awardeeName"), "city": r.get("awardeeCity"),
                            "state": r.get("awardeeStateCode"), "zip": zip5(r.get("awardeeZipCode")), "uei": r.get("ueiNumber"),
                            "date": d.date() if pd.notna(d) else None, "amount": r.get("fundsObligatedAmt") or r.get("estimatedTotalAmt"),
                            "program": (r.get("fundProgramName") or "")[:4].lower(), "phase": _phase(r.get("fundProgramName") or ""),
                            "agency": "National Science Foundation", "title": r.get("title"), "kind": "grant",
                            "url": f"https://www.nsf.gov/awardsearch/showAward?AWD_ID={r['id']}"})
            if len(rows) < 25:
                break
            offset += 25
    return out


def fetch_nih(f: Fetcher) -> list[dict]:
    out, offset = [], 0
    while offset < 5000:
        body = {"criteria": {"org_states": ["TX"], "activity_codes": NIH_CODES, "fiscal_years": [2024, 2025, 2026, 2027]},
                "offset": offset, "limit": 500, "sort_field": "project_start_date", "sort_order": "asc"}
        res = f.get("https://api.reporter.nih.gov/v2/projects/search", method="POST", json_body=body, max_age_days=5).json()
        rows = res.get("results", [])
        for r in rows:
            org = r.get("organization") or {}
            d = pd.to_datetime(r.get("award_notice_date") or r.get("budget_start"), errors="coerce")
            code = r.get("activity_code") or ""
            out.append({"source": "nih", "award_id": r.get("project_num"), "company": org.get("org_name"), "city": org.get("org_city"),
                        "state": org.get("org_state"), "zip": zip5(org.get("org_zipcode")), "uei": (org.get("org_ueis") or [None])[0],
                        "date": d.date() if pd.notna(d) else None, "amount": r.get("award_amount"),
                        "program": "sttr" if code in ("R41", "R42", "UT1", "UT2") else "sbir",
                        "phase": "phase-1" if code in ("R41", "R43", "U43", "UT1") else "phase-2",
                        "agency": "Department of Health and Human Services", "title": r.get("project_title"), "kind": "grant",
                        "url": r.get("project_detail_url") or "https://reporter.nih.gov/"})
        if len(rows) < 500:
            break
        offset += 500
    return out


def fetch_usaspending(f: Fetcher) -> list[dict]:
    out, seen = [], set()
    for codes, kind in ((["A", "B", "C", "D"], "contract"), (["02", "03", "04", "05"], "grant")):
        for kw in ("SBIR", "STTR", "small business innovation research", "small business technology transfer"):
            for page in range(1, 60):
                body = {"filters": {"keywords": [kw], "award_type_codes": codes,
                                    "recipient_locations": [{"country": "USA", "state": "TX"}],
                                    "time_period": [{"start_date": START, "end_date": "2027-12-31", "date_type": "new_awards_only"}]},
                        "fields": ["Award ID", "Recipient Name", "Start Date", "Award Amount", "Awarding Agency", "Awarding Sub Agency",
                                   "Description", "Recipient UEI", "Recipient Location", "generated_internal_id"],
                        "page": page, "limit": 100, "sort": "Start Date", "order": "desc"}
                res = f.get("https://api.usaspending.gov/api/v2/search/spending_by_award/", method="POST", json_body=body, max_age_days=5).json()
                for r in res.get("results", []):
                    gid, ag = r.get("generated_internal_id"), r.get("Awarding Agency") or ""
                    if gid in seen or ag in ("National Science Foundation", "Department of Health and Human Services"):
                        continue
                    seen.add(gid)
                    loc = r.get("Recipient Location") or {}
                    d = pd.to_datetime(r.get("Start Date"), errors="coerce")
                    desc = r.get("Description") or ""
                    if pd.isna(d) or str(d.date()) < START:
                        continue
                    out.append({"source": "usaspending", "award_id": r.get("Award ID"), "company": r.get("Recipient Name"),
                                "city": loc.get("city_name"), "state": loc.get("state_code") or "TX", "zip": zip5(loc.get("zip5")),
                                "uei": r.get("Recipient UEI"), "date": d.date(), "amount": r.get("Award Amount"),
                                "program": "sttr" if re.search(r"\bsttr\b|technology transfer", desc, re.I) else "sbir", "phase": _phase(desc),
                                "agency": ag, "title": desc[:200], "kind": kind,
                                "url": f"https://www.usaspending.gov/award/{gid}"})
                if not res.get("page_metadata", {}).get("hasNext"):
                    break
    return out


def build_extract(retrieved_at: str) -> pd.DataFrame:
    # Government APIs publish their own rate limits; robots.txt covers web pages, not these endpoints.
    f = Fetcher(min_interval=0.6, respect_robots=False)
    rows = []
    for fn in (fetch_nsf, fetch_nih, fetch_usaspending):
        try:
            got = fn(f)
            print(f"{fn.__name__}: {len(got)} awards", flush=True)
            rows += got
        except Exception as e:
            print(f"{fn.__name__}: FAILED {type(e).__name__}: {str(e)[:300]}", flush=True)
    df = pd.DataFrame(rows)
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce")
    df["date"] = pd.to_datetime(df["date"])
    df = df[df["company"].notna() & (df["date"] >= START)].drop_duplicates(["source", "award_id", "date"])
    whole(len(df), held(EXTRACT), 0.97)
    df["retrieved_at"] = retrieved_at
    df = df.sort_values(["source", "date", "award_id"]).reset_index(drop=True)
    df.to_parquet(EXTRACT, index=False, compression="zstd")
    return df


def load(con) -> dict:
    from ..db import reset_source
    for s in SOURCES:
        reset_source(con, s)
    con.execute(f"CREATE OR REPLACE TABLE raw.federal_recent AS SELECT * FROM read_parquet('{EXTRACT}')")
    df = con.execute("SELECT * FROM raw.federal_recent").df()
    df["date"] = pd.to_datetime(df["date"]).dt.date
    df = df.astype(object).where(df.notna(), None)
    df["nn"] = df["company"].map(normalize_name)
    mentions, locs, events = [], [], []
    for (src, nn), g in df.groupby(["source", "nn"], sort=False):
        g = g.sort_values("date")
        last = g.iloc[-1]
        mid = f"{src}:{nn.replace(' ', '-')}"
        name = clean_display_name(last["company"])
        mentions.append({
            "mention_id": mid, "source": src, "family": FAMILY, "kind": "company", "name": name, "name_norm": nn,
            "aliases": aliases(name) or None, "website": None, "domain": None, "city": last["city"], "state": last["state"],
            "zip": last["zip"], "country": "US", "duns": None, "uei": last["uei"], "cik": None, "founded_year": None,
            "description": (last["title"] or "")[:200] or None, "sector_hint": "; ".join(sorted(set(g["agency"].dropna()))),
            "first_date": g["date"].min(), "last_date": g["date"].max(), "people": None, "source_url": last["url"],
            "retrieved_at": last["retrieved_at"], "extra": json.dumps({"n_awards": len(g)})})
        for r in g.itertuples(index=False):
            locs.append({"mention_id": mid, "city": r.city, "state": r.state, "zip": r.zip, "country": "US", "obs_date": r.date,
                         "basis": "award_address", "source": src, "source_url": r.url, "retrieved_at": r.retrieved_at})
            ph = r.phase.replace("phase-", "Phase ").replace("1", "I").replace("2", "II").replace("3", "III")
            events.append({
                "event_id": f"{src}:{r.award_id}:{r.date}", "mention_id": mid, "type": "grant", "subtype": f"{r.program}-{r.phase}",
                "event_date": r.date, "date_precision": "day", "amount": float(r.amount) if r.amount else None, "amount_kind": "grant",
                "label": f"{r.program.upper()} {ph} · {r.agency}".replace("Phase unknown", "award"),
                "detail": json.dumps({"title": r.title, "agency": r.agency, "award_state": r.state, "award_kind": r.kind, "award_id": r.award_id}),
                "source": src, "source_url": r.url, "source_date": r.date, "retrieved_at": r.retrieved_at, "confidence": 0.98})
    mdf, ldf, edf = pd.DataFrame(mentions), pd.DataFrame(locs), pd.DataFrame(events).drop_duplicates("event_id")
    for t, d in (("mention", mdf), ("location_obs", ldf), ("event", edf)):
        con.execute(f"INSERT INTO clean.{t} BY NAME SELECT * FROM d")
    return {"mentions": len(mdf), "events": len(edf)}
