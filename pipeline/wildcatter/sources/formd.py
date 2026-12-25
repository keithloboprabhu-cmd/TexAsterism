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

import pandas as pd

from .. import config
from ..names import aliases, clean_display_name, normalize_name, zip5

LANDING = "https://www.sec.gov/data-research/sec-markets-data/form-d-data-sets"
EXTRACT = config.EXTRACTS / "formd_tx.parquet"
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
    tx["retrieved_at"] = retrieved_at
    config.EXTRACTS.mkdir(parents=True, exist_ok=True)
    tx.to_parquet(EXTRACT, index=False, compression="zstd")
    print(f"formd extract: {len(tx)} filings by {tx['cik'].nunique()} issuers, {tx['filing_date'].min()} to {tx['filing_date'].max()}")
    return tx


def filing_url(cik: str, accession: str) -> str:
    return f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession.replace('-', '')}/{accession}-index.htm"


def amount_kind(r) -> str:
    """Money type of an offering (SPEC 1.3). A deal that issues stock to buy a business is not a raise."""
    if r.is_pooled or r.industry_group == "Pooled Investment Fund":
        return "fund"
    if r.is_merger or r.is_tic or r.is_mineral:
        return "undisclosed"
    if r.is_equity or r.is_option:
        return "equity"
    if r.is_debt:
        return "debt"
    return "undisclosed"


def collapse_offerings(g: pd.DataFrame) -> list[dict]:
    """One dict per offering: amendments (same SEC file number) update the first notice."""
    out = []
    key = g["file_num"].where(g["file_num"].notna(), g["accession"])
    for _, o in g.sort_values(["filing_date", "accession"]).groupby(key, sort=False):
        first, last = o.iloc[0], o.iloc[-1]
        sold = o["total_sold"].dropna()
        d = first["filing_date"]
        sale = first["sale_date"]
        # the date of first sale is the better event date when it is plausible (within a year before filing)
        when = sale if isinstance(sale, type(d)) and d is not None and pd.notna(sale) and 0 <= (d - sale).days <= 365 else d
        out.append({"first": first, "last": last, "date": when, "filed": d, "amount": float(sold.iloc[-1]) if len(sold) else None,
                    "n_filings": len(o), "history": [[str(a), None if pd.isna(b) else float(b)] for a, b in zip(o["filing_date"], o["total_sold"])]})
    return out


def load(con) -> dict:
    from ..db import reset_source
    reset_source(con, SOURCE)
    con.execute(f"CREATE OR REPLACE TABLE raw.formd AS SELECT * FROM read_parquet('{EXTRACT}')")
    df = con.execute("SELECT * FROM raw.formd WHERE name IS NOT NULL AND cik IS NOT NULL").df()
    df["filing_date"] = pd.to_datetime(df["filing_date"]).dt.date
    df["sale_date"] = [x.date() if pd.notna(x) else None for x in pd.to_datetime(df["sale_date"])]
    df["file_num"] = df["file_num"].astype(object).where(df["file_num"].notna(), None)
    text = ["name", "city", "state", "zip", "industry_group", "previous_names", "people", "year_inc_choice", "entity_type", "revenue_range", "fund_type"]
    df[text] = df[text].astype(object).where(df[text].notna(), None)
    mentions, locs, events = [], [], []
    for cik, g in df.groupby("cik", sort=False):
        g = g.sort_values(["filing_date", "accession"])
        last = g.iloc[-1]
        tx = g[g["state"] == "TX"]
        ref = tx.iloc[-1] if len(tx) else last
        mid = f"{SOURCE}:{cik}"
        display = clean_display_name(last["name"])
        names = list(dict.fromkeys(clean_display_name(n) for n in g["name"]))
        prev = [p for s in g["previous_names"].dropna() for p in s.split("|")]
        alias = [a for n in names + prev for a in [n] + aliases(n) if normalize_name(a) != normalize_name(display)]
        years = g.loc[g["year_inc"].between(1900, 2100), "year_inc"]
        url = filing_url(cik, last["accession"])
        mentions.append({
            "mention_id": mid, "source": SOURCE, "family": FAMILY, "kind": "company", "name": display,
            "name_norm": normalize_name(display), "aliases": list(dict.fromkeys(alias)) or None, "website": None, "domain": None,
            "city": (ref["city"] or "").title() or None, "state": ref["state"], "zip": ref["zip"], "country": "US" if len(ref["state"] or "") == 2 else None,
            "duns": None, "uei": None, "cik": cik, "founded_year": int(years.iloc[-1]) if len(years) else None,
            "description": None, "sector_hint": None, "first_date": g["filing_date"].min(), "last_date": g["filing_date"].max(),
            "people": list(dict.fromkeys(p for s in g["people"].dropna() for p in s.split("|")))[:20] or None,
            "source_url": url, "retrieved_at": last["retrieved_at"],
            "extra": json.dumps({"n_filings": len(g), "industry_group": last["industry_group"], "entity_type": last["entity_type"]}),
        })
        seen = None
        for r in g.itertuples(index=False):
            k = (r.city, r.state, r.zip)
            if k != seen or r.accession == last["accession"]:
                locs.append({"mention_id": mid, "city": (r.city or "").title() or None, "state": r.state, "zip": r.zip,
                             "country": "US", "obs_date": r.filing_date, "basis": "filing_address", "source": SOURCE,
                             "source_url": filing_url(cik, r.accession), "retrieved_at": r.retrieved_at})
            seen = k
        for o in collapse_offerings(g):
            r = o["last"]
            kind = amount_kind(r)
            events.append({
                "event_id": f"{SOURCE}:{o['first']['accession']}", "mention_id": mid, "type": "formd", "subtype": None,
                "event_date": o["date"], "date_precision": "day", "amount": o["amount"] or None, "amount_kind": kind,
                "label": "Form D notice", "detail": json.dumps({
                    "industry_group": r["industry_group"], "pooled_fund": kind == "fund", "fund_type": r["fund_type"],
                    "filed": str(o["filed"]), "n_filings": o["n_filings"], "total_offering": None if pd.isna(r["total_offering"]) else float(r["total_offering"]),
                    "n_investors": None if pd.isna(r["n_investors"]) else int(r["n_investors"]), "merger": bool(r["is_merger"]), "history": o["history"],
                    "over_five": "over" in (o["first"]["year_inc_choice"] or "").lower(), "revenue_range": o["first"]["revenue_range"]}),
                "source": SOURCE, "source_url": filing_url(cik, r["accession"]), "source_date": o["filed"],
                "retrieved_at": r["retrieved_at"], "confidence": 0.95})
    mdf, ldf, edf = pd.DataFrame(mentions), pd.DataFrame(locs), pd.DataFrame(events)
    for t, d in (("mention", mdf), ("location_obs", ldf), ("event", edf)):
        con.execute(f"INSERT INTO clean.{t} BY NAME SELECT * FROM d")
    return {"mentions": len(mdf), "events": len(edf)}
