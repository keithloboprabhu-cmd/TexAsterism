"""SEC Form D notices (exempt offerings), from the SEC's quarterly Form D data sets.

Access: https://www.sec.gov/data-research/sec-markets-data/form-d-data-sets (public, no key).
SEC's fair-access policy requires a declared contact in the User-Agent: see config.sec_user_agent().
Terms: U.S. government public data.

What Form D is good for: that a company told the SEC it sold securities, when, and how much so far.
What it is not good for: who invested (it never says), or completeness (filings can be late or missing).

What we keep: the filings of any issuer that has at least one filing with a Texas address,
including that issuer's filings from elsewhere (that is how moves in and out are seen).
What we drop at ingest: street addresses, phone numbers and signature blocks. Officer and director
names are used only to match records of the same company and are not published.
"""
from __future__ import annotations

import io
import json
import re
import time
import zipfile
from datetime import date

import pandas as pd

from .. import config
from ..names import aliases, clean_display_name, normalize_name, zip5
from . import held, whole

LANDING = "https://www.sec.gov/data-research/sec-markets-data/form-d-data-sets"
EXTRACT = config.EXTRACTS / "formd_tx.parquet"
RECENT = config.EXTRACTS / "formd_recent_tx.parquet"      # written by formd_recent.py
SOURCE = "formd"
FAMILY = "sec"
FIRST_YEAR = 2010
MIN_INTERVAL = 0.5      # seconds between requests; the SEC ceiling is 10 per second


def _session():
    import requests
    s = requests.Session()
    s.headers.update({"User-Agent": config.sec_user_agent(), "Accept-Encoding": "gzip, deflate"})
    return s


def _get(s, url: str, **kw):
    for attempt in range(5):
        time.sleep(MIN_INTERVAL)
        r = s.get(url, timeout=180, **kw)
        if r.status_code in (429, 500, 502, 503, 504):
            time.sleep(20 * (attempt + 1))
            continue
        r.raise_for_status()
        return r
    raise RuntimeError(f"SEC did not answer {url}")


def list_quarters(s) -> dict[str, str]:
    """{'2024q1': zip url} as linked from the SEC landing page."""
    html = _get(s, LANDING).text
    out = {}
    for href in re.findall(r'href="([^"]+\.zip)"', html):
        m = re.search(r"(20\d\d)[-_]?q([1-4])", href, re.I)
        if m and int(m.group(1)) >= FIRST_YEAR:
            out[f"{m.group(1)}q{m.group(2)}"] = href if href.startswith("http") else "https://www.sec.gov" + href
    return dict(sorted(out.items()))


def _tsv(z: zipfile.ZipFile, stem: str) -> pd.DataFrame:
    name = next(n for n in z.namelist() if n.upper().split("/")[-1].startswith(stem))
    df = pd.read_csv(z.open(name), sep="\t", dtype=str, encoding="utf-8", encoding_errors="replace",
                     quoting=3, on_bad_lines="skip", low_memory=False)
    df.columns = [c.strip().upper() for c in df.columns]
    return df


def _flag(s) -> pd.Series:
    return s.fillna("").str.strip().str.lower().isin(["true", "1", "y", "yes"])


def parse_quarter(content: bytes, quarter: str) -> pd.DataFrame:
    """All primary-issuer filings of a quarter, without any address line, phone or signature."""
    z = zipfile.ZipFile(io.BytesIO(content))
    sub, iss, off = _tsv(z, "FORMDSUBMISSION"), _tsv(z, "ISSUERS"), _tsv(z, "OFFERING")
    if "TESTORLIVE" in sub:
        sub = sub[sub["TESTORLIVE"].fillna("LIVE").str.upper() != "TEST"]
    primary = iss["IS_PRIMARYISSUER_FLAG"].fillna("").str.upper().str[:1].isin(["Y", "T", "1"])
    iss = iss[primary].drop_duplicates("ACCESSIONNUMBER")
    df = sub.merge(iss, on="ACCESSIONNUMBER").merge(off.drop_duplicates("ACCESSIONNUMBER"), on="ACCESSIONNUMBER", how="left")

    def col(c):
        return df[c] if c in df else pd.Series([None] * len(df), index=df.index, dtype=object)

    prev = pd.concat([col(f"{p}_PREVIOUSNAME_{i}") for p in ("ISSUER", "EDGAR") for i in (1, 2, 3)], axis=1)
    out = pd.DataFrame({
        "accession": df["ACCESSIONNUMBER"], "file_num": col("FILE_NUM"), "form": col("SUBMISSIONTYPE"),
        "filing_date": pd.to_datetime(col("FILING_DATE"), format="mixed", errors="coerce").dt.date,
        "cik": col("CIK").str.lstrip("0"), "name": col("ENTITYNAME"),
        "previous_names": ["|".join(dict.fromkeys(x for x in r if isinstance(x, str) and x.strip() and x.strip().lower() != "none")) for r in prev.itertuples(index=False)],
        "city": col("CITY"), "state": col("STATEORCOUNTRY").str.upper(), "zip": col("ZIPCODE").map(zip5),
        "jurisdiction": col("JURISDICTIONOFINC"), "entity_type": col("ENTITYTYPE"),
        "year_inc_choice": col("YEAROFINC_TIMESPAN_CHOICE"), "year_inc": pd.to_numeric(col("YEAROFINC_VALUE_ENTERED"), errors="coerce"),
        "industry_group": col("INDUSTRYGROUPTYPE"), "fund_type": col("INVESTMENTFUNDTYPE"), "revenue_range": col("REVENUERANGE"),
        "sale_date": pd.to_datetime(col("SALE_DATE"), format="mixed", errors="coerce").dt.date,
        "is_equity": _flag(col("ISEQUITYTYPE")), "is_debt": _flag(col("ISDEBTTYPE")),
        "is_option": _flag(col("ISOPTIONTOACQUIRETYPE")) | _flag(col("ISSECURITYTOBEACQUIREDTYPE")),
        "is_pooled": _flag(col("ISPOOLEDINVESTMENTFUNDTYPE")),
        "is_tic": _flag(col("ISTENANTINCOMMONTYPE")), "is_mineral": _flag(col("ISMINERALPROPERTYTYPE")),
        "is_merger": _flag(col("ISBUSINESSCOMBINATIONTRANS")),
        "total_offering": pd.to_numeric(col("TOTALOFFERINGAMOUNT"), errors="coerce"),
        "total_sold": pd.to_numeric(col("TOTALAMOUNTSOLD"), errors="coerce"),
        "n_investors": pd.to_numeric(col("TOTALNUMBERALREADYINVESTED"), errors="coerce"),
        "quarter": quarter,
    })
    try:
        rp = _tsv(z, "RELATEDPERSONS")
        rp["n"] = (rp["FIRSTNAME"].fillna("") + " " + rp["LASTNAME"].fillna("")).str.strip()
        people = rp.groupby("ACCESSIONNUMBER")["n"].agg(lambda s: "|".join(list(dict.fromkeys(s))[:12]))
        out["people"] = out["accession"].map(people)
    except (StopIteration, KeyError):
        out["people"] = None
    return out


def build_extract(retrieved_at: str) -> pd.DataFrame:
    s = _session()
    frames = []
    for q, url in list_quarters(s).items():
        try:
            df = parse_quarter(_get(s, url).content, q)
        except Exception as e:  # one malformed quarter must not lose the other fifty
            print(f"formd {q}: FAILED {type(e).__name__}: {str(e)[:160]}")
            continue
        print(f"formd {q}: {len(df)} filings, {(df['state'] == 'TX').sum()} from Texas issuers", flush=True)
        frames.append(df)
    full = pd.concat(frames, ignore_index=True)
    tx_cik = set(full.loc[full["state"] == "TX", "cik"].dropna())
    tx = full[(full["state"] == "TX") | full["cik"].isin(tx_cik)].drop_duplicates("accession")
    tx = tx.sort_values(["filing_date", "accession"]).reset_index(drop=True)
    whole(len(tx), held(EXTRACT), 0.998)         # a quarter that did not open must not vanish from the record
    tx["retrieved_at"] = retrieved_at
    config.EXTRACTS.mkdir(parents=True, exist_ok=True)
    tx.to_parquet(EXTRACT, index=False, compression="zstd")
    print(f"formd extract: {len(tx)} filings by {tx['cik'].nunique()} issuers, {tx['filing_date'].min()} to {tx['filing_date'].max()}")
    return tx


def filing_url(cik: str, accession: str) -> str:
    return f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession.replace('-', '')}/{accession}-index.htm"


def amount_kind(r: dict) -> str:
    """Money type of an offering (SPEC 1.3). A deal that issues stock to buy a business is not a raise."""
    if r["is_pooled"] or r["industry_group"] == "Pooled Investment Fund":
        return "fund"
    if r["is_merger"] or r["is_tic"] or r["is_mineral"]:
        return "undisclosed"
    if r["is_equity"] or r["is_option"]:
        return "equity"
    if r["is_debt"]:
        return "debt"
    return "undisclosed"


def offering_keys(filings: list[dict]) -> list[str]:
    """Which offering each notice belongs to: its SEC file number, unless the notice itself says otherwise.
    Companies sometimes amend an old notice to report a new raise. Such an amendment states a first sale more than 180 days from
    the old one. It belongs to the offering of the same company that has that first sale (within 7 days); with no such offering
    it stands alone only when its total is lower than the total before it, since a higher one may still include the old money."""
    nums = [r["file_num"] or r["accession"] for r in filings]
    first: dict[str, date] = {}
    for n, r in zip(nums, filings):
        if r["sale_date"]:
            first.setdefault(n, r["sale_date"])
    keys, sold = [], {}
    for n, r in zip(nums, filings):
        key, s = n, r["sale_date"]
        if s and n in first and abs((s - first[n]).days) > 180:
            home = [m for m, d in first.items() if m != n and abs((s - d).days) <= 7]
            if home:
                key = home[0]
            elif (r["total_sold"] or 0) < (sold.get(n) or 0):
                key = f"{n}/{s.isoformat()}"
        keys.append(key)
        if r["total_sold"] is not None:
            sold[key] = r["total_sold"]
    return keys


def collapse_offerings(filings: list[dict]) -> list[dict]:
    """One dict per offering: amendments update the first notice. `filings` are one issuer's, oldest first."""
    by: dict[str, list[dict]] = {}
    for key, r in zip(offering_keys(filings), filings):
        by.setdefault(key, []).append(r)
    out = []
    for o in by.values():
        first, last = o[0], o[-1]
        d, sale = first["filing_date"], first["sale_date"]
        # the date of first sale is the better event date when it is plausible (within a year before filing)
        when = sale if sale and d and 0 <= (d - sale).days <= 365 else d
        sold = [r["total_sold"] for r in o if r["total_sold"] is not None]
        amount = sold[-1] if sold else None
        # A round $100M or more "sold in full" to one or two buyers is usually a standby equity line: a promise to buy shares
        # over time, not cash raised. The filing stays on the profile, its amount stays out of totals.
        standby = bool(amount and amount >= 1e8 and amount == last.get("total_offering") and (last.get("n_investors") or 9) <= 2)
        out.append({"standby": standby, "first": first, "last": last, "date": when, "filed": d, "amount": None if standby else amount,
                    "n_filings": len(o), "history": [[str(r["filing_date"]), r["total_sold"]] for r in o]})
    return out


def load(con) -> dict:
    from ..db import reset_source
    reset_source(con, SOURCE)
    con.execute(f"CREATE OR REPLACE TABLE raw.formd AS SELECT * REPLACE (trim(file_num) AS file_num) FROM read_parquet('{EXTRACT}')")
    if RECENT.exists():         # the notices filed since the quarterly file; the quarterly file wins where both hold one
        con.execute(f"""INSERT INTO raw.formd BY NAME SELECT * FROM read_parquet('{RECENT}')
                        WHERE accession NOT IN (SELECT accession FROM raw.formd)""")
    cur = con.execute("SELECT * FROM raw.formd WHERE name IS NOT NULL AND cik IS NOT NULL ORDER BY cik, filing_date, accession")
    cols = [c[0] for c in cur.description]
    by_cik: dict[str, list[dict]] = {}
    for row in cur.fetchall():      # plain tuples: far faster than a pandas groupby over 30,000 issuers
        r = {k: (None if isinstance(v, float) and v != v else v) for k, v in zip(cols, row)}
        by_cik.setdefault(r["cik"], []).append(r)
    mentions, locs, events = [], [], []
    title = lambda c: (c or "").title() or None  # noqa: E731
    for cik, g in by_cik.items():
        last = g[-1]
        ref = next((r for r in reversed(g) if r["state"] == "TX"), last)
        mid = f"{SOURCE}:{cik}"
        display = clean_display_name(last["name"])
        names = dict.fromkeys(clean_display_name(r["name"]) for r in g)
        prev = dict.fromkeys(p for r in g for p in (r["previous_names"] or "").split("|") if p)
        alias = [a for n in [*names, *prev] for a in [n] + aliases(n) if normalize_name(a) != normalize_name(display)]
        years = [int(r["year_inc"]) for r in g if r["year_inc"] and 1900 <= r["year_inc"] <= 2100]
        people = dict.fromkeys(p for r in g for p in (r["people"] or "").split("|") if p)
        mentions.append({
            "mention_id": mid, "source": SOURCE, "family": FAMILY, "kind": "company", "name": display,
            "name_norm": normalize_name(display), "aliases": list(dict.fromkeys(alias)) or None, "website": None, "domain": None,
            "city": title(ref["city"]), "state": ref["state"], "zip": ref["zip"], "country": "US" if len(ref["state"] or "") == 2 else None,
            "duns": None, "uei": None, "cik": cik, "founded_year": years[-1] if years else None,
            "description": None, "sector_hint": None, "first_date": g[0]["filing_date"], "last_date": last["filing_date"],
            "people": list(people)[:20] or None, "source_url": filing_url(cik, last["accession"]), "retrieved_at": last["retrieved_at"],
            "extra": json.dumps({"n_filings": len(g), "industry_group": last["industry_group"], "entity_type": last["entity_type"]}),
        })
        seen = None
        for r in g:
            k = (r["city"], r["state"], r["zip"])
            if k != seen or r is last:
                locs.append({"mention_id": mid, "city": title(r["city"]), "state": r["state"], "zip": r["zip"],
                             "country": "US", "obs_date": r["filing_date"], "basis": "filing_address", "source": SOURCE,
                             "source_url": filing_url(cik, r["accession"]), "retrieved_at": r["retrieved_at"]})
            seen = k
        for o in collapse_offerings(g):
            r, first = o["last"], o["first"]
            kind = amount_kind(r)
            events.append({
                "event_id": f"{SOURCE}:{first['accession']}", "mention_id": mid, "type": "formd", "subtype": None,
                "event_date": o["date"], "date_precision": "day", "amount": o["amount"] or None, "amount_kind": kind,
                "label": f"Form D notice (${(r['total_sold'] or 0) / 1e6:.0f}M standby line, not counted)" if o["standby"] else "Form D notice", "detail": json.dumps({
                    "industry_group": r["industry_group"], "pooled_fund": kind == "fund", "fund_type": r["fund_type"],
                    "filed": str(o["filed"]), "first_sale": str(first["sale_date"]) if first["sale_date"] else None, "n_filings": o["n_filings"], "total_offering": r["total_offering"],
                    "n_investors": int(r["n_investors"]) if r["n_investors"] is not None else None, "merger": bool(r["is_merger"]),
                    "history": o["history"], "over_five": "over" in (first["year_inc_choice"] or "").lower(), "revenue_range": first["revenue_range"]}),
                "source": SOURCE, "source_url": filing_url(cik, r["accession"]), "source_date": o["filed"],
                "retrieved_at": r["retrieved_at"], "confidence": 0.95})
    mdf, ldf, edf = pd.DataFrame(mentions), pd.DataFrame(locs), pd.DataFrame(events)
    for t, d in (("mention", mdf), ("location_obs", ldf), ("event", edf)):
        con.execute(f"INSERT INTO clean.{t} BY NAME SELECT * FROM d")
    return {"mentions": len(mdf), "events": len(edf)}
